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
    BLOCKED = 'blocked'
    ARCHIVED = 'archived'


class AcceptanceType(Enum):
    HIDDEN_WORK = 'hidden_work'
    INSPECTION = 'inspection'
    PARTITION = 'partition'
    SUBDIVISION = 'subdivision'
    FINAL = 'final'


class DuplicateCheckLevel(Enum):
    STRICT = 'strict'
    MODERATE = 'moderate'
    LENIENT = 'lenient'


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
    duplicate_confidence = db.Column(db.Numeric(5, 2), default=Decimal('0.00'))
    
    status = db.Column(db.String(50), default=AcceptanceStatus.DRAFT.value)
    
    review_comment = db.Column(db.Text)
    block_reason = db.Column(db.Text)
    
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
    check_history = db.relationship('DuplicateCheckHistory', backref='acceptance_application', lazy='dynamic',
                                     cascade='all, delete-orphan')
    
    def generate_content_hash(self):
        content_parts = [
            str(self.project_id),
            str(self.work_section),
            str(self.work_content),
        ]
        
        if self.work_start_time:
            content_parts.append(self.work_start_time.strftime('%Y-%m-%d'))
        if self.work_end_time:
            content_parts.append(self.work_end_time.strftime('%Y-%m-%d'))
        if self.construction_team:
            content_parts.append(str(self.construction_team))
        
        content = '|'.join(content_parts)
        return md5(content.encode('utf-8')).hexdigest()
    
    def check_duplicate(self, check_days=30, level=DuplicateCheckLevel.STRICT):
        cutoff_date = datetime.utcnow() - timedelta(days=check_days)
        
        base_query = AcceptanceApplication.query.filter(
            AcceptanceApplication.project_id == self.project_id,
            AcceptanceApplication.id != self.id,
            AcceptanceApplication.created_at >= cutoff_date,
            AcceptanceApplication.status.notin_([
                AcceptanceStatus.REJECTED.value,
                AcceptanceStatus.BLOCKED.value
            ])
        )
        
        duplicates = base_query.all()
        
        for app in duplicates:
            confidence = self._calculate_similarity(app, level)
            if confidence >= self._get_threshold(level):
                return True, app.id, confidence
        
        return False, None, Decimal('0.00')
    
    def _calculate_similarity(self, other, level):
        score = Decimal('0.00')
        max_score = Decimal('100.00')
        
        if self.work_section == other.work_section:
            score += Decimal('40.00')
        
        if self.work_content == other.work_content:
            score += Decimal('30.00')
        elif self.work_content and other.work_content:
            content_similarity = self._text_similarity(self.work_content, other.work_content)
            score += Decimal(str(content_similarity * 30))
        
        if self.work_start_time and other.work_start_time and self.work_end_time and other.work_end_time:
            self_duration = (self.work_end_time - self.work_start_time).total_seconds()
            other_duration = (other.work_end_time - other.work_start_time).total_seconds()
            
            if abs(self_duration - other_duration) < 3600:
                score += Decimal('15.00')
            
            if self.work_start_time.date() == other.work_start_time.date():
                score += Decimal('15.00')
        else:
            if self.created_at and other.created_at:
                if abs((self.created_at - other.created_at).total_seconds()) < 86400:
                    score += Decimal('20.00')
        
        if self.construction_team and other.construction_team:
            if self.construction_team == other.construction_team:
                score += Decimal('10.00')
        
        return min(score, max_score)
    
    def _text_similarity(self, text1, text2):
        if not text1 or not text2:
            return 0.0
        
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1 & words2
        union = words1 | words2
        
        return len(intersection) / len(union) if union else 0.0
    
    def _get_threshold(self, level):
        thresholds = {
            DuplicateCheckLevel.STRICT: Decimal('60.00'),
            DuplicateCheckLevel.MODERATE: Decimal('80.00'),
            DuplicateCheckLevel.LENIENT: Decimal('95.00')
        }
        return thresholds.get(level, Decimal('70.00'))
    
    def submit(self, user_id):
        if self.status != AcceptanceStatus.DRAFT.value:
            return False, '非草稿状态，无法提交'
        
        from flask import current_app
        
        check_days = current_app.config.get('ACCEPTANCE_DUPLICATE_CHECK_DAYS', 30)
        force_block = current_app.config.get('ACCEPTANCE_DUPLICATE_FORCE_BLOCK', True)
        
        is_duplicate, duplicate_id, confidence = self.check_duplicate(check_days)
        
        check_history = DuplicateCheckHistory(
            acceptance_application_id=self.id,
            is_duplicate=is_duplicate,
            duplicate_with_id=duplicate_id,
            confidence=confidence,
            check_time=datetime.utcnow(),
            check_days=check_days
        )
        db.session.add(check_history)
        
        self.submitter_id = user_id
        self.application_time = datetime.utcnow()
        self.is_duplicate = is_duplicate
        self.duplicate_with_id = duplicate_id
        self.duplicate_confidence = confidence
        
        if is_duplicate and force_block:
            self.status = AcceptanceStatus.BLOCKED.value
            self.block_reason = f'系统检测到高度疑似重复验收单（相似度：{float(confidence):.1f}%），与ID为 {duplicate_id} 的验收单重复。如需提交，请联系监理人工审核。'
            db.session.commit()
            
            duplicate_app = AcceptanceApplication.query.get(duplicate_id)
            duplicate_info = ''
            if duplicate_app:
                duplicate_info = f"""
重复验收单信息：
- 验收编号：{duplicate_app.application_code}
- 工作区段：{duplicate_app.work_section}
- 工作内容：{duplicate_app.work_content}
- 申请时间：{duplicate_app.application_time.strftime('%Y-%m-%d %H:%M') if duplicate_app.application_time else '未记录'}
- 当前状态：{duplicate_app.status}
"""
            
            return False, f"""
⚠️ 提交被拦截！
检测到高度疑似重复验收单，相似度：{float(confidence):.1f}%

{duplicate_info}

{self.block_reason}
"""
        
        elif is_duplicate:
            self.status = AcceptanceStatus.PENDING_REVIEW.value
            db.session.commit()
            return True, f'检测到疑似重复验收单（相似度：{float(confidence):.1f}%），已提交监理人工审核确认（重复ID: {duplicate_id}）'
        
        else:
            self.status = AcceptanceStatus.PENDING_REVIEW.value
            db.session.commit()
            return True, '已提交，待监理审核'
    
    def unblock(self, reviewer_id, comment=None):
        if self.status != AcceptanceStatus.BLOCKED.value:
            return False, '非拦截状态，无法解除拦截'
        
        self.status = AcceptanceStatus.PENDING_REVIEW.value
        self.reviewer_id = reviewer_id
        if comment:
            self.review_comment = (self.review_comment or '') + f'\n[解除拦截备注]: {comment}'
        
        db.session.commit()
        return True, '已解除拦截，进入审核流程'
    
    def review_approve(self, reviewer_id, comment=None):
        if self.status not in [AcceptanceStatus.PENDING_REVIEW.value, AcceptanceStatus.BLOCKED.value]:
            return False, '非待审核状态，无法审批'
        
        self.reviewer_id = reviewer_id
        self.review_comment = comment
        self.reviewed_at = datetime.utcnow()
        self.status = AcceptanceStatus.APPROVED.value
        
        return True, '已审核通过'
    
    def review_reject(self, reviewer_id, comment):
        if self.status not in [AcceptanceStatus.PENDING_REVIEW.value, AcceptanceStatus.BLOCKED.value]:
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


class DuplicateCheckHistory(db.Model):
    __tablename__ = 'duplicate_check_history'
    
    id = db.Column(db.Integer, primary_key=True)
    acceptance_application_id = db.Column(db.Integer, db.ForeignKey('acceptance_applications.id'), nullable=False, index=True)
    
    is_duplicate = db.Column(db.Boolean, nullable=False)
    duplicate_with_id = db.Column(db.Integer)
    confidence = db.Column(db.Numeric(5, 2), default=Decimal('0.00'))
    
    check_time = db.Column(db.DateTime, default=datetime.utcnow)
    check_days = db.Column(db.Integer, default=30)
    check_level = db.Column(db.String(20), default='strict')
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<DuplicateCheckHistory {self.acceptance_application_id}>'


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
