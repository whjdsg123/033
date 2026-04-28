from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db


class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    real_name = db.Column(db.String(80), nullable=False)
    phone = db.Column(db.String(20))
    role = db.Column(db.String(50), nullable=False)
    
    operation_level = db.Column(db.String(20))
    operation_cert_no = db.Column(db.String(100))
    operation_cert_validity = db.Column(db.Date)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    
    created_daily_logs = db.relationship('DailyLog', backref='creator', lazy='dynamic',
                                         foreign_keys='DailyLog.creator_id')
    reviewed_logs = db.relationship('DailyLog', backref='reviewer', lazy='dynamic',
                                    foreign_keys='DailyLog.reviewer_id')
    created_projects = db.relationship('Project', backref='creator', lazy='dynamic',
                                       foreign_keys='Project.creator_id')
    payment_applications = db.relationship('PaymentApplication', backref='applicant', lazy='dynamic')
    approved_payments = db.relationship('PaymentApplication', backref='approver', lazy='dynamic',
                                         foreign_keys='PaymentApplication.approver_id')
    acceptance_applications = db.relationship('AcceptanceApplication', backref='submitter', lazy='dynamic')
    reviewed_acceptances = db.relationship('AcceptanceApplication', backref='reviewer', lazy='dynamic',
                                             foreign_keys='AcceptanceApplication.reviewer_id')
    machinery_reservations = db.relationship('MachineryReservation', backref='operator', lazy='dynamic')
    operation_records = db.relationship('MachineryOperationRecord', backref='operator', lazy='dynamic')
    sent_messages = db.relationship('Message', backref='sender', lazy='dynamic',
                                     foreign_keys='Message.sender_id')
    received_messages = db.relationship('Message', backref='recipient', lazy='dynamic',
                                         foreign_keys='Message.recipient_id')
    to_do_items = db.relationship('ToDoItem', backref='user', lazy='dynamic')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def has_operation_level(self, required_level):
        if not self.operation_level:
            return False
        
        level_order = ['level_3', 'level_2', 'level_1']
        try:
            user_index = level_order.index(self.operation_level)
            required_index = level_order.index(required_level)
            return user_index <= required_index
        except ValueError:
            return False
    
    def is_operation_cert_valid(self):
        if not self.operation_cert_validity:
            return False
        return self.operation_cert_validity >= datetime.utcnow().date()
    
    def __repr__(self):
        return f'<User {self.username}>'
