from datetime import datetime, date, timedelta
from decimal import Decimal
from flask import current_app
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.date import DateTrigger
from app import db
from app.models.notification import (
    ConcreteCuringRecord, MaterialArrival, SafetyInspection,
    ToDoItem, ToDoStatus
)
from app.models.machinery import Machinery, MachineryStatus
from app.models.project import Project, ProjectStatus
from app.models.daily_log import DailyLog, DailyLogStatus, DailyLogStatistics
from app.services.notification_service import NotificationService
from app.services.budget_service import BudgetService


class SchedulerService:
    
    @staticmethod
    def init_scheduler(scheduler):
        scheduler.add_job(
            id='check_concrete_curing',
            func=SchedulerService.check_concrete_curing,
            trigger=IntervalTrigger(minutes=30),
            replace_existing=True
        )
        
        scheduler.add_job(
            id='check_machinery_maintenance',
            func=SchedulerService.check_machinery_maintenance,
            trigger=CronTrigger(hour='8,12,16'),
            replace_existing=True
        )
        
        scheduler.add_job(
            id='check_daily_log_missing',
            func=SchedulerService.check_daily_log_missing,
            trigger=CronTrigger(hour=18, minute=0),
            replace_existing=True
        )
        
        scheduler.add_job(
            id='check_budget_warnings',
            func=SchedulerService.check_budget_warnings,
            trigger=CronTrigger(day_of_week='mon', hour=9),
            replace_existing=True
        )
        
        scheduler.add_job(
            id='check_expired_todos',
            func=SchedulerService.check_expired_todos,
            trigger=IntervalTrigger(hours=1),
            replace_existing=True
        )
        
        scheduler.add_job(
            id='check_material_inspection',
            func=SchedulerService.check_material_inspection,
            trigger=CronTrigger(hour='9,15'),
            replace_existing=True
        )
        
        current_app.logger.info("Scheduler initialized with all periodic jobs")
    
    @staticmethod
    def check_concrete_curing():
        current_app.logger.info(f"Checking concrete curing at {datetime.now()}")
        
        active_records = ConcreteCuringRecord.query.filter_by(status='active').all()
        
        for record in active_records:
            if not record.curing_start_date:
                continue
            
            now = datetime.utcnow()
            elapsed_hours = (now - record.curing_start_date).total_seconds() / 3600
            
            milestones = current_app.config.get('CONCRETE_CURING_MILESTONES', [24, 48, 72, 168])
            
            for milestone in milestones:
                reminder_minutes = current_app.config.get('CONCRETE_CURING_REMINDER_MINUTES_BEFORE', 30)
                reminder_hours = milestone - (reminder_minutes / 60)
                
                if reminder_hours <= elapsed_hours < milestone:
                    project = Project.query.get(record.project_id)
                    if project:
                        NotificationService.notify_concrete_curing_milestone(
                            record, milestone, project
                        )
                        current_app.logger.info(f"Sent curing reminder for record {record.id} at {elapsed_hours:.1f} hours (milestone: {milestone}h)")
        
        db.session.commit()
    
    @staticmethod
    def check_machinery_maintenance():
        current_app.logger.info(f"Checking machinery maintenance at {datetime.now()}")
        
        machines = Machinery.query.filter(
            Machinery.status != MachineryStatus.OUT_OF_SERVICE.value
        ).all()
        
        threshold_hours = current_app.config.get('MAINTENANCE_REMINDER_HOURS_THRESHOLD', 20)
        
        for machine in machines:
            remaining = machine.get_remaining_maintenance_hours()
            
            if remaining <= 0:
                project = Project.query.get(machine.project_id)
                NotificationService.notify_machinery_maintenance(machine, is_critical=True)
                current_app.logger.warning(f"CRITICAL: Machinery {machine.machinery_code} needs maintenance NOW")
            
            elif remaining <= threshold_hours:
                project = Project.query.get(machine.project_id)
                NotificationService.notify_machinery_maintenance(machine, is_critical=False)
                current_app.logger.info(f"WARNING: Machinery {machine.machinery_code} needs maintenance soon ({remaining:.1f}h remaining)")
        
        db.session.commit()
    
    @staticmethod
    def check_daily_log_missing():
        current_app.logger.info(f"Checking daily log missing at {datetime.now()}")
        
        reminder_hour = current_app.config.get('DAILY_LOG_MISSING_REMINDER_HOUR', 18)
        
        active_projects = Project.query.filter(
            Project.status.in_([
                ProjectStatus.IN_PROGRESS.value,
                ProjectStatus.ENTERED.value,
                ProjectStatus.ACCEPTING.value
            ])
        ).all()
        
        today = date.today()
        yesterday = today - timedelta(days=1)
        
        for project in active_projects:
            start_date = project.actual_start_date or project.planned_start_date
            if not start_date:
                continue
            
            check_start = max(start_date, yesterday - timedelta(days=7))
            check_end = yesterday
            
            if check_start > check_end:
                continue
            
            missing_dates = DailyLogStatistics.get_missing_log_dates(
                project.id, check_start, check_end
            )
            
            if missing_dates:
                current_app.logger.info(f"Project {project.project_code} missing logs: {missing_dates}")
                NotificationService.notify_daily_log_missing(project, missing_dates)
        
        db.session.commit()
    
    @staticmethod
    def check_budget_warnings():
        current_app.logger.info(f"Checking budget warnings at {datetime.now()}")
        
        active_projects = Project.query.filter(
            Project.status.in_([
                ProjectStatus.IN_PROGRESS.value,
                ProjectStatus.ACCEPTING.value
            ])
        ).all()
        
        for project in active_projects:
            BudgetService.notify_budget_warnings(project.id)
        
        db.session.commit()
    
    @staticmethod
    def check_expired_todos():
        current_app.logger.info(f"Checking expired todos at {datetime.now()}")
        
        now = datetime.utcnow()
        
        pending_todos = ToDoItem.query.filter(
            ToDoItem.status.in_([ToDoStatus.PENDING.value, ToDoStatus.IN_PROGRESS.value])
        ).all()
        
        expired_count = 0
        for todo in pending_todos:
            if todo.check_expired():
                expired_count += 1
                
                if todo.status == ToDoStatus.EXPIRED.value:
                    NotificationService.send_notification(
                        recipient_id=todo.user_id,
                        title=f"待办已过期: {todo.title}",
                        content=f"待办事项「{todo.title}」已过期，请尽快处理！\n原定时限：{todo.due_time or todo.due_date}",
                        message_type='alert',
                        is_important=True,
                        related_type='todo',
                        related_id=todo.id
                    )
        
        if expired_count > 0:
            current_app.logger.info(f"Marked {expired_count} todos as expired")
        
        db.session.commit()
    
    @staticmethod
    def check_material_inspection():
        current_app.logger.info(f"Checking material inspection at {datetime.now()}")
        
        pending_inspections = MaterialArrival.query.filter_by(
            inspection_required=True,
            inspection_status='pending'
        ).all()
        
        now = datetime.utcnow()
        
        for material in pending_inspections:
            if not material.arrival_date:
                continue
            
            elapsed_hours = (now - material.arrival_date).total_seconds() / 3600
            
            if elapsed_hours >= 24:
                project = Project.query.get(material.project_id)
                if project:
                    NotificationService.send_notification(
                        recipient_id=None,
                        title=f"材料检验逾期提醒: {material.material_name}",
                        content=f"""
材料检验逾期提醒：
- 工程：{project.project_name}
- 材料：{material.material_name}
- 规格：{material.specification or '未指定'}
- 进场时间：{material.arrival_date.strftime('%Y-%m-%d %H:%M') if material.arrival_date else '未指定'}
- 已等待：{elapsed_hours:.1f} 小时

请尽快安排质量检验！
""",
                        notification_type='material_inspection',
                        is_important=True,
                        related_type='material_arrival',
                        related_id=material.id
                    )
        
        db.session.commit()
    
    @staticmethod
    def schedule_concrete_curing_reminder(curing_record_id, milestone_hours):
        record = ConcreteCuringRecord.query.get(curing_record_id)
        if not record or not record.curing_start_date:
            return False
        
        reminder_minutes = current_app.config.get('CONCRETE_CURING_REMINDER_MINUTES_BEFORE', 30)
        run_time = record.curing_start_date + timedelta(hours=milestone_hours - (reminder_minutes / 60))
        
        if run_time <= datetime.utcnow():
            return False
        
        from app import scheduler
        
        scheduler.add_job(
            id=f'curing_{curing_record_id}_{milestone_hours}h',
            func=lambda: SchedulerService._send_curing_reminder(curing_record_id, milestone_hours),
            trigger=DateTrigger(run_date=run_time),
            replace_existing=True
        )
        
        current_app.logger.info(f"Scheduled curing reminder for record {curing_record_id} at {run_time}")
        return True
    
    @staticmethod
    def _send_curing_reminder(record_id, milestone_hours):
        record = ConcreteCuringRecord.query.get(record_id)
        if not record:
            return
        
        project = Project.query.get(record.project_id)
        if project:
            NotificationService.notify_concrete_curing_milestone(record, milestone_hours, project)
        
        db.session.commit()
    
    @staticmethod
    def run_manual_check(check_type):
        check_functions = {
            'concrete_curing': SchedulerService.check_concrete_curing,
            'machinery_maintenance': SchedulerService.check_machinery_maintenance,
            'daily_log_missing': SchedulerService.check_daily_log_missing,
            'budget_warnings': SchedulerService.check_budget_warnings,
            'expired_todos': SchedulerService.check_expired_todos,
            'material_inspection': SchedulerService.check_material_inspection
        }
        
        if check_type in check_functions:
            check_functions[check_type]()
            return True, f"Executed {check_type} check"
        
        return False, f"Unknown check type: {check_type}"
