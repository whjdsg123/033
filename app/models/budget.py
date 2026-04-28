from datetime import datetime, date
from enum import Enum
from decimal import Decimal
from app import db


class BudgetItemType(Enum):
    SUBDIVISION = 'subdivision'
    PARTITION = 'partition'
    ITEM = 'item'


class PaymentStatus(Enum):
    DRAFT = 'draft'
    SUBMITTED = 'submitted'
    APPROVED = 'approved'
    PAID = 'paid'
    REJECTED = 'rejected'


class BudgetItem(db.Model):
    __tablename__ = 'budget_items'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False, index=True)
    
    item_code = db.Column(db.String(100), nullable=False)
    item_name = db.Column(db.String(300), nullable=False)
    item_type = db.Column(db.String(50), default=BudgetItemType.ITEM.value)
    
    parent_id = db.Column(db.Integer, db.ForeignKey('budget_items.id'), index=True)
    
    unit = db.Column(db.String(50))
    quantity = db.Column(db.Numeric(18, 4), default=0)
    unit_price = db.Column(db.Numeric(18, 2), default=0.00)
    total_budget = db.Column(db.Numeric(18, 2), default=0.00)
    
    frozen_amount = db.Column(db.Numeric(18, 2), default=0.00)
    paid_amount = db.Column(db.Numeric(18, 2), default=0.00)
    pending_amount = db.Column(db.Numeric(18, 2), default=0.00)
    
    description = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    parent = db.relationship('BudgetItem', remote_side=[id], backref='children')
    payment_applications = db.relationship('PaymentApplication', backref='budget_item', lazy='dynamic')
    monthly_frozen = db.relationship('MonthlyFrozenBudget', backref='budget_item', lazy='dynamic')
    
    def get_available_amount(self):
        return self.total_budget - self.frozen_amount - self.paid_amount - self.pending_amount
    
    def get_remaining_amount(self):
        return self.total_budget - self.paid_amount
    
    def can_request_payment(self, amount):
        available = self.get_available_amount()
        return amount <= available and amount > 0
    
    def freeze_amount(self, amount, year, month):
        if not self.can_request_payment(amount):
            return False, '可用余额不足'
        
        from flask import current_app
        frozen_percentage = current_app.config.get('BUDGET_FROZEN_PERCENTAGE', 0.9)
        
        monthly_budget = self.get_monthly_budget(year, month)
        if monthly_budget is None:
            existing_frozen = MonthlyFrozenBudget.query.filter_by(
                budget_item_id=self.id,
                year=year,
                month=month
            ).first()
            if not existing_frozen:
                monthly_frozen = MonthlyFrozenBudget(
                    budget_item_id=self.id,
                    year=year,
                    month=month,
                    monthly_budget=Decimal(0),
                    frozen_amount=Decimal(0)
                )
                db.session.add(monthly_frozen)
            return True, '未设置月度预算，无需冻结'
        
        max_frozen = monthly_budget * Decimal(frozen_percentage)
        current_frozen = self.get_current_frozen_amount(year, month)
        new_total_frozen = current_frozen + amount
        
        if new_total_frozen > max_frozen:
            return False, f'月度冻结额度超限，最多可冻结{max_frozen}元'
        
        monthly_frozen = MonthlyFrozenBudget.query.filter_by(
            budget_item_id=self.id,
            year=year,
            month=month
        ).first()
        
        if monthly_frozen:
            monthly_frozen.frozen_amount += amount
        else:
            monthly_frozen = MonthlyFrozenBudget(
                budget_item_id=self.id,
                year=year,
                month=month,
                monthly_budget=monthly_budget,
                frozen_amount=amount
            )
            db.session.add(monthly_frozen)
        
        self.frozen_amount += amount
        return True, '冻结成功'
    
    def get_monthly_budget(self, year, month):
        monthly_record = MonthlyFrozenBudget.query.filter_by(
            budget_item_id=self.id,
            year=year,
            month=month
        ).first()
        
        if monthly_record and monthly_record.monthly_budget > 0:
            return monthly_record.monthly_budget
        
        if self.children:
            return sum(child.get_monthly_budget(year, month) or Decimal(0) for child in self.children)
        
        return self.total_budget / Decimal(12) if self.total_budget > 0 else Decimal(0)
    
    def get_current_frozen_amount(self, year, month):
        monthly = MonthlyFrozenBudget.query.filter_by(
            budget_item_id=self.id,
            year=year,
            month=month
        ).first()
        return monthly.frozen_amount if monthly else Decimal(0)
    
    def __repr__(self):
        return f'<BudgetItem {self.item_code} - {self.item_name}>'


class MonthlyFrozenBudget(db.Model):
    __tablename__ = 'monthly_frozen_budgets'
    
    id = db.Column(db.Integer, primary_key=True)
    budget_item_id = db.Column(db.Integer, db.ForeignKey('budget_items.id'), nullable=False, index=True)
    
    year = db.Column(db.Integer, nullable=False)
    month = db.Column(db.Integer, nullable=False)
    
    monthly_budget = db.Column(db.Numeric(18, 2), default=0.00)
    frozen_amount = db.Column(db.Numeric(18, 2), default=0.00)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('budget_item_id', 'year', 'month'),)
    
    def get_remaining_frozen(self):
        from flask import current_app
        frozen_percentage = current_app.config.get('BUDGET_FROZEN_PERCENTAGE', 0.9)
        max_frozen = self.monthly_budget * Decimal(frozen_percentage)
        return max_frozen - self.frozen_amount
    
    def __repr__(self):
        return f'<MonthlyFrozenBudget {self.budget_item_id} - {self.year}-{self.month}>'


class PaymentApplication(db.Model):
    __tablename__ = 'payment_applications'
    
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False, index=True)
    budget_item_id = db.Column(db.Integer, db.ForeignKey('budget_items.id'), nullable=False, index=True)
    
    application_code = db.Column(db.String(100), unique=True, nullable=False, index=True)
    application_date = db.Column(db.Date, default=date.today)
    
    applicant_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    approver_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    requested_amount = db.Column(db.Numeric(18, 2), nullable=False)
    payment_amount = db.Column(db.Numeric(18, 2))
    
    payment_month = db.Column(db.Date)
    
    reason = db.Column(db.Text)
    work_description = db.Column(db.Text)
    
    status = db.Column(db.String(50), default=PaymentStatus.DRAFT.value)
    
    rejection_reason = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    approved_at = db.Column(db.DateTime)
    paid_at = db.Column(db.DateTime)
    
    attachments = db.relationship('PaymentAttachment', backref='payment_application', lazy='dynamic',
                                   cascade='all, delete-orphan')
    
    def submit(self):
        if self.status != PaymentStatus.DRAFT.value:
            return False, '非草稿状态，无法提交'
        
        budget_item = BudgetItem.query.get(self.budget_item_id)
        if not budget_item:
            return False, '预算项目不存在'
        
        if self.payment_month:
            year = self.payment_month.year
            month = self.payment_month.month
            success, message = budget_item.freeze_amount(self.requested_amount, year, month)
            if not success:
                return False, message
        else:
            if not budget_item.can_request_payment(self.requested_amount):
                return False, f'可用余额不足，剩余可用: {budget_item.get_available_amount()}元'
        
        budget_item.pending_amount += self.requested_amount
        self.status = PaymentStatus.SUBMITTED.value
        return True, '提交成功'
    
    def approve(self, approver_id, approved_amount=None):
        if self.status != PaymentStatus.SUBMITTED.value:
            return False, '非待审批状态，无法审批'
        
        budget_item = BudgetItem.query.get(self.budget_item_id)
        if not budget_item:
            return False, '预算项目不存在'
        
        actual_amount = approved_amount if approved_amount else self.requested_amount
        
        if actual_amount > self.requested_amount:
            return False, '审批金额不能大于申请金额'
        
        self.payment_amount = actual_amount
        self.approver_id = approver_id
        self.approved_at = datetime.utcnow()
        self.status = PaymentStatus.APPROVED.value
        
        return True, '审批通过'
    
    def reject(self, approver_id, reason):
        if self.status != PaymentStatus.SUBMITTED.value:
            return False, '非待审批状态，无法拒绝'
        
        budget_item = BudgetItem.query.get(self.budget_item_id)
        if budget_item:
            budget_item.pending_amount -= self.requested_amount
            if self.payment_month:
                year = self.payment_month.year
                month = self.payment_month.month
                monthly = MonthlyFrozenBudget.query.filter_by(
                    budget_item_id=budget_item.id,
                    year=year,
                    month=month
                ).first()
                if monthly:
                    monthly.frozen_amount -= self.requested_amount
        
        self.approver_id = approver_id
        self.rejection_reason = reason
        self.status = PaymentStatus.REJECTED.value
        
        return True, '已拒绝'
    
    def confirm_paid(self):
        if self.status != PaymentStatus.APPROVED.value:
            return False, '非已审批状态，无法确认支付'
        
        budget_item = BudgetItem.query.get(self.budget_item_id)
        if not budget_item:
            return False, '预算项目不存在'
        
        actual_amount = self.payment_amount or self.requested_amount
        budget_item.pending_amount -= self.requested_amount
        budget_item.paid_amount += actual_amount
        
        if self.requested_amount > actual_amount:
            budget_item.frozen_amount -= (self.requested_amount - actual_amount)
        
        self.paid_at = datetime.utcnow()
        self.status = PaymentStatus.PAID.value
        
        return True, '已确认支付'
    
    def __repr__(self):
        return f'<PaymentApplication {self.application_code}>'


class PaymentAttachment(db.Model):
    __tablename__ = 'payment_attachments'
    
    id = db.Column(db.Integer, primary_key=True)
    payment_application_id = db.Column(db.Integer, db.ForeignKey('payment_applications.id'), nullable=False, index=True)
    
    file_name = db.Column(db.String(200), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_type = db.Column(db.String(50))
    
    description = db.Column(db.String(300))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<PaymentAttachment {self.file_name}>'
