from datetime import datetime, date, timedelta
from enum import Enum
from app import db


class MessageType(Enum):
    SYSTEM = 'system'
    NOTIFICATION = 'notification'
    TODO = 'todo'
    ALERT = 'alert'


class NotificationType(Enum):
    SAFETY_INSPECTION = 'safety_inspection'
    MATERIAL_ARRIVAL = 'material_arrival'
    CONCRETE_CURING = 'concrete_curing'
    MAINTENANCE_REMINDER = 'maintenance_reminder'
    BUDGET_WARNING = 'budget_warning'
    ACCEPTANCE_REVIEW = 'acceptance_review'
    PAYMENT_APPROVAL = 'payment_approval'
    PROJECT_EVENT = 'project_event'


class ToDoType(Enum):
    REVIEW_DAILY_LOG = 'review_daily_log'
    REVIEW_ACCEPTANCE = 'review_acceptance'
    REVIEW_PAYMENT = 'review_payment'
    CONCRETE_CURING_CHECK = 'concrete_curing_check'
    SAFETY_INSPECTION = 'safety_inspection'
    MAINTENANCE = 'maintenance'


class ToDoStatus(Enum):
    PENDING = 'pending'
    IN_PROGRESS = 'in_progress'
    COMPLETED = 'completed'
    EXPIRED = 'expired'


class Message(db.Model):
    __tablename__ = 'messages'
    
    id = db.Column(db.Integer, primary_key=True)
    
    sender_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    recipient_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    
    message_type = db.Column(db.String(50), default=MessageType.NOTIFICATION.value)
    notification_type = db.Column(db.String(50))
    
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text)
    
    is_read = db.Column(db.Boolean, default=False, index=True)
    read_at = db.Column(db.DateTime)
    
    is_important = db.Column(db.Boolean, default=False)
    
    related_type = db.Column(db.String(100))
    related_id = db.Column(db.Integer)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def mark_as_read(self):
        if not self.is_read:
            self.is_read = True
            self.read_at = datetime.utcnow()
            return True
        return False
    
    @staticmethod
    def send_system_notification(recipient_id, title, content, notification_type=None, related_type=None, related_id=None):
        message = Message(
            recipient_id=recipient_id,
            message_type=MessageType.NOTIFICATION.value,
            notification_type=notification_type,
            title=title,
            content=content,
            related_type=related_type,
            related_id=related_id
        )
        db.session.add(message)
        db.session.commit()
        return message
    
    @staticmethod
    def get_unread_count(user_id):
        return Message.query.filter_by(
            recipient_id=user_id,
            is_read=False
        ).count()
    
    def __repr__(self):
        return f'<Message {self.id} - {self.title}>'


class ToDoItem(db.Model):
    __tablename__ = 'to_do_items'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    
    todo_type = db.Column(db.String(50), nullable=False)
    
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    
    status = db.Column(db.String(50), default=ToDoStatus.PENDING.value, index=True)
    
    due_date = db.Column(db.Date)
    due_time = db.Column(db.DateTime)
    
    priority = db.Column(db.String(20), default='medium')
    
    related_type = db.Column(db.String(100))
    related_id = db.Column(db.Integer)
    
    completed_at = db.Column(db.DateTime)
    completion_note = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def start(self):
        if self.status == ToDoStatus.PENDING.value:
            self.status = ToDoStatus.IN_PROGRESS.value
            return True
        return False
    
    def complete(self, note=None):
        if self.status in [ToDoStatus.PENDING.value, ToDoStatus.IN_PROGRESS.value]:
            self.status = ToDoStatus.COMPLETED.value
            self.completed_at = datetime.utcnow()
            self.completion_note = note
            return True
        return False
    
    def check_expired(self):
        if self.status != ToDoStatus.PENDING.value and self.status != ToDoStatus.IN_PROGRESS.value:
            return False
        
        now = datetime.utcnow()
        
        if self.due_time:
            if now > self.due_time:
                self.status = ToDoStatus.EXPIRED.value
                return True
        elif self.due_date:
            if now.date() > self.due_date:
                self.status = ToDoStatus.EXPIRED.value
                return True
        
        return False
    
    @staticmethod
    def create_todo(user_id, todo_type, title, description=None, due_date=None, due_time=None, priority='medium', related_type=None, related_id=None):
        todo = ToDoItem(
            user_id=user_id,
            todo_type=todo_type,
            title=title,
            description=description,
            due_date=due_date,
            due_time=due_time,
            priority=priority,
            related_type=related_type,
            related_id=related_id
        )
        db.session.add(todo)
        db.session.commit()
        return todo
    
    @staticmethod
    def get_pending_count(user_id):
        return ToDoItem.query.filter_by(
            user_id=user_id,
            status=ToDoStatus.PENDING.value
        ).count()
    
    @staticmethod
    def get_overdue_count(user_id):
        now = datetime.utcnow()
        return ToDoItem.query.filter(
            ToDoItem.user_id == user_id,
            ToDoItem.status.in_([ToDoStatus.PENDING.value, ToDoStatus.IN_PROGRESS.value]),
            db.or_(
                ToDoItem.due_time < now,
                db.and_(
                    ToDoItem.due_time.is_(None),
                    ToDoItem.due_date < now.date()
                )
            )
        ).count()
    
    def __repr__(self):
        return f'<ToDoItem {self.id} - {self.title}>'


class NotificationSchedule(db.Model):
    __tablename__ = 'notification_schedules'
    
    id = db.Column(db.Integer, primary_key=True)
    
    schedule_type = db.Column(db.String(50), nullable=False, index=True)
    notification_type = db.Column(db.String(50))
    
    title_template = db.Column(db.String(500))
    content_template = db.Column(db.Text)
    
    scheduled_time = db.Column(db.Time)
    scheduled_days = db.Column(db.String(100))
    
    is_active = db.Column(db.Boolean, default=True)
    
    last_executed_at = db.Column(db.DateTime)
    next_execution_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<NotificationSchedule {self.schedule_type}>'


class ConcreteCuringRecord(db.Model):
    __tablename__ = 'concrete_curing_records'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), index=True)
    
    location = db.Column(db.String(300))
    concrete_grade = db.Column(db.String(50))
    pouring_volume = db.Column(db.Numeric(10, 2))
    pouring_date = db.Column(db.DateTime)
    
    curing_start_date = db.Column(db.DateTime)
    curing_end_date = db.Column(db.DateTime)
    
    curing_duration_days = db.Column(db.Integer, default=7)
    
    inspection_schedule = db.Column(db.Text)
    
    status = db.Column(db.String(50), default='active')
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def check_curing_progress(self):
        if self.status != 'active':
            return None
        
        now = datetime.utcnow()
        if not self.curing_start_date:
            return None
        
        elapsed_hours = (now - self.curing_start_date).total_seconds() / 3600
        
        milestones = {
            24: '24小时养护检查',
            48: '48小时养护检查',
            72: '72小时养护检查',
            168: '7天养护到期'
        }
        
        current_milestone = None
        for hours, milestone in milestones.items():
            if elapsed_hours >= hours and elapsed_hours < hours + 24:
                current_milestone = milestone
                break
        
        if elapsed_hours >= self.curing_duration_days * 24:
            self.status = 'completed'
        
        return current_milestone
    
    def __repr__(self):
        return f'<ConcreteCuringRecord {self.project_id} - {self.location}>'


class MaterialArrival(db.Model):
    __tablename__ = 'material_arrivals'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), index=True)
    
    material_name = db.Column(db.String(200), nullable=False)
    material_type = db.Column(db.String(100))
    specification = db.Column(db.String(200))
    
    quantity = db.Column(db.Numeric(18, 4))
    unit = db.Column(db.String(50))
    
    supplier = db.Column(db.String(200))
    batch_no = db.Column(db.String(100))
    
    arrival_date = db.Column(db.DateTime, default=datetime.utcnow)
    inspection_required = db.Column(db.Boolean, default=True)
    inspection_status = db.Column(db.String(50), default='pending')
    
    warehouse_location = db.Column(db.String(200))
    
    notification_sent = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<MaterialArrival {self.material_name} - {self.batch_no}>'


class SafetyInspection(db.Model):
    __tablename__ = 'safety_inspections'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), index=True)
    
    inspection_type = db.Column(db.String(100))
    inspection_date = db.Column(db.DateTime, default=datetime.utcnow)
    
    inspector_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    inspector_name = db.Column(db.String(100))
    
    location = db.Column(db.String(300))
    
    findings = db.Column(db.Text)
    hazards = db.Column(db.Text)
    
    rectification_required = db.Column(db.Boolean, default=False)
    rectification_deadline = db.Column(db.Date)
    rectification_status = db.Column(db.String(50), default='pending')
    
    status = db.Column(db.String(50), default='draft')
    
    notification_sent = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<SafetyInspection {self.project_id} - {self.inspection_date}>'
