from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flask_login import LoginManager
from config import config

db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()
login_manager = LoginManager()


def create_app(config_name='default'):
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    login_manager.init_app(app)
    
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
    
    return app


@login_manager.user_loader
def load_user(user_id):
    from app.models.user import User
    return User.query.get(int(user_id))
