from datetime import datetime, date
from enum import Enum
from app import db


class DailyLogStatus(Enum):
    DRAFT = 'draft'
    SUBMITTED = 'submitted'
    APPROVED = 'approved'
    REJECTED = 'rejected'


class WeatherCondition(Enum):
    SUNNY = 'sunny'
    CLOUDY = 'cloudy'
    RAINY = 'rainy'
    STORMY = 'stormy'
    SNOWY = 'snowy'
    FOGGY = 'foggy'


class DailyLog(db.Model):
    __tablename__ = 'daily_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False, index=True)
    log_date = db.Column(db.Date, nullable=False, index=True)
    
    weather_morning = db.Column(db.String(50))
    weather_afternoon = db.Column(db.String(50))
    temperature_min = db.Column(db.Integer)
    temperature_max = db.Column(db.Integer)
    
    construction_content = db.Column(db.Text)
    key_work_sections = db.Column(db.String(300))
    construction_progress = db.Column(db.Text)
    
    quality_situation = db.Column(db.Text)
    safety_situation = db.Column(db.Text)
    technical_disclosure = db.Column(db.Text)
    
    labor_count = db.Column(db.Integer, default=0)
    labor_details = db.Column(db.Text)
    
    equipment_usage = db.Column(db.Text)
    
    material_arrival = db.Column(db.Text)
    
    problems_encountered = db.Column(db.Text)
    solutions = db.Column(db.Text)
    
    tomorrow_plan = db.Column(db.Text)
    
    status = db.Column(db.String(50), default=DailyLogStatus.DRAFT.value)
    review_comment = db.Column(db.Text)
    
    creator_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    reviewer_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    reviewed_at = db.Column(db.DateTime)
    
    attachments = db.relationship('DailyLogAttachment', backref='daily_log', lazy='dynamic',
                                  cascade='all, delete-orphan')
    
    def submit(self):
        if self.status == DailyLogStatus.DRAFT.value:
            self.status = DailyLogStatus.SUBMITTED.value
            return True
        return False
    
    def approve(self, reviewer_id, comment=None):
        if self.status == DailyLogStatus.SUBMITTED.value:
            self.status = DailyLogStatus.APPROVED.value
            self.reviewer_id = reviewer_id
            self.review_comment = comment
            self.reviewed_at = datetime.utcnow()
            return True
        return False
    
    def reject(self, reviewer_id, comment=None):
        if self.status == DailyLogStatus.SUBMITTED.value:
            self.status = DailyLogStatus.REJECTED.value
            self.reviewer_id = reviewer_id
            self.review_comment = comment
            self.reviewed_at = datetime.utcnow()
            return True
        return False
    
    def is_editable(self):
        return self.status in [DailyLogStatus.DRAFT.value, DailyLogStatus.REJECTED.value]
    
    def __repr__(self):
        return f'<DailyLog {self.project_id} - {self.log_date}>'


class DailyLogAttachment(db.Model):
    __tablename__ = 'daily_log_attachments'
    
    id = db.Column(db.Integer, primary_key=True)
    daily_log_id = db.Column(db.Integer, db.ForeignKey('daily_logs.id'), nullable=False, index=True)
    
    file_name = db.Column(db.String(200), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_type = db.Column(db.String(50))
    file_size = db.Column(db.Integer)
    
    description = db.Column(db.String(300))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<DailyLogAttachment {self.file_name}>'


class DailyLogStatistics:
    
    @staticmethod
    def get_project_log_count(project_id, start_date=None, end_date=None):
        query = DailyLog.query.filter_by(project_id=project_id, status=DailyLogStatus.APPROVED.value)
        
        if start_date:
            query = query.filter(DailyLog.log_date >= start_date)
        if end_date:
            query = query.filter(DailyLog.log_date <= end_date)
        
        return query.count()
    
    @staticmethod
    def get_missing_log_dates(project_id, start_date, end_date):
        log_dates = db.session.query(DailyLog.log_date).filter(
            DailyLog.project_id == project_id,
            DailyLog.log_date >= start_date,
            DailyLog.log_date <= end_date,
            DailyLog.status == DailyLogStatus.APPROVED.value
        ).all()
        
        log_date_set = set(d[0] for d in log_dates)
        
        from datetime import timedelta
        missing_dates = []
        current_date = start_date
        while current_date <= end_date:
            if current_date not in log_date_set:
                missing_dates.append(current_date)
            current_date += timedelta(days=1)
        
        return missing_dates
