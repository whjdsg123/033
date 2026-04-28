from datetime import datetime, timedelta
from flask import current_app
from flask_mail import Message
from app import db
from app.models.user import User
from app.models.notification import Message as SiteMessage, MessageType, NotificationType, ToDoItem, ToDoType, ToDoStatus


class NotificationService:
    
    @staticmethod
    def send_site_message(recipient_id, title, content, message_type=MessageType.NOTIFICATION.value,
                          notification_type=None, is_important=False, related_type=None, related_id=None):
        message = SiteMessage(
            recipient_id=recipient_id,
            message_type=message_type,
            notification_type=notification_type,
            title=title,
            content=content,
            is_important=is_important,
            related_type=related_type,
            related_id=related_id
        )
        db.session.add(message)
        db.session.commit()
        return message
    
    @staticmethod
    def send_email(recipient_email, subject, body, html_body=None):
        from app import mail
        
        if not current_app.config.get('MAIL_SERVER') or not current_app.config.get('MAIL_USERNAME'):
            current_app.logger.warning(f"Email not configured - cannot send to {recipient_email}")
            return False
        
        try:
            msg = Message(
                subject=subject,
                recipients=[recipient_email],
                body=body,
                html=html_body
            )
            mail.send(msg)
            current_app.logger.info(f"Email sent to {recipient_email}: {subject}")
            return True
        except Exception as e:
            current_app.logger.error(f"Failed to send email: {str(e)}")
            return False
    
    @staticmethod
    def send_notification(recipient_id, title, content, channels=None, **kwargs):
        if channels is None:
            channels = current_app.config.get('NOTIFICATION_CHANNELS', ['site'])
        
        user = User.query.get(recipient_id)
        if not user:
            return False
        
        results = {}
        
        if 'site' in channels:
            site_msg = NotificationService.send_site_message(
                recipient_id=recipient_id,
                title=title,
                content=content,
                **kwargs
            )
            results['site'] = True
        
        if 'email' in channels and user.email:
            email_sent = NotificationService.send_email(
                recipient_email=user.email,
                subject=f"[工地管理系统] {title}",
                body=content
            )
            results['email'] = email_sent
        
        return results
    
    @staticmethod
    def create_todo(user_id, todo_type, title, description=None, due_date=None, due_time=None,
                    priority='medium', related_type=None, related_id=None):
        todo = ToDoItem(
            user_id=user_id,
            todo_type=todo_type,
            title=title,
            description=description,
            due_date=due_date,
            due_time=due_time,
            priority=priority,
            related_type=related_type,
            related_id=related_id
        )
        db.session.add(todo)
        db.session.commit()
        
        NotificationService.send_site_message(
            recipient_id=user_id,
            title=f"新待办: {title}",
            content=description or title,
            message_type=MessageType.TODO.value,
            related_type='todo',
            related_id=todo.id
        )
        
        return todo
    
    @staticmethod
    def notify_safety_inspection(inspection, project):
        from app.models.notification import SafetyInspection
        
        supervisors = User.query.filter_by(role='supervisor').all()
        project_manager = User.query.filter_by(role='admin').all()
        recipients = supervisors + project_manager
        
        for recipient in recipients:
            title = f"安全检查通知 - {project.project_name}"
            content = f"""
安全检查详情：
- 检查类型：{inspection.inspection_type or '常规检查'}
- 检查位置：{inspection.location or '未指定'}
- 检查时间：{inspection.inspection_date.strftime('%Y-%m-%d %H:%M') if inspection.inspection_date else '未指定'}

检查发现：
{inspection.findings or '无特殊发现'}

{'⚠️ 需要整改' if inspection.rectification_required else ''}
{'整改截止日期：' + inspection.rectification_deadline.strftime('%Y-%m-%d') if inspection.rectification_deadline else ''}
"""
            
            NotificationService.send_notification(
                recipient_id=recipient.id,
                title=title,
                content=content.strip(),
                notification_type=NotificationType.SAFETY_INSPECTION.value,
                is_important=inspection.rectification_required,
                related_type='safety_inspection',
                related_id=inspection.id
            )
            
            if inspection.rectification_required:
                NotificationService.create_todo(
                    user_id=recipient.id,
                    todo_type=ToDoType.SAFETY_INSPECTION.value,
                    title=f"安全整改 - {inspection.location}",
                    description=f"安全检查发现隐患，需要在{inspection.rectification_deadline.strftime('%Y-%m-%d') if inspection.rectification_deadline else '指定日期'}前完成整改",
                    due_date=inspection.rectification_deadline,
                    priority='high',
                    related_type='safety_inspection',
                    related_id=inspection.id
                )
    
    @staticmethod
    def notify_material_arrival(material_arrival, project):
        from app.models.notification import MaterialArrival
        
        warehouse_users = User.query.filter(User.role.in_(['admin', 'foreman'])).all()
        
        for recipient in warehouse_users:
            title = f"材料进场通知 - {project.project_name}"
            content = f"""
材料进场详情：
- 材料名称：{material_arrival.material_name}
- 材料类型：{material_arrival.material_type or '未指定'}
- 规格型号：{material_arrival.specification or '未指定'}
- 数量：{material_arrival.quantity or 0} {material_arrival.unit or ''}
- 供应商：{material_arrival.supplier or '未指定'}
- 批次号：{material_arrival.batch_no or '未指定'}
- 进场时间：{material_arrival.arrival_date.strftime('%Y-%m-%d %H:%M') if material_arrival.arrival_date else '未指定'}
- 存放位置：{material_arrival.warehouse_location or '待分配'}

{'⚠️ 需要质量检验' if material_arrival.inspection_required else ''}
"""
            
            NotificationService.send_notification(
                recipient_id=recipient.id,
                title=title,
                content=content.strip(),
                notification_type=NotificationType.MATERIAL_ARRIVAL.value,
                related_type='material_arrival',
                related_id=material_arrival.id
            )
            
            if material_arrival.inspection_required:
                NotificationService.create_todo(
                    user_id=recipient.id,
                    todo_type='material_inspection',
                    title=f"材料检验 - {material_arrival.material_name}",
                    description=f"新进场材料 {material_arrival.material_name} 需要质量检验",
                    priority='medium',
                    related_type='material_arrival',
                    related_id=material_arrival.id
                )
    
    @staticmethod
    def notify_concrete_curing_milestone(curing_record, milestone_hours, project):
        from app.models.notification import ConcreteCuringRecord
        
        milestone_names = {
            24: '24小时养护检查',
            48: '48小时养护检查',
            72: '72小时养护检查',
            168: '7天养护到期'
        }
        milestone_name = milestone_names.get(milestone_hours, f'{milestone_hours}小时养护节点')
        
        construction_users = User.query.filter(User.role.in_(['foreman', 'worker', 'supervisor'])).all()
        
        for recipient in construction_users:
            title = f"混凝土养护提醒 - {project.project_name}"
            content = f"""
混凝土养护节点提醒：
- 养护位置：{curing_record.location}
- 混凝土标号：{curing_record.concrete_grade or '未指定'}
- 浇筑方量：{curing_record.pouring_volume or 0} m³
- 浇筑时间：{curing_record.pouring_date.strftime('%Y-%m-%d %H:%M') if curing_record.pouring_date else '未指定'}

当前节点：{milestone_name}
⚠️ 请按时进行养护检查并记录！
"""
            
            NotificationService.send_notification(
                recipient_id=recipient.id,
                title=title,
                content=content.strip(),
                notification_type=NotificationType.CONCRETE_CURING.value,
                is_important=True,
                related_type='concrete_curing',
                related_id=curing_record.id
            )
            
            NotificationService.create_todo(
                user_id=recipient.id,
                todo_type=ToDoType.CONCRETE_CURING_CHECK.value,
                title=f"养护检查 - {curing_record.location}",
                description=f"{milestone_name} - 位置: {curing_record.location}",
                priority='high' if milestone_hours >= 168 else 'medium',
                related_type='concrete_curing',
                related_id=curing_record.id
            )
    
    @staticmethod
    def notify_machinery_maintenance(machinery, is_critical=False):
        from app.models.machinery import Machinery
        
        maintenance_users = User.query.filter(User.role.in_(['admin', 'foreman'])).all()
        
        remaining = machinery.get_remaining_maintenance_hours()
        
        for recipient in maintenance_users:
            title = f"{'⚠️ 紧急' if is_critical else ''}机械保养提醒 - {machinery.machinery_name}"
            content = f"""
机械保养提醒：
- 机械编号：{machinery.machinery_code}
- 机械名称：{machinery.machinery_name}
- 机械类型：{machinery.machinery_type}
- 当前运行时长：{float(machinery.total_operation_hours)} 小时
- 上次保养时长：{float(machinery.last_maintenance_hours)} 小时
- 上次保养时间：{machinery.last_maintenance_date.strftime('%Y-%m-%d %H:%M') if machinery.last_maintenance_date else '未记录'}
- 剩余保养时长：{float(remaining)} 小时

{'⚠️ 已超过保养间隔，请立即安排保养！' if is_critical else '请尽快安排保养'}
"""
            
            NotificationService.send_notification(
                recipient_id=recipient.id,
                title=title,
                content=content.strip(),
                notification_type=NotificationType.MAINTENANCE_REMINDER.value,
                is_important=is_critical,
                related_type='machinery',
                related_id=machinery.id
            )
            
            if is_critical:
                NotificationService.create_todo(
                    user_id=recipient.id,
                    todo_type=ToDoType.MAINTENANCE.value,
                    title=f"紧急保养 - {machinery.machinery_name}",
                    description=f"机械 {machinery.machinery_name} 已超过保养间隔，运行时长 {float(machinery.total_operation_hours)} 小时",
                    priority='high',
                    related_type='machinery',
                    related_id=machinery.id
                )
    
    @staticmethod
    def notify_acceptance_pending(acceptance, project):
        from app.models.acceptance import AcceptanceApplication
        
        supervisors = User.query.filter_by(role='supervisor').all()
        
        is_duplicate = acceptance.is_duplicate
        
        for recipient in supervisors:
            title = f"{'⚠️ 疑似重复' if is_duplicate else ''}验收待审核 - {project.project_name}"
            content = f"""
验收申请详情：
- 验收编号：{acceptance.application_code}
- 验收类型：{acceptance.acceptance_type}
- 工作区段：{acceptance.work_section}
- 工作内容：{acceptance.work_content}
- 施工班组：{acceptance.construction_team or '未指定'}
- 班组长：{acceptance.team_leader or '未指定'}
- 申请时间：{acceptance.application_time.strftime('%Y-%m-%d %H:%M') if acceptance.application_time else '未指定'}

{'⚠️ 警告：检测到疑似重复验收单！' if is_duplicate else ''}
{'重复验收单ID：' + str(acceptance.duplicate_with_id) if acceptance.duplicate_with_id else ''}

请及时审核！
"""
            
            NotificationService.send_notification(
                recipient_id=recipient.id,
                title=title,
                content=content.strip(),
                notification_type=NotificationType.ACCEPTANCE_REVIEW.value,
                is_important=is_duplicate,
                related_type='acceptance',
                related_id=acceptance.id
            )
            
            NotificationService.create_todo(
                user_id=recipient.id,
                todo_type=ToDoType.REVIEW_ACCEPTANCE.value,
                title=f"验收审核 - {acceptance.work_section}",
                description=f"{'疑似重复 - ' if is_duplicate else ''}{acceptance.work_content[:100]}",
                priority='high' if is_duplicate else 'medium',
                related_type='acceptance',
                related_id=acceptance.id
            )
    
    @staticmethod
    def notify_payment_pending(payment, project):
        from app.models.budget import PaymentApplication
        
        finance_users = User.query.filter_by(role='admin').all()
        
        for recipient in finance_users:
            title = f"付款申请待审批 - {project.project_name}"
            content = f"""
付款申请详情：
- 申请编号：{payment.application_code}
- 申请日期：{payment.application_date.strftime('%Y-%m-%d') if payment.application_date else '未指定'}
- 申请金额：¥ {float(payment.requested_amount):,.2f}
- 付款原因：{payment.reason or '未指定'}
- 工作说明：{payment.work_description or '未指定'}

请及时审批！
"""
            
            NotificationService.send_notification(
                recipient_id=recipient.id,
                title=title,
                content=content.strip(),
                notification_type=NotificationType.PAYMENT_APPROVAL.value,
                is_important=True,
                related_type='payment',
                related_id=payment.id
            )
            
            NotificationService.create_todo(
                user_id=recipient.id,
                todo_type=ToDoType.REVIEW_PAYMENT.value,
                title=f"付款审批 - ¥{float(payment.requested_amount):,.2f}",
                description=f"付款原因：{payment.reason or '未指定'}",
                priority='high',
                related_type='payment',
                related_id=payment.id
            )
    
    @staticmethod
    def notify_daily_log_missing(project, missing_dates, user_id=None):
        from app.models.project import Project
        
        if user_id:
            recipients = [User.query.get(user_id)]
        else:
            recipients = User.query.filter(User.role.in_(['foreman', 'supervisor', 'admin'])).all()
        
        missing_dates_str = ', '.join([d.strftime('%Y-%m-%d') for d in missing_dates])
        
        for recipient in recipients:
            if not recipient:
                continue
                
            title = f"施工日志缺失提醒 - {project.project_name}"
            content = f"""
施工日志缺失提醒：
- 工程名称：{project.project_name}
- 工程编号：{project.project_code}

缺失日志日期：
{missing_dates_str}

请及时补录施工日志！
"""
            
            NotificationService.send_notification(
                recipient_id=recipient.id,
                title=title,
                content=content.strip(),
                notification_type=NotificationType.PROJECT_EVENT.value,
                is_important=True,
                related_type='project',
                related_id=project.id
            )
            
            if len(missing_dates) > 0:
                NotificationService.create_todo(
                    user_id=recipient.id,
                    todo_type='daily_log_missing',
                    title=f"补录日志 - {project.project_name}",
                    description=f"缺失 {len(missing_dates)} 天的施工日志需要补录",
                    priority='high',
                    related_type='project',
                    related_id=project.id
                )
