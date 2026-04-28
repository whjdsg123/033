from datetime import datetime
from enum import Enum
from app import db


class ProjectStatus(Enum):
    DRAFT = 'draft'
    APPROVED = 'approved'
    ENTERED = 'entered'
    IN_PROGRESS = 'in_progress'
    ACCEPTING = 'accepting'
    COMPLETED = 'completed'
    CLOSED = 'closed'


class Project(db.Model):
    __tablename__ = 'projects'
    
    id = db.Column(db.Integer, primary_key=True)
    project_code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    project_name = db.Column(db.String(200), nullable=False, index=True)
    project_location = db.Column(db.String(300))
    project_type = db.Column(db.String(100))
    description = db.Column(db.Text)
    
    total_budget = db.Column(db.Numeric(18, 2), default=0.00)
    total_area = db.Column(db.Numeric(12, 2), default=0.00)
    
    planned_start_date = db.Column(db.Date)
    planned_end_date = db.Column(db.Date)
    actual_start_date = db.Column(db.Date)
    actual_end_date = db.Column(db.Date)
    
    status = db.Column(db.String(50), default=ProjectStatus.DRAFT.value)
    
    owner_unit = db.Column(db.String(200))
    design_unit = db.Column(db.String(200))
    supervision_unit = db.Column(db.String(200))
    construction_unit = db.Column(db.String(200))
    
    creator_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    daily_logs = db.relationship('DailyLog', backref='project', lazy='dynamic',
                                  cascade='all, delete-orphan')
    budget_items = db.relationship('BudgetItem', backref='project', lazy='dynamic',
                                    cascade='all, delete-orphan')
    payment_applications = db.relationship('PaymentApplication', backref='project', lazy='dynamic')
    acceptance_applications = db.relationship('AcceptanceApplication', backref='project', lazy='dynamic')
    project_events = db.relationship('ProjectEvent', backref='project', lazy='dynamic',
                                      cascade='all, delete-orphan')
    
    def can_enter_site(self):
        return self.status == ProjectStatus.APPROVED.value
    
    def can_start_construction(self):
        return self.status == ProjectStatus.ENTERED.value
    
    def can_start_acceptance(self):
        return self.status == ProjectStatus.IN_PROGRESS.value
    
    def can_complete(self):
        return self.status == ProjectStatus.ACCEPTING.value
    
    def enter_site(self, actual_date=None):
        if self.can_enter_site():
            self.status = ProjectStatus.ENTERED.value
            self.actual_start_date = actual_date or datetime.utcnow().date()
            self._add_event('进场', '工程已进场，开始施工准备')
            return True
        return False
    
    def start_construction(self):
        if self.can_start_construction():
            self.status = ProjectStatus.IN_PROGRESS.value
            self._add_event('施工开始', '正式开始施工')
            return True
        return False
    
    def start_acceptance(self):
        if self.can_start_acceptance():
            self.status = ProjectStatus.ACCEPTING.value
            self._add_event('验收阶段', '进入验收阶段')
            return True
        return False
    
    def complete_project(self, actual_date=None):
        if self.can_complete():
            self.status = ProjectStatus.COMPLETED.value
            self.actual_end_date = actual_date or datetime.utcnow().date()
            self._add_event('竣工', '工程竣工')
            return True
        return False
    
    def _add_event(self, event_type, description):
        from app.models.project import ProjectEvent
        event = ProjectEvent(
            project_id=self.id,
            event_type=event_type,
            description=description,
            event_time=datetime.utcnow()
        )
        db.session.add(event)
    
    def __repr__(self):
        return f'<Project {self.project_code} - {self.project_name}>'


class ProjectEvent(db.Model):
    __tablename__ = 'project_events'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False, index=True)
    event_type = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    event_time = db.Column(db.DateTime, default=datetime.utcnow)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<ProjectEvent {self.event_type} for Project {self.project_id}>'
