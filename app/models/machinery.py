from datetime import datetime, timedelta
from enum import Enum
from decimal import Decimal
import qrcode
import os
from app import db
from flask import current_app


class MachineryStatus(Enum):
    IDLE = 'idle'
    RESERVED = 'reserved'
    IN_USE = 'in_use'
    MAINTENANCE = 'maintenance'
    OUT_OF_SERVICE = 'out_of_service'


class ReservationStatus(Enum):
    PENDING = 'pending'
    CONFIRMED = 'confirmed'
    IN_USE = 'in_use'
    COMPLETED = 'completed'
    CANCELLED = 'cancelled'


class Machinery(db.Model):
    __tablename__ = 'machinery'
    
    id = db.Column(db.Integer, primary_key=True)
    
    machinery_code = db.Column(db.String(100), unique=True, nullable=False, index=True)
    machinery_name = db.Column(db.String(200), nullable=False)
    machinery_type = db.Column(db.String(100), nullable=False)
    
    required_operation_level = db.Column(db.String(20), default='level_3')
    
    manufacturer = db.Column(db.String(200))
    model = db.Column(db.String(100))
    serial_number = db.Column(db.String(100))
    purchase_date = db.Column(db.Date)
    
    status = db.Column(db.String(50), default=MachineryStatus.IDLE.value)
    
    total_operation_hours = db.Column(db.Numeric(10, 2), default=0.00)
    last_maintenance_hours = db.Column(db.Numeric(10, 2), default=0.00)
    last_maintenance_date = db.Column(db.DateTime)
    next_maintenance_hours = db.Column(db.Numeric(10, 2), default=100.00)
    
    qr_code_path = db.Column(db.String(500))
    
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), index=True)
    location = db.Column(db.String(200))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    reservations = db.relationship('MachineryReservation', backref='machinery', lazy='dynamic')
    operation_records = db.relationship('MachineryOperationRecord', backref='machinery', lazy='dynamic')
    maintenance_records = db.relationship('MaintenanceRecord', backref='machinery', lazy='dynamic')
    
    def generate_qr_code(self):
        qr_content = f"MACHINERY:{self.machinery_code}:{self.id}"
        
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(qr_content)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        qr_folder = current_app.config.get('QR_CODE_FOLDER', 'qrcodes')
        os.makedirs(qr_folder, exist_ok=True)
        
        qr_filename = f"machinery_{self.machinery_code}.png"
        qr_path = os.path.join(qr_folder, qr_filename)
        
        img.save(qr_path)
        self.qr_code_path = qr_path
        
        return qr_path
    
    def needs_maintenance(self):
        from flask import current_app
        maintenance_interval = current_app.config.get('MAINTENANCE_INTERVAL_HOURS', 100)
        
        hours_since_maintenance = self.total_operation_hours - self.last_maintenance_hours
        return hours_since_maintenance >= maintenance_interval
    
    def get_remaining_maintenance_hours(self):
        from flask import current_app
        maintenance_interval = current_app.config.get('MAINTENANCE_INTERVAL_HOURS', 100)
        
        hours_since_maintenance = self.total_operation_hours - self.last_maintenance_hours
        return max(0, maintenance_interval - hours_since_maintenance)
    
    def is_available(self, start_time, end_time):
        if self.status in [MachineryStatus.MAINTENANCE.value, MachineryStatus.OUT_OF_SERVICE.value]:
            return False
        
        conflicting_reservations = MachineryReservation.query.filter(
            MachineryReservation.machinery_id == self.id,
            MachineryReservation.status.in_([
                ReservationStatus.PENDING.value,
                ReservationStatus.CONFIRMED.value,
                ReservationStatus.IN_USE.value
            ]),
            MachineryReservation.start_time < end_time,
            MachineryReservation.end_time > start_time
        ).first()
        
        return conflicting_reservations is None
    
    def can_be_operated_by(self, user):
        if not user.has_operation_level(self.required_operation_level):
            return False, f"需要{self.required_operation_level}级别操作证"
        
        if not user.is_operation_cert_valid():
            return False, "操作证已过期"
        
        return True, "可以操作"
    
    def start_operation(self, operator_id, reservation_id=None):
        if self.status == MachineryStatus.IN_USE.value:
            return False, "机械正在使用中"
        
        if self.status == MachineryStatus.MAINTENANCE.value:
            return False, "机械正在维护中"
        
        if self.status == MachineryStatus.OUT_OF_SERVICE.value:
            return False, "机械已停用"
        
        existing_record = MachineryOperationRecord.query.filter(
            MachineryOperationRecord.machinery_id == self.id,
            MachineryOperationRecord.end_time.is_(None)
        ).first()
        
        if existing_record:
            return False, "存在未结束的操作记录"
        
        operation_record = MachineryOperationRecord(
            machinery_id=self.id,
            operator_id=operator_id,
            reservation_id=reservation_id,
            start_time=datetime.utcnow()
        )
        db.session.add(operation_record)
        
        self.status = MachineryStatus.IN_USE.value
        
        return True, "已启动"
    
    def end_operation(self):
        if self.status != MachineryStatus.IN_USE.value:
            return False, "机械未在使用中"
        
        operation_record = MachineryOperationRecord.query.filter(
            MachineryOperationRecord.machinery_id == self.id,
            MachineryOperationRecord.end_time.is_(None)
        ).first()
        
        if not operation_record:
            return False, "未找到活动的操作记录"
        
        end_time = datetime.utcnow()
        operation_record.end_time = end_time
        
        duration_hours = (end_time - operation_record.start_time).total_seconds() / 3600
        operation_record.duration_hours = Decimal(duration_hours)
        
        self.total_operation_hours += operation_record.duration_hours
        
        self.status = MachineryStatus.IDLE.value
        
        return True, f"已停止，运行时长: {duration_hours:.2f}小时"
    
    def __repr__(self):
        return f'<Machinery {self.machinery_code} - {self.machinery_name}>'


class MachineryReservation(db.Model):
    __tablename__ = 'machinery_reservations'
    
    id = db.Column(db.Integer, primary_key=True)
    machinery_id = db.Column(db.Integer, db.ForeignKey('machinery.id'), nullable=False, index=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), index=True)
    
    operator_id = db.Column(db.Integer, db.ForeignKey('users.id'), index=True)
    
    reservation_code = db.Column(db.String(100), unique=True, nullable=False, index=True)
    
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    
    purpose = db.Column(db.String(500))
    
    status = db.Column(db.String(50), default=ReservationStatus.PENDING.value)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    operation_records = db.relationship('MachineryOperationRecord', backref='reservation', lazy='dynamic')
    
    def confirm(self):
        if self.status != ReservationStatus.PENDING.value:
            return False, "非待确认状态"
        
        machinery = Machinery.query.get(self.machinery_id)
        if not machinery:
            return False, "机械不存在"
        
        if not machinery.is_available(self.start_time, self.end_time):
            return False, "该时段机械已被预约"
        
        self.status = ReservationStatus.CONFIRMED.value
        return True, "预约已确认"
    
    def cancel(self):
        if self.status in [ReservationStatus.IN_USE.value, ReservationStatus.COMPLETED.value]:
            return False, "无法取消"
        
        self.status = ReservationStatus.CANCELLED.value
        return True, "已取消"
    
    def start_use(self):
        if self.status != ReservationStatus.CONFIRMED.value:
            return False, "非已确认状态"
        
        now = datetime.utcnow()
        if now < self.start_time - timedelta(minutes=30):
            return False, "预约时间未到"
        
        if now > self.end_time:
            return False, "预约已过期"
        
        self.status = ReservationStatus.IN_USE.value
        return True, "开始使用"
    
    def complete(self):
        if self.status != ReservationStatus.IN_USE.value:
            return False, "非使用中状态"
        
        self.status = ReservationStatus.COMPLETED.value
        return True, "使用完成"
    
    def __repr__(self):
        return f'<MachineryReservation {self.reservation_code}>'


class MachineryOperationRecord(db.Model):
    __tablename__ = 'machinery_operation_records'
    
    id = db.Column(db.Integer, primary_key=True)
    machinery_id = db.Column(db.Integer, db.ForeignKey('machinery.id'), nullable=False, index=True)
    operator_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    reservation_id = db.Column(db.Integer, db.ForeignKey('machinery_reservations.id'), index=True)
    
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime)
    duration_hours = db.Column(db.Numeric(10, 2))
    
    start_location = db.Column(db.String(200))
    end_location = db.Column(db.String(200))
    
    work_content = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<MachineryOperationRecord {self.machinery_id} - {self.start_time}>'


class MaintenanceRecord(db.Model):
    __tablename__ = 'maintenance_records'
    
    id = db.Column(db.Integer, primary_key=True)
    machinery_id = db.Column(db.Integer, db.ForeignKey('machinery.id'), nullable=False, index=True)
    
    maintenance_date = db.Column(db.DateTime, default=datetime.utcnow)
    maintenance_type = db.Column(db.String(100))
    
    operation_hours_at_maintenance = db.Column(db.Numeric(10, 2))
    
    maintenance_content = db.Column(db.Text)
    maintenance_result = db.Column(db.Text)
    
    operator_name = db.Column(db.String(100))
    operator_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    next_maintenance_date = db.Column(db.Date)
    next_maintenance_hours = db.Column(db.Numeric(10, 2))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<MaintenanceRecord {self.machinery_id} - {self.maintenance_date}>'
