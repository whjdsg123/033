import os
from app import create_app, db
from app.models.user import User
from app.models.project import Project, ProjectEvent
from app.models.daily_log import DailyLog, DailyLogAttachment, DailyLogStatistics
from app.models.budget import BudgetItem, MonthlyFrozenBudget, PaymentApplication, PaymentAttachment
from app.models.acceptance import AcceptanceApplication, AcceptanceAttachment
from app.models.machinery import Machinery, MachineryReservation, MachineryOperationRecord, MaintenanceRecord
from app.models.notification import (
    Message, ToDoItem, NotificationSchedule,
    ConcreteCuringRecord, MaterialArrival, SafetyInspection
)

app = create_app(os.getenv('FLASK_ENV', 'development'))


@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'User': User,
        'Project': Project,
        'ProjectEvent': ProjectEvent,
        'DailyLog': DailyLog,
        'DailyLogAttachment': DailyLogAttachment,
        'DailyLogStatistics': DailyLogStatistics,
        'BudgetItem': BudgetItem,
        'MonthlyFrozenBudget': MonthlyFrozenBudget,
        'PaymentApplication': PaymentApplication,
        'PaymentAttachment': PaymentAttachment,
        'AcceptanceApplication': AcceptanceApplication,
        'AcceptanceAttachment': AcceptanceAttachment,
        'Machinery': Machinery,
        'MachineryReservation': MachineryReservation,
        'MachineryOperationRecord': MachineryOperationRecord,
        'MaintenanceRecord': MaintenanceRecord,
        'Message': Message,
        'ToDoItem': ToDoItem,
        'NotificationSchedule': NotificationSchedule,
        'ConcreteCuringRecord': ConcreteCuringRecord,
        'MaterialArrival': MaterialArrival,
        'SafetyInspection': SafetyInspection
    }


@app.cli.command('init-db')
def init_db():
    db.create_all()
    print('Database initialized!')


@app.cli.command('seed-db')
def seed_db():
    from datetime import datetime, timedelta
    from decimal import Decimal
    
    if not User.query.filter_by(username='admin').first():
        admin = User(
            username='admin',
            email='admin@constructionsite.com',
            real_name='系统管理员',
            role='admin'
        )
        admin.set_password('admin123')
        db.session.add(admin)
    
    if not User.query.filter_by(username='supervisor').first():
        supervisor = User(
            username='supervisor',
            email='supervisor@constructionsite.com',
            real_name='张监理',
            role='supervisor'
        )
        supervisor.set_password('123456')
        db.session.add(supervisor)
    
    if not User.query.filter_by(username='worker').first():
        worker = User(
            username='worker',
            email='worker@constructionsite.com',
            real_name='李施工',
            role='worker',
            operation_level='level_1',
            operation_cert_no='OP-2024-001',
            operation_cert_validity=datetime(2025, 12, 31).date()
        )
        worker.set_password('123456')
        db.session.add(worker)
    
    if not User.query.filter_by(username='foreman').first():
        foreman = User(
            username='foreman',
            email='foreman@constructionsite.com',
            real_name='王工长',
            role='foreman'
        )
        foreman.set_password('123456')
        db.session.add(foreman)
    
    if not Project.query.filter_by(project_code='PJ-2024-001').first():
        project = Project(
            project_code='PJ-2024-001',
            project_name='阳光花园住宅小区项目',
            project_location='北京市朝阳区建国路88号',
            project_type='住宅建筑',
            description='总建筑面积约50000平方米的住宅小区项目，包含3栋高层住宅楼及配套设施。',
            total_budget=Decimal('50000000.00'),
            total_area=Decimal('50000.00'),
            planned_start_date=datetime(2024, 3, 1).date(),
            planned_end_date=datetime(2025, 12, 31).date(),
            status='in_progress',
            owner_unit='阳光地产开发有限公司',
            design_unit='北京建筑设计研究院',
            supervision_unit='诚信监理公司',
            construction_unit='建工集团第一工程分公司'
        )
        db.session.add(project)
        db.session.flush()
        
        budget_items = [
            ('01', '土石方工程', 'subdivision', Decimal('3000000.00')),
            ('01.01', '场地平整', 'partition', Decimal('500000.00')),
            ('01.02', '基础开挖', 'item', Decimal('2500000.00')),
            ('02', '主体结构工程', 'subdivision', Decimal('25000000.00')),
            ('02.01', '钢筋工程', 'item', Decimal('10000000.00')),
            ('02.02', '模板工程', 'item', Decimal('8000000.00')),
            ('02.03', '混凝土工程', 'item', Decimal('7000000.00')),
            ('03', '装饰装修工程', 'subdivision', Decimal('12000000.00')),
            ('04', '安装工程', 'subdivision', Decimal('10000000.00')),
        ]
        
        for code, name, item_type, budget in budget_items:
            bi = BudgetItem(
                project_id=project.id,
                item_code=code,
                item_name=name,
                item_type=item_type,
                total_budget=budget
            )
            db.session.add(bi)
    
    if not Machinery.query.filter_by(machinery_code='TC-001').first():
        machinery = Machinery(
            machinery_code='TC-001',
            machinery_name='塔式起重机',
            machinery_type='塔吊',
            required_operation_level='level_1',
            manufacturer='中联重科',
            model='QTZ80',
            serial_number='SN-2023-TC-001',
            status='idle',
            total_operation_hours=Decimal('1560.50'),
            last_maintenance_hours=Decimal('1500.00')
        )
        db.session.add(machinery)
    
    if not Machinery.query.filter_by(machinery_code='EL-001').first():
        machinery2 = Machinery(
            machinery_code='EL-001',
            machinery_name='施工电梯',
            machinery_type='施工电梯',
            required_operation_level='level_1',
            manufacturer='SCANIA',
            model='SC200/200',
            serial_number='SN-2023-EL-001',
            status='idle',
            total_operation_hours=Decimal('890.25'),
            last_maintenance_hours=Decimal('800.00')
        )
        db.session.add(machinery2)
    
    db.session.commit()
    print('Database seeded with sample data!')


@app.cli.command('check-notifications')
def check_notifications():
    from datetime import datetime, timedelta
    
    print(f'Checking notifications at {datetime.now()}')
    
    from app.models.machinery import Machinery
    machines = Machinery.query.all()
    for machine in machines:
        remaining = machine.get_remaining_maintenance_hours()
        if remaining < 20:
            print(f'  [ALERT] Machinery {machine.machinery_code} needs maintenance soon. Remaining: {remaining} hours')
    
    from app.models.notification import ConcreteCuringRecord
    curing_records = ConcreteCuringRecord.query.filter_by(status='active').all()
    for record in curing_records:
        milestone = record.check_curing_progress()
        if milestone:
            print(f'  [NOTICE] Curing record {record.id}: {milestone}')
    
    from app.models.notification import ToDoItem, ToDoStatus
    todos = ToDoItem.query.filter(
        ToDoItem.status.in_([ToDoStatus.PENDING.value, ToDoStatus.IN_PROGRESS.value])
    ).all()
    for todo in todos:
        if todo.check_expired():
            print(f'  [ALERT] Todo {todo.id} ({todo.title}) has expired')
            db.session.commit()
    
    print('Notification check completed!')


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
