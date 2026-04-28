from datetime import datetime, date
from decimal import Decimal, ROUND_HALF_UP
from calendar import monthrange
from flask import current_app
from app import db
from app.models.project import Project
from app.models.budget import BudgetItem, BudgetItemType, MonthlyFrozenBudget
from app.services.notification_service import NotificationService


class BudgetService:
    
    @staticmethod
    def calculate_project_months(project):
        if not project.planned_start_date or not project.planned_end_date:
            return None, None
        
        start = project.planned_start_date
        end = project.planned_end_date
        
        total_months = (end.year - start.year) * 12 + (end.month - start.month) + 1
        
        return start, end, total_months
    
    @staticmethod
    def allocate_budget_equally(budget_item, start_date, end_date, total_months):
        if total_months <= 0:
            return []
        
        total_budget = budget_item.total_budget
        if total_budget <= 0:
            return []
        
        monthly_amount = total_budget / Decimal(total_months)
        monthly_amount = monthly_amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        
        allocations = []
        current_date = start_date
        
        for month in range(total_months):
            year = current_date.year
            month_num = current_date.month
            
            if month == total_months - 1:
                allocated_so_far = sum(a['amount'] for a in allocations)
                amount = total_budget - allocated_so_far
            else:
                amount = monthly_amount
            
            allocations.append({
                'budget_item_id': budget_item.id,
                'year': year,
                'month': month_num,
                'monthly_budget': amount
            })
            
            if current_date.month == 12:
                current_date = date(current_date.year + 1, 1, 1)
            else:
                current_date = date(current_date.year, current_date.month + 1, 1)
        
        return allocations
    
    @staticmethod
    def allocate_budget_by_progress(budget_item, start_date, end_date, total_months, project):
        if total_months <= 0:
            return []
        
        total_budget = budget_item.total_budget
        if total_budget <= 0:
            return []
        
        s_curve = BudgetService.generate_s_curve(total_months)
        
        allocations = []
        current_date = start_date
        
        for month in range(total_months):
            year = current_date.year
            month_num = current_date.month
            
            if month == 0:
                prev_percent = Decimal(0)
            else:
                prev_percent = s_curve[month - 1]
            
            current_percent = s_curve[month]
            month_percent = current_percent - prev_percent
            
            amount = (total_budget * month_percent).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            
            if month == total_months - 1:
                allocated_so_far = sum(a['amount'] for a in allocations)
                amount = total_budget - allocated_so_far
            
            allocations.append({
                'budget_item_id': budget_item.id,
                'year': year,
                'month': month_num,
                'monthly_budget': amount
            })
            
            if current_date.month == 12:
                current_date = date(current_date.year + 1, 1, 1)
            else:
                current_date = date(current_date.year, current_date.month + 1, 1)
        
        return allocations
    
    @staticmethod
    def generate_s_curve(total_months):
        s_curve = []
        for i in range(total_months):
            progress = (i + 1) / total_months
            k = 6
            s_value = Decimal(1) / (Decimal(1) + Decimal((1 - progress) / progress) ** Decimal(-k))
            s_value = s_value.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)
            s_curve.append(s_value)
        
        if s_curve:
            s_curve[-1] = Decimal('1.0000')
        
        return s_curve
    
    @staticmethod
    def auto_allocate_project_budget(project_id, method=None):
        project = Project.query.get(project_id)
        if not project:
            return False, '工程不存在'
        
        start_date, end_date, total_months = BudgetService.calculate_project_months(project)
        if not start_date or total_months <= 0:
            return False, '工程未设置计划工期，无法自动分摊'
        
        if method is None:
            method = current_app.config.get('BUDGET_ALLOCATE_METHOD', 'equal')
        
        budget_items = BudgetItem.query.filter_by(
            project_id=project_id,
            item_type=BudgetItemType.ITEM.value
        ).all()
        
        if not budget_items:
            budget_items = BudgetItem.query.filter_by(project_id=project_id).all()
        
        if not budget_items:
            return False, '工程没有预算项'
        
        allocated_count = 0
        for budget_item in budget_items:
            existing_allocations = MonthlyFrozenBudget.query.filter_by(
                budget_item_id=budget_item.id
            ).first()
            
            if existing_allocations and existing_allocations.monthly_budget > 0:
                continue
            
            if method == 's_curve':
                allocations = BudgetService.allocate_budget_by_progress(
                    budget_item, start_date, end_date, total_months, project
                )
            else:
                allocations = BudgetService.allocate_budget_equally(
                    budget_item, start_date, end_date, total_months
                )
            
            for alloc in allocations:
                existing = MonthlyFrozenBudget.query.filter_by(
                    budget_item_id=alloc['budget_item_id'],
                    year=alloc['year'],
                    month=alloc['month']
                ).first()
                
                if existing:
                    existing.monthly_budget = alloc['monthly_budget']
                else:
                    monthly = MonthlyFrozenBudget(
                        budget_item_id=alloc['budget_item_id'],
                        year=alloc['year'],
                        month=alloc['month'],
                        monthly_budget=alloc['monthly_budget'],
                        frozen_amount=Decimal(0)
                    )
                    db.session.add(monthly)
                
                allocated_count += 1
        
        db.session.commit()
        
        return True, f'已成功分摊 {allocated_count} 个月度预算'
    
    @staticmethod
    def check_budget_exceeded(budget_item, amount):
        remaining = budget_item.get_remaining_amount()
        return amount > remaining
    
    @staticmethod
    def check_monthly_budget_exceeded(budget_item, amount, year, month):
        from flask import current_app
        
        frozen_percentage = current_app.config.get('BUDGET_FROZEN_PERCENTAGE', 0.9)
        
        monthly_record = MonthlyFrozenBudget.query.filter_by(
            budget_item_id=budget_item.id,
            year=year,
            month=month
        ).first()
        
        if not monthly_record:
            return False, '未设置月度预算'
        
        max_frozen = monthly_record.monthly_budget * Decimal(frozen_percentage)
        new_total = monthly_record.frozen_amount + amount
        
        if new_total > max_frozen:
            return True, f'月度冻结额度超限。最多可冻结: {float(max_frozen):,.2f}元，当前已冻结: {float(monthly_record.frozen_amount):,.2f}元，申请: {float(amount):,.2f}元'
        
        return False, None
    
    @staticmethod
    def get_budget_warnings(project_id):
        warnings = []
        
        budget_items = BudgetItem.query.filter_by(project_id=project_id).all()
        
        for item in budget_items:
            remaining = item.get_remaining_amount()
            total = item.total_budget
            
            if total > 0:
                remaining_percent = (remaining / total) * 100
                
                if remaining_percent < 10:
                    warnings.append({
                        'type': 'critical',
                        'budget_item_id': item.id,
                        'item_code': item.item_code,
                        'item_name': item.item_name,
                        'total_budget': float(total),
                        'paid_amount': float(item.paid_amount),
                        'remaining_amount': float(remaining),
                        'remaining_percent': float(remaining_percent),
                        'message': f'预算剩余不足10%，请关注！'
                    })
                elif remaining_percent < 20:
                    warnings.append({
                        'type': 'warning',
                        'budget_item_id': item.id,
                        'item_code': item.item_code,
                        'item_name': item.item_name,
                        'total_budget': float(total),
                        'paid_amount': float(item.paid_amount),
                        'remaining_amount': float(remaining),
                        'remaining_percent': float(remaining_percent),
                        'message': f'预算剩余不足20%'
                    })
        
        return warnings
    
    @staticmethod
    def notify_budget_warnings(project_id):
        warnings = BudgetService.get_budget_warnings(project_id)
        
        if not warnings:
            return
        
        project = Project.query.get(project_id)
        if not project:
            return
        
        finance_users = User.query.filter(User.role.in_(['admin', 'foreman'])).all()
        
        for warning in warnings:
            for recipient in finance_users:
                title = f"预算预警 - {warning['item_name']}"
                content = f"""
预算预警通知：
- 工程名称：{project.project_name}
- 预算项：{warning['item_code']} - {warning['item_name']}
- 总预算：¥ {warning['total_budget']:,.2f}
- 已支付：¥ {warning['paid_amount']:,.2f}
- 剩余金额：¥ {warning['remaining_amount']:,.2f}
- 剩余比例：{warning['remaining_percent']:.1f}%

警告：{warning['message']}
"""
                
                NotificationService.send_notification(
                    recipient_id=recipient.id,
                    title=title,
                    content=content.strip(),
                    notification_type='budget_warning',
                    is_important=warning['type'] == 'critical',
                    related_type='budget_item',
                    related_id=warning['budget_item_id']
                )


from app.models.user import User
