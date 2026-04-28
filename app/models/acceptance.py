from datetime import datetime, timedelta
from enum import Enum
from decimal import Decimal
from hashlib import md5
from app import db


class AcceptanceStatus(Enum):
    DRAFT = 'draft'
    SUBMITTED = 'submitted'
    PENDING_REVIEW = 'pending_review'
    APPROVED = 'approved'
    REJECTED = 'rejected'
    ARCHIVED = 'archived'


class AcceptanceType(Enum):
    HIDDEN_WORK = 'hidden_work'
    INSPECTION = 'inspection'
    PARTITION = 'partition'
    SUBDIVISION = 'subdivision'
    FINAL = 'final'


class AcceptanceApplication(db.Model):
    __tablename__ = 'acceptance_applications'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False, index=True)
    
    application_code = db.Column(db.String(100), unique=True, nullable=False, index=True)
    acceptance_type = db.Column(db.String(50), default=AcceptanceType.HIDDEN_WORK.value)
    
    work_section = db.Column(db.String(300), nullable=False)
    work_content = db.Column(db.Text, nullable=False)
    
    construction_team = db.Column(db.String(200))
    team_leader = db.Column(db.String(100))
    team_leader_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    submitter_id = db.Column(db.Integer, db.ForeignKey('users.id'), index=True)
    reviewer_id = db.Column(db.Integer, db.ForeignKey('users.id'), index=True)
    
    quality_standard = db.Column(db.Text)
    inspection_result = db.Column(db.Text)
    measurement_data = db.Column(db.Text)
    
    is_duplicate = db.Column(db.Boolean, default=False)
    duplicate_with_id = db.Column(db.Integer, db.ForeignKey('acceptance_applications.id'))
    
    status = db.Column(db.String(50), default=AcceptanceStatus.DRAFT.value)
    
    review_comment = db.Column(db.Text)
    
    work_start_time = db.Column(db.DateTime)
    work_end_time = db.Column(db.DateTime)
    application_time = db.Column(db.DateTime, default=datetime.utcnow)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    reviewed_at = db.Column(db.DateTime)
    archived_at = db.Column(db.DateTime)
    
    parent = db.relationship('AcceptanceApplication', remote_side=[id], backref='duplicates')
    attachments = db.relationship('AcceptanceAttachment', backref='acceptance_application', lazy='dynamic',
                                   cascade='all, delete-orphan')
    
    def generate_content_hash(self):
        content = f"{self.project_id}:{self.work_section}:{self.work_content}:{self.work_start_time}:{self.work_end_time}"
        return md5(content.encode('utf-8')).hexdigest()
    
    def check_duplicate(self, check_days=30):
        content_hash = self.generate_content_hash()
        
        cutoff_date = datetime.utcnow() - timedelta(days=check_days)
        
        duplicates = AcceptanceApplication.query.filter(
            AcceptanceApplication.project_id == self.project_id,
            AcceptanceApplication.id != self.id,
            AcceptanceApplication.created_at >= cutoff_date,
            AcceptanceApplication.status != AcceptanceStatus.REJECTED.value
        ).all()
        
        for app in duplicates:
            if self._is_content_similar(app):
                return True, app.id
        
        return False, None
    
    def _is_content_similar(self, other):
        if self.work_section != other.work_section:
            return False
        
        if abs((self.work_end_time - self.work_start_time).total_seconds() - 
               (other.work_end_time - other.work_start_time).total_seconds()) < 3600:
            if self.work_content == other.work_content:
                return True
        
        return False
    
    def submit(self, user_id):
        if self.status != AcceptanceStatus.DRAFT.value:
            return False, '非草稿状态，无法提交'
        
        from flask import current_app
        check_days = current_app.config.get('ACCEPTANCE_DUPLICATE_CHECK_DAYS', 30)
        
        is_duplicate, duplicate_id = self.check_duplicate(check_days)
        
        self.submitter_id = user_id
        self.application_time = datetime.utcnow()
        
        if is_duplicate:
            self.is_duplicate = True
            self.duplicate_with_id = duplicate_id
            self.status = AcceptanceStatus.PENDING_REVIEW.value
            db.session.commit()
            return True, f'检测到疑似重复验收单，请监理审核确认 (重复ID: {duplicate_id})'
        else:
            self.status = AcceptanceStatus.PENDING_REVIEW.value
            db.session.commit()
            return True, '已提交，待监理审核'
    
    def review_approve(self, reviewer_id, comment=None):
        if self.status != AcceptanceStatus.PENDING_REVIEW.value:
            return False, '非待审核状态，无法审批'
        
        self.reviewer_id = reviewer_id
        self.review_comment = comment
        self.reviewed_at = datetime.utcnow()
        self.status = AcceptanceStatus.APPROVED.value
        
        return True, '已审核通过'
    
    def review_reject(self, reviewer_id, comment):
        if self.status != AcceptanceStatus.PENDING_REVIEW.value:
            return False, '非待审核状态，无法审批'
        
        self.reviewer_id = reviewer_id
        self.review_comment = comment
        self.reviewed_at = datetime.utcnow()
        self.status = AcceptanceStatus.REJECTED.value
        
        return True, '已拒绝'
    
    def archive(self):
        if self.status != AcceptanceStatus.APPROVED.value:
            return False, '非已通过状态，无法归档'
        
        self.archived_at = datetime.utcnow()
        self.status = AcceptanceStatus.ARCHIVED.value
        
        return True, '已归档入库'
    
    def __repr__(self):
        return f'<AcceptanceApplication {self.application_code}>'


class AcceptanceAttachment(db.Model):
    __tablename__ = 'acceptance_attachments'
    
    id = db.Column(db.Integer, primary_key=True)
    acceptance_application_id = db.Column(db.Integer, db.ForeignKey('acceptance_applications.id'), nullable=False, index=True)
    
    file_name = db.Column(db.String(200), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_type = db.Column(db.String(50))
    
    attachment_type = db.Column(db.String(50))
    
    description = db.Column(db.String(300))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<AcceptanceAttachment {self.file_name}>'
