from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flask_login import LoginManager
from flask_mail import Mail
from flask_apscheduler import APScheduler
from config import config

db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()
login_manager = LoginManager()
mail = Mail()
scheduler = APScheduler()


def create_app(config_name='default'):
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    login_manager.init_app(app)
    mail.init_app(app)
    
    from app.routes.project import project_bp
    from app.routes.daily_log import daily_log_bp
    from app.routes.budget import budget_bp
    from app.routes.acceptance import acceptance_bp
    from app.routes.machinery import machinery_bp
    from app.routes.notification import notification_bp
    from app.routes.auth import auth_bp
    
    app.register_blueprint(project_bp, url_prefix='/api/projects')
    app.register_blueprint(daily_log_bp, url_prefix='/api/daily-logs')
    app.register_blueprint(budget_bp, url_prefix='/api/budgets')
    app.register_blueprint(acceptance_bp, url_prefix='/api/acceptances')
    app.register_blueprint(machinery_bp, url_prefix='/api/machinery')
    app.register_blueprint(notification_bp, url_prefix='/api/notifications')
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    
    with app.app_context():
        db.create_all()
    
    if not app.debug or app.config.get('SCHEDULER_API_ENABLED', True):
        scheduler.init_app(app)
        
        with app.app_context():
            if not scheduler.running:
                scheduler.start()
                
                from app.services.scheduler_service import SchedulerService
                try:
                    SchedulerService.init_scheduler(scheduler)
                    app.logger.info("Scheduler started successfully")
                except Exception as e:
                    app.logger.error(f"Failed to initialize scheduler: {str(e)}")
    
    return app


@login_manager.user_loader
def load_user(user_id):
    from app.models.user import User
    return User.query.get(int(user_id))
