import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'construction-site-secret-key-2024'
    
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(os.path.dirname(__file__), 'site_management.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = False
    
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or 'jwt-construction-secret-2024'
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=24)
    
    MAIL_SERVER = os.environ.get('MAIL_SERVER') or 'smtp.example.com'
    MAIL_PORT = int(os.environ.get('MAIL_PORT') or 587)
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'true').lower() in ['true', '1', 'yes']
    MAIL_USE_SSL = os.environ.get('MAIL_USE_SSL', 'false').lower() in ['true', '1', 'yes']
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER') or 'noreply@constructionsite.com'
    MAIL_DEBUG = False
    
    SCHEDULER_API_ENABLED = True
    SCHEDULER_TIMEZONE = 'Asia/Shanghai'
    SCHEDULER_JOBSTORES = {
        'default': {'type': 'sqlalchemy', 'engine': None}
    }
    SCHEDULER_EXECUTORS = {
        'default': {'type': 'threadpool', 'max_workers': 20}
    }
    SCHEDULER_JOB_DEFAULTS = {
        'coalesce': True,
        'max_instances': 3,
        'misfire_grace_time': 60
    }
    
    UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    
    QR_CODE_FOLDER = os.path.join(os.path.dirname(__file__), 'qrcodes')
    
    MACHINERY_OPERATION_LEVELS = {
        'level_1': ['塔吊', '施工电梯'],
        'level_2': ['挖掘机', '装载机', '推土机'],
        'level_3': ['电焊机', '切割机', '钢筋弯曲机']
    }
    
    BUDGET_FROZEN_PERCENTAGE = 0.9
    BUDGET_AUTO_ALLOCATE_ENABLED = True
    BUDGET_ALLOCATE_METHOD = 'equal'
    
    ACCEPTANCE_DUPLICATE_CHECK_DAYS = 30
    ACCEPTANCE_DUPLICATE_FORCE_BLOCK = True
    
    MAINTENANCE_INTERVAL_HOURS = 100
    MAINTENANCE_REMINDER_DAYS_BEFORE = 3
    MAINTENANCE_REMINDER_HOURS_THRESHOLD = 20
    
    CONCRETE_CURING_MILESTONES = [24, 48, 72, 168]
    CONCRETE_CURING_REMINDER_MINUTES_BEFORE = 30
    
    MACHINERY_OPERATION_CERT_STRICT_CHECK = True
    MACHINERY_QR_CODE_EXPIRE_MINUTES = 60
    
    NOTIFICATION_CHANNELS = ['site', 'email']
    NOTIFICATION_URGENT_HOURS = 4
    
    DAILY_LOG_MISSING_REMINDER_HOUR = 18

class DevelopmentConfig(Config):
    DEBUG = True
    SQLALCHEMY_ECHO = True
    MAIL_DEBUG = True

class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    SCHEDULER_API_ENABLED = False

class ProductionConfig(Config):
    DEBUG = False
    TESTING = False

config = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
