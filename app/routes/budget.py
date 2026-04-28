from datetime import datetime, date
from decimal import Decimal
from flask import Blueprint, request, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required
from app import db
from app.models.budget import BudgetItem, BudgetItemType, MonthlyFrozenBudget, PaymentApplication, PaymentStatus

budget_bp = Blueprint('budget', __name__)


@budget_bp.route('/items', methods=['GET'])
@jwt_required()
def get_budget_items():
    project_id = request.args.get('project_id', type=int)
    item_type = request.args.get('item_type')
    
    query = BudgetItem.query
    
    if project_id:
        query = query.filter_by(project_id=project_id)
    if item_type:
        query = query.filter_by(item_type=item_type)
    
    items = query.order_by(BudgetItem.item_code).all()
    
    return jsonify([{
        'id': i.id,
        'project_id': i.project_id,
        'item_code': i.item_code,
        'item_name': i.item_name,
        'item_type': i.item_type,
        'parent_id': i.parent_id,
        'unit': i.unit,
        'quantity': float(i.quantity) if i.quantity else 0,
        'unit_price': float(i.unit_price) if i.unit_price else 0,
        'total_budget': float(i.total_budget) if i.total_budget else 0,
        'frozen_amount': float(i.frozen_amount) if i.frozen_amount else 0,
        'paid_amount': float(i.paid_amount) if i.paid_amount else 0,
        'pending_amount': float(i.pending_amount) if i.pending_amount else 0,
        'available_amount': float(i.get_available_amount()),
        'remaining_amount': float(i.get_remaining_amount()),
        'description': i.description
    } for i in items]), 200


@budget_bp.route('/items/<int:item_id>', methods=['GET'])
@jwt_required()
def get_budget_item(item_id):
    item = BudgetItem.query.get(item_id)
    
    if not item:
        return jsonify({'message': '预算项目不存在'}), 404
    
    return jsonify({
        'id': item.id,
        'project_id': item.project_id,
        'item_code': item.item_code,
        'item_name': item.item_name,
        'item_type': item.item_type,
        'parent_id': item.parent_id,
        'unit': item.unit,
        'quantity': float(item.quantity) if item.quantity else 0,
        'unit_price': float(item.unit_price) if item.unit_price else 0,
        'total_budget': float(item.total_budget) if item.total_budget else 0,
        'frozen_amount': float(item.frozen_amount) if item.frozen_amount else 0,
        'paid_amount': float(item.paid_amount) if item.paid_amount else 0,
        'pending_amount': float(item.pending_amount) if item.pending_amount else 0,
        'available_amount': float(item.get_available_amount()),
        'remaining_amount': float(item.get_remaining_amount()),
        'description': item.description,
        'created_at': str(item.created_at),
        'updated_at': str(item.updated_at)
    }), 200


@budget_bp.route('/items', methods=['POST'])
@jwt_required()
def create_budget_item():
    data = request.get_json()
    
    if not data or not data.get('project_id') or not data.get('item_code') or not data.get('item_name'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    if BudgetItem.query.filter_by(
        project_id=data['project_id'],
        item_code=data['item_code']
    ).first():
        return jsonify({'message': '该工程下预算项编号已存在'}), 400
    
    item = BudgetItem(
        project_id=data['project_id'],
        item_code=data['item_code'],
        item_name=data['item_name'],
        item_type=data.get('item_type', BudgetItemType.ITEM.value),
        parent_id=data.get('parent_id'),
        unit=data.get('unit'),
        quantity=data.get('quantity', 0),
        unit_price=data.get('unit_price', 0),
        total_budget=data.get('total_budget', 0),
        description=data.get('description')
    )
    
    if item.unit_price and item.quantity and not item.total_budget:
        item.total_budget = Decimal(item.unit_price) * Decimal(item.quantity)
    
    db.session.add(item)
    db.session.commit()
    
    return jsonify({
        'message': '预算项目创建成功',
        'item': {
            'id': item.id,
            'item_code': item.item_code,
            'item_name': item.item_name,
            'total_budget': float(item.total_budget)
        }
    }), 201


@budget_bp.route('/items/<int:item_id>', methods=['PUT'])
@jwt_required()
def update_budget_item(item_id):
    item = BudgetItem.query.get(item_id)
    
    if not item:
        return jsonify({'message': '预算项目不存在'}), 404
    
    data = request.get_json()
    
    if data.get('item_name'):
        item.item_name = data['item_name']
    if data.get('unit'):
        item.unit = data['unit']
    if data.get('quantity') is not None:
        item.quantity = data['quantity']
    if data.get('unit_price') is not None:
        item.unit_price = data['unit_price']
    if data.get('total_budget') is not None:
        item.total_budget = data['total_budget']
    if data.get('description'):
        item.description = data['description']
    
    db.session.commit()
    
    return jsonify({'message': '预算项目更新成功'}), 200


@budget_bp.route('/monthly-frozen', methods=['GET'])
@jwt_required()
def get_monthly_frozen():
    budget_item_id = request.args.get('budget_item_id', type=int)
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    
    query = MonthlyFrozenBudget.query
    
    if budget_item_id:
        query = query.filter_by(budget_item_id=budget_item_id)
    if year:
        query = query.filter_by(year=year)
    if month:
        query = query.filter_by(month=month)
    
    records = query.order_by(MonthlyFrozenBudget.year.desc(), MonthlyFrozenBudget.month.desc()).all()
    
    return jsonify([{
        'id': r.id,
        'budget_item_id': r.budget_item_id,
        'year': r.year,
        'month': r.month,
        'monthly_budget': float(r.monthly_budget) if r.monthly_budget else 0,
        'frozen_amount': float(r.frozen_amount) if r.frozen_amount else 0,
        'remaining_frozen': float(r.get_remaining_frozen())
    } for r in records]), 200


@budget_bp.route('/monthly-frozen', methods=['POST'])
@jwt_required()
def set_monthly_budget():
    data = request.get_json()
    
    if not data or not data.get('budget_item_id') or not data.get('year') or not data.get('month'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    budget_item = BudgetItem.query.get(data['budget_item_id'])
    if not budget_item:
        return jsonify({'message': '预算项目不存在'}), 404
    
    monthly = MonthlyFrozenBudget.query.filter_by(
        budget_item_id=data['budget_item_id'],
        year=data['year'],
        month=data['month']
    ).first()
    
    if monthly:
        if data.get('monthly_budget') is not None:
            monthly.monthly_budget = data['monthly_budget']
    else:
        monthly = MonthlyFrozenBudget(
            budget_item_id=data['budget_item_id'],
            year=data['year'],
            month=data['month'],
            monthly_budget=data.get('monthly_budget', 0)
        )
        db.session.add(monthly)
    
    db.session.commit()
    
    return jsonify({
        'message': '月度预算设置成功',
        'record': {
            'id': monthly.id,
            'year': monthly.year,
            'month': monthly.month,
            'monthly_budget': float(monthly.monthly_budget)
        }
    }), 200


@budget_bp.route('/payments', methods=['GET'])
@jwt_required()
def get_payments():
    project_id = request.args.get('project_id', type=int)
    budget_item_id = request.args.get('budget_item_id', type=int)
    status = request.args.get('status')
    
    query = PaymentApplication.query
    
    if project_id:
        query = query.filter_by(project_id=project_id)
    if budget_item_id:
        query = query.filter_by(budget_item_id=budget_item_id)
    if status:
        query = query.filter_by(status=status)
    
    payments = query.order_by(PaymentApplication.created_at.desc()).all()
    
    return jsonify([{
        'id': p.id,
        'project_id': p.project_id,
        'budget_item_id': p.budget_item_id,
        'application_code': p.application_code,
        'application_date': str(p.application_date) if p.application_date else None,
        'applicant_id': p.applicant_id,
        'approver_id': p.approver_id,
        'requested_amount': float(p.requested_amount) if p.requested_amount else 0,
        'payment_amount': float(p.payment_amount) if p.payment_amount else 0,
        'payment_month': str(p.payment_month) if p.payment_month else None,
        'reason': p.reason,
        'work_description': p.work_description,
        'status': p.status,
        'rejection_reason': p.rejection_reason,
        'created_at': str(p.created_at),
        'approved_at': str(p.approved_at) if p.approved_at else None,
        'paid_at': str(p.paid_at) if p.paid_at else None
    } for p in payments]), 200


@budget_bp.route('/payments/<int:payment_id>', methods=['GET'])
@jwt_required()
def get_payment(payment_id):
    payment = PaymentApplication.query.get(payment_id)
    
    if not payment:
        return jsonify({'message': '付款申请不存在'}), 404
    
    return jsonify({
        'id': payment.id,
        'project_id': payment.project_id,
        'budget_item_id': payment.budget_item_id,
        'application_code': payment.application_code,
        'application_date': str(payment.application_date) if payment.application_date else None,
        'applicant_id': payment.applicant_id,
        'approver_id': payment.approver_id,
        'requested_amount': float(payment.requested_amount) if payment.requested_amount else 0,
        'payment_amount': float(payment.payment_amount) if payment.payment_amount else 0,
        'payment_month': str(payment.payment_month) if payment.payment_month else None,
        'reason': payment.reason,
        'work_description': payment.work_description,
        'status': payment.status,
        'rejection_reason': payment.rejection_reason,
        'created_at': str(payment.created_at),
        'approved_at': str(payment.approved_at) if payment.approved_at else None,
        'paid_at': str(payment.paid_at) if payment.paid_at else None
    }), 200


@budget_bp.route('/payments', methods=['POST'])
@jwt_required()
def create_payment():
    data = request.get_json()
    user_id = get_jwt_identity()
    
    if not data or not data.get('project_id') or not data.get('budget_item_id') or not data.get('requested_amount'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    budget_item = BudgetItem.query.get(data['budget_item_id'])
    if not budget_item:
        return jsonify({'message': '预算项目不存在'}), 404
    
    requested_amount = Decimal(str(data['requested_amount']))
    
    if requested_amount <= 0:
        return jsonify({'message': '申请金额必须大于0'}), 400
    
    available = budget_item.get_available_amount()
    if requested_amount > available:
        return jsonify({
            'message': f'可用余额不足，剩余可用: {float(available)}元',
            'available_amount': float(available),
            'requested_amount': float(requested_amount)
        }), 400
    
    payment_code = f'PAY-{datetime.now().strftime("%Y%m%d%H%M%S")}'
    
    payment = PaymentApplication(
        project_id=data['project_id'],
        budget_item_id=data['budget_item_id'],
        application_code=payment_code,
        applicant_id=user_id,
        requested_amount=requested_amount,
        reason=data.get('reason'),
        work_description=data.get('work_description')
    )
    
    if data.get('payment_month'):
        try:
            payment.payment_month = datetime.strptime(data['payment_month'], '%Y-%m').date()
        except ValueError:
            pass
    
    db.session.add(payment)
    db.session.commit()
    
    return jsonify({
        'message': '付款申请创建成功',
        'payment': {
            'id': payment.id,
            'application_code': payment.application_code,
            'status': payment.status
        }
    }), 201


@budget_bp.route('/payments/<int:payment_id>/submit', methods=['POST'])
@jwt_required()
def submit_payment(payment_id):
    payment = PaymentApplication.query.get(payment_id)
    
    if not payment:
        return jsonify({'message': '付款申请不存在'}), 404
    
    success, message = payment.submit()
    
    if success:
        db.session.commit()
        return jsonify({
            'message': message,
            'status': payment.status
        }), 200
    
    return jsonify({'message': message}), 400


@budget_bp.route('/payments/<int:payment_id>/approve', methods=['POST'])
@jwt_required()
def approve_payment(payment_id):
    payment = PaymentApplication.query.get(payment_id)
    user_id = get_jwt_identity()
    
    if not payment:
        return jsonify({'message': '付款申请不存在'}), 404
    
    data = request.get_json() or {}
    approved_amount = data.get('approved_amount')
    
    if approved_amount is not None:
        approved_amount = Decimal(str(approved_amount))
    
    success, message = payment.approve(user_id, approved_amount)
    
    if success:
        db.session.commit()
        return jsonify({
            'message': message,
            'status': payment.status,
            'payment_amount': float(payment.payment_amount) if payment.payment_amount else None
        }), 200
    
    return jsonify({'message': message}), 400


@budget_bp.route('/payments/<int:payment_id>/reject', methods=['POST'])
@jwt_required()
def reject_payment(payment_id):
    payment = PaymentApplication.query.get(payment_id)
    user_id = get_jwt_identity()
    
    if not payment:
        return jsonify({'message': '付款申请不存在'}), 404
    
    data = request.get_json() or {}
    reason = data.get('reason')
    
    if not reason:
        return jsonify({'message': '请填写拒绝原因'}), 400
    
    success, message = payment.reject(user_id, reason)
    
    if success:
        db.session.commit()
        return jsonify({
            'message': message,
            'status': payment.status
        }), 200
    
    return jsonify({'message': message}), 400


@budget_bp.route('/payments/<int:payment_id>/confirm-paid', methods=['POST'])
@jwt_required()
def confirm_paid(payment_id):
    payment = PaymentApplication.query.get(payment_id)
    
    if not payment:
        return jsonify({'message': '付款申请不存在'}), 404
    
    success, message = payment.confirm_paid()
    
    if success:
        db.session.commit()
        return jsonify({
            'message': message,
            'status': payment.status
        }), 200
    
    return jsonify({'message': message}), 400


@budget_bp.route('/auto-allocate', methods=['POST'])
@jwt_required()
def auto_allocate_budget():
    data = request.get_json()
    
    if not data or not data.get('project_id'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    project_id = data.get('project_id')
    method = data.get('method', 'equal')
    
    from app.services.budget_service import BudgetService
    
    success, message = BudgetService.auto_allocate_project_budget(project_id, method)
    
    if success:
        return jsonify({
            'message': message,
            'allocation_method': method
        }), 200
    
    return jsonify({'message': message}), 400


@budget_bp.route('/<int:project_id>/budget-summary', methods=['GET'])
@jwt_required()
def get_budget_summary(project_id):
    from app.models.project import Project
    from app.services.budget_service import BudgetService
    
    project = Project.query.get(project_id)
    if not project:
        return jsonify({'message': '工程不存在'}), 404
    
    budget_items = BudgetItem.query.filter_by(project_id=project_id).all()
    
    total_budget = sum(item.total_budget for item in budget_items)
    total_frozen = sum(item.frozen_amount for item in budget_items)
    total_paid = sum(item.paid_amount for item in budget_items)
    total_pending = sum(item.pending_amount for item in budget_items)
    
    remaining = total_budget - total_paid
    available = total_budget - total_frozen - total_paid - total_pending
    
    budget_warnings = BudgetService.get_budget_warnings(project_id)
    
    monthly_allocations = []
    from collections import defaultdict
    monthly_dict = defaultdict(lambda: {'budget': 0, 'frozen': 0})
    
    monthly_records = MonthlyFrozenBudget.query.join(
        BudgetItem, MonthlyFrozenBudget.budget_item_id == BudgetItem.id
    ).filter(BudgetItem.project_id == project_id).all()
    
    for mr in monthly_records:
        key = (mr.year, mr.month)
        monthly_dict[key]['budget'] += float(mr.monthly_budget)
        monthly_dict[key]['frozen'] += float(mr.frozen_amount)
    
    for (year, month), values in monthly_dict.items():
        monthly_allocations.append({
            'year': year,
            'month': month,
            'monthly_budget': values['budget'],
            'frozen_amount': values['frozen'],
            'remaining': values['budget'] - values['frozen']
        })
    
    monthly_allocations.sort(key=lambda x: (x['year'], x['month']))
    
    return jsonify({
        'project_id': project_id,
        'project_name': project.project_name,
        'summary': {
            'total_budget': float(total_budget),
            'total_frozen': float(total_frozen),
            'total_paid': float(total_paid),
            'total_pending': float(total_pending),
            'remaining': float(remaining),
            'available': float(available),
            'paid_percentage': (float(total_paid) / float(total_budget) * 100) if total_budget > 0 else 0
        },
        'budget_warnings': budget_warnings,
        'monthly_allocations': monthly_allocations
    }), 200


@budget_bp.route('/<int:project_id>/allocation-status', methods=['GET'])
@jwt_required()
def get_allocation_status(project_id):
    from app.models.project import Project
    
    project = Project.query.get(project_id)
    if not project:
        return jsonify({'message': '工程不存在'}), 404
    
    if not project.planned_start_date or not project.planned_end_date:
        return jsonify({
            'project_id': project_id,
            'can_allocate': False,
            'reason': '工程未设置计划工期，无法自动分摊'
        }), 200
    
    start_date, end_date, total_months = None, None, 0
    try:
        from app.services.budget_service import BudgetService
        start_date, end_date, total_months = BudgetService.calculate_project_months(project)
    except Exception:
        pass
    
    budget_items = BudgetItem.query.filter_by(project_id=project_id).all()
    
    allocated_count = 0
    unallocated_count = 0
    
    for item in budget_items:
        monthly = MonthlyFrozenBudget.query.filter_by(budget_item_id=item.id).first()
        if monthly and monthly.monthly_budget > 0:
            allocated_count += 1
        else:
            unallocated_count += 1
    
    return jsonify({
        'project_id': project_id,
        'project_name': project.project_name,
        'can_allocate': True,
        'planned_start_date': str(project.planned_start_date) if project.planned_start_date else None,
        'planned_end_date': str(project.planned_end_date) if project.planned_end_date else None,
        'total_months': total_months,
        'budget_items': {
            'total': len(budget_items),
            'allocated': allocated_count,
            'unallocated': unallocated_count
        },
        'allocation_methods': [
            {'value': 'equal', 'name': '等额分摊'},
            {'value': 's_curve', 'name': 'S曲线分摊（前少后多）'}
        ]
    }), 200
