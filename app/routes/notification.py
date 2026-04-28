from datetime import datetime, date, timedelta
from flask import Blueprint, request, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required
from app import db
from app.models.notification import (
    Message, MessageType, NotificationType,
    ToDoItem, ToDoStatus, ToDoType,
    ConcreteCuringRecord, MaterialArrival, SafetyInspection
)

notification_bp = Blueprint('notification', __name__)


@notification_bp.route('/messages', methods=['GET'])
@jwt_required()
def get_messages():
    user_id = get_jwt_identity()
    is_read = request.args.get('is_read', type=bool)
    message_type = request.args.get('message_type')
    
    query = Message.query.filter_by(recipient_id=user_id)
    
    if is_read is not None:
        query = query.filter_by(is_read=is_read)
    if message_type:
        query = query.filter_by(message_type=message_type)
    
    messages = query.order_by(Message.created_at.desc()).all()
    
    return jsonify([{
        'id': m.id,
        'sender_id': m.sender_id,
        'recipient_id': m.recipient_id,
        'message_type': m.message_type,
        'notification_type': m.notification_type,
        'title': m.title,
        'content': m.content,
        'is_read': m.is_read,
        'read_at': str(m.read_at) if m.read_at else None,
        'is_important': m.is_important,
        'related_type': m.related_type,
        'related_id': m.related_id,
        'created_at': str(m.created_at)
    } for m in messages]), 200


@notification_bp.route('/messages/<int:message_id>', methods=['GET'])
@jwt_required()
def get_message(message_id):
    user_id = get_jwt_identity()
    message = Message.query.filter_by(id=message_id, recipient_id=user_id).first()
    
    if not message:
        return jsonify({'message': '消息不存在'}), 404
    
    if not message.is_read:
        message.is_read = True
        message.read_at = datetime.utcnow()
        db.session.commit()
    
    return jsonify({
        'id': message.id,
        'sender_id': message.sender_id,
        'recipient_id': message.recipient_id,
        'message_type': message.message_type,
        'notification_type': message.notification_type,
        'title': message.title,
        'content': message.content,
        'is_read': message.is_read,
        'read_at': str(message.read_at) if message.read_at else None,
        'is_important': message.is_important,
        'related_type': message.related_type,
        'related_id': message.related_id,
        'created_at': str(message.created_at)
    }), 200


@notification_bp.route('/messages/<int:message_id>/read', methods=['POST'])
@jwt_required()
def mark_message_read(message_id):
    user_id = get_jwt_identity()
    message = Message.query.filter_by(id=message_id, recipient_id=user_id).first()
    
    if not message:
        return jsonify({'message': '消息不存在'}), 404
    
    message.is_read = True
    message.read_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({'message': '已标记为已读'}), 200


@notification_bp.route('/messages/unread/count', methods=['GET'])
@jwt_required()
def get_unread_count():
    user_id = get_jwt_identity()
    count = Message.get_unread_count(user_id)
    
    return jsonify({'unread_count': count}), 200


@notification_bp.route('/todos', methods=['GET'])
@jwt_required()
def get_todos():
    user_id = get_jwt_identity()
    status = request.args.get('status')
    todo_type = request.args.get('todo_type')
    
    query = ToDoItem.query.filter_by(user_id=user_id)
    
    if status:
        query = query.filter_by(status=status)
    if todo_type:
        query = query.filter_by(todo_type=todo_type)
    
    todos = query.order_by(ToDoItem.due_time.asc().nulls_last(), ToDoItem.created_at.desc()).all()
    
    return jsonify([{
        'id': t.id,
        'user_id': t.user_id,
        'todo_type': t.todo_type,
        'title': t.title,
        'description': t.description,
        'status': t.status,
        'due_date': str(t.due_date) if t.due_date else None,
        'due_time': str(t.due_time) if t.due_time else None,
        'priority': t.priority,
        'related_type': t.related_type,
        'related_id': t.related_id,
        'completed_at': str(t.completed_at) if t.completed_at else None,
        'completion_note': t.completion_note,
        'created_at': str(t.created_at)
    } for t in todos]), 200


@notification_bp.route('/todos/<int:todo_id>', methods=['GET'])
@jwt_required()
def get_todo(todo_id):
    user_id = get_jwt_identity()
    todo = ToDoItem.query.filter_by(id=todo_id, user_id=user_id).first()
    
    if not todo:
        return jsonify({'message': '待办事项不存在'}), 404
    
    return jsonify({
        'id': todo.id,
        'user_id': todo.user_id,
        'todo_type': todo.todo_type,
        'title': todo.title,
        'description': todo.description,
        'status': todo.status,
        'due_date': str(todo.due_date) if todo.due_date else None,
        'due_time': str(todo.due_time) if todo.due_time else None,
        'priority': todo.priority,
        'related_type': todo.related_type,
        'related_id': todo.related_id,
        'completed_at': str(todo.completed_at) if todo.completed_at else None,
        'completion_note': todo.completion_note,
        'created_at': str(todo.created_at)
    }), 200


@notification_bp.route('/todos', methods=['POST'])
@jwt_required()
def create_todo():
    data = request.get_json()
    user_id = get_jwt_identity()
    
    if not data or not data.get('title'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    todo = ToDoItem(
        user_id=user_id,
        todo_type=data.get('todo_type', ToDoType.OTHER.value if hasattr(ToDoType, 'OTHER') else 'other'),
        title=data['title'],
        description=data.get('description'),
        priority=data.get('priority', 'medium'),
        related_type=data.get('related_type'),
        related_id=data.get('related_id')
    )
    
    if data.get('due_date'):
        try:
            todo.due_date = datetime.strptime(data['due_date'], '%Y-%m-%d').date()
        except ValueError:
            pass
    
    if data.get('due_time'):
        try:
            todo.due_time = datetime.strptime(data['due_time'], '%Y-%m-%d %H:%M:%S')
        except ValueError:
            pass
    
    db.session.add(todo)
    db.session.commit()
    
    return jsonify({
        'message': '待办事项创建成功',
        'todo': {
            'id': todo.id,
            'title': todo.title,
            'status': todo.status
        }
    }), 201


@notification_bp.route('/todos/<int:todo_id>/start', methods=['POST'])
@jwt_required()
def start_todo(todo_id):
    user_id = get_jwt_identity()
    todo = ToDoItem.query.filter_by(id=todo_id, user_id=user_id).first()
    
    if not todo:
        return jsonify({'message': '待办事项不存在'}), 404
    
    if todo.start():
        db.session.commit()
        return jsonify({
            'message': '已开始',
            'status': todo.status
        }), 200
    
    return jsonify({'message': '无法开始'}), 400


@notification_bp.route('/todos/<int:todo_id>/complete', methods=['POST'])
@jwt_required()
def complete_todo(todo_id):
    user_id = get_jwt_identity()
    todo = ToDoItem.query.filter_by(id=todo_id, user_id=user_id).first()
    
    if not todo:
        return jsonify({'message': '待办事项不存在'}), 404
    
    data = request.get_json() or {}
    note = data.get('note')
    
    if todo.complete(note):
        db.session.commit()
        return jsonify({
            'message': '已完成',
            'status': todo.status
        }), 200
    
    return jsonify({'message': '无法完成'}), 400


@notification_bp.route('/todos/stats', methods=['GET'])
@jwt_required()
def get_todo_stats():
    user_id = get_jwt_identity()
    
    pending_count = ToDoItem.get_pending_count(user_id)
    overdue_count = ToDoItem.get_overdue_count(user_id)
    
    in_progress_count = ToDoItem.query.filter_by(
        user_id=user_id,
        status=ToDoStatus.IN_PROGRESS.value
    ).count()
    
    completed_count = ToDoItem.query.filter_by(
        user_id=user_id,
        status=ToDoStatus.COMPLETED.value
    ).count()
    
    return jsonify({
        'pending_count': pending_count,
        'in_progress_count': in_progress_count,
        'completed_count': completed_count,
        'overdue_count': overdue_count
    }), 200


@notification_bp.route('/concrete-curing', methods=['GET'])
@jwt_required()
def get_concrete_curing():
    project_id = request.args.get('project_id', type=int)
    status = request.args.get('status')
    
    query = ConcreteCuringRecord.query
    
    if project_id:
        query = query.filter_by(project_id=project_id)
    if status:
        query = query.filter_by(status=status)
    
    records = query.order_by(ConcreteCuringRecord.curing_start_date.desc()).all()
    
    result = []
    for r in records:
        milestone = r.check_curing_progress()
        result.append({
            'id': r.id,
            'project_id': r.project_id,
            'location': r.location,
            'concrete_grade': r.concrete_grade,
            'pouring_volume': float(r.pouring_volume) if r.pouring_volume else 0,
            'pouring_date': str(r.pouring_date) if r.pouring_date else None,
            'curing_start_date': str(r.curing_start_date) if r.curing_start_date else None,
            'curing_end_date': str(r.curing_end_date) if r.curing_end_date else None,
            'curing_duration_days': r.curing_duration_days,
            'status': r.status,
            'current_milestone': milestone
        })
    
    return jsonify(result), 200


@notification_bp.route('/concrete-curing', methods=['POST'])
@jwt_required()
def create_concrete_curing():
    data = request.get_json()
    
    if not data or not data.get('project_id') or not data.get('location'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    record = ConcreteCuringRecord(
        project_id=data['project_id'],
        location=data['location'],
        concrete_grade=data.get('concrete_grade'),
        pouring_volume=data.get('pouring_volume'),
        curing_duration_days=data.get('curing_duration_days', 7),
        inspection_schedule=data.get('inspection_schedule')
    )
    
    if data.get('pouring_date'):
        try:
            record.pouring_date = datetime.strptime(data['pouring_date'], '%Y-%m-%d %H:%M:%S')
        except ValueError:
            try:
                record.pouring_date = datetime.strptime(data['pouring_date'], '%Y-%m-%d')
            except ValueError:
                pass
    
    if data.get('curing_start_date'):
        try:
            record.curing_start_date = datetime.strptime(data['curing_start_date'], '%Y-%m-%d %H:%M:%S')
        except ValueError:
            try:
                record.curing_start_date = datetime.strptime(data['curing_start_date'], '%Y-%m-%d')
            except ValueError:
                pass
    
    db.session.add(record)
    db.session.commit()
    
    return jsonify({
        'message': '混凝土养护记录创建成功',
        'record': {
            'id': record.id,
            'location': record.location,
            'status': record.status
        }
    }), 201


@notification_bp.route('/material-arrivals', methods=['GET'])
@jwt_required()
def get_material_arrivals():
    project_id = request.args.get('project_id', type=int)
    inspection_status = request.args.get('inspection_status')
    
    query = MaterialArrival.query
    
    if project_id:
        query = query.filter_by(project_id=project_id)
    if inspection_status:
        query = query.filter_by(inspection_status=inspection_status)
    
    arrivals = query.order_by(MaterialArrival.arrival_date.desc()).all()
    
    return jsonify([{
        'id': a.id,
        'project_id': a.project_id,
        'material_name': a.material_name,
        'material_type': a.material_type,
        'specification': a.specification,
        'quantity': float(a.quantity) if a.quantity else 0,
        'unit': a.unit,
        'supplier': a.supplier,
        'batch_no': a.batch_no,
        'arrival_date': str(a.arrival_date) if a.arrival_date else None,
        'inspection_required': a.inspection_required,
        'inspection_status': a.inspection_status,
        'warehouse_location': a.warehouse_location,
        'notification_sent': a.notification_sent,
        'created_at': str(a.created_at)
    } for a in arrivals]), 200


@notification_bp.route('/material-arrivals', methods=['POST'])
@jwt_required()
def create_material_arrival():
    data = request.get_json()
    
    if not data or not data.get('project_id') or not data.get('material_name'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    arrival = MaterialArrival(
        project_id=data['project_id'],
        material_name=data['material_name'],
        material_type=data.get('material_type'),
        specification=data.get('specification'),
        quantity=data.get('quantity'),
        unit=data.get('unit'),
        supplier=data.get('supplier'),
        batch_no=data.get('batch_no'),
        inspection_required=data.get('inspection_required', True),
        inspection_status=data.get('inspection_status', 'pending'),
        warehouse_location=data.get('warehouse_location')
    )
    
    if data.get('arrival_date'):
        try:
            arrival.arrival_date = datetime.strptime(data['arrival_date'], '%Y-%m-%d %H:%M:%S')
        except ValueError:
            try:
                arrival.arrival_date = datetime.strptime(data['arrival_date'], '%Y-%m-%d')
            except ValueError:
                pass
    
    db.session.add(arrival)
    db.session.commit()
    
    return jsonify({
        'message': '材料进场记录创建成功',
        'arrival': {
            'id': arrival.id,
            'material_name': arrival.material_name,
            'inspection_status': arrival.inspection_status
        }
    }), 201


@notification_bp.route('/safety-inspections', methods=['GET'])
@jwt_required()
def get_safety_inspections():
    project_id = request.args.get('project_id', type=int)
    status = request.args.get('status')
    rectification_status = request.args.get('rectification_status')
    
    query = SafetyInspection.query
    
    if project_id:
        query = query.filter_by(project_id=project_id)
    if status:
        query = query.filter_by(status=status)
    if rectification_status:
        query = query.filter_by(rectification_status=rectification_status)
    
    inspections = query.order_by(SafetyInspection.inspection_date.desc()).all()
    
    return jsonify([{
        'id': i.id,
        'project_id': i.project_id,
        'inspection_type': i.inspection_type,
        'inspection_date': str(i.inspection_date) if i.inspection_date else None,
        'inspector_id': i.inspector_id,
        'inspector_name': i.inspector_name,
        'location': i.location,
        'findings': i.findings,
        'hazards': i.hazards,
        'rectification_required': i.rectification_required,
        'rectification_deadline': str(i.rectification_deadline) if i.rectification_deadline else None,
        'rectification_status': i.rectification_status,
        'status': i.status,
        'notification_sent': i.notification_sent,
        'created_at': str(i.created_at)
    } for i in inspections]), 200


@notification_bp.route('/safety-inspections', methods=['POST'])
@jwt_required()
def create_safety_inspection():
    data = request.get_json()
    user_id = get_jwt_identity()
    
    if not data or not data.get('project_id'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    from app.models.user import User
    user = User.query.get(user_id)
    
    inspection = SafetyInspection(
        project_id=data['project_id'],
        inspection_type=data.get('inspection_type'),
        inspector_id=user_id,
        inspector_name=user.real_name if user else None,
        location=data.get('location'),
        findings=data.get('findings'),
        hazards=data.get('hazards'),
        rectification_required=data.get('rectification_required', False),
        rectification_status=data.get('rectification_status', 'pending'),
        status=data.get('status', 'draft')
    )
    
    if data.get('inspection_date'):
        try:
            inspection.inspection_date = datetime.strptime(data['inspection_date'], '%Y-%m-%d %H:%M:%S')
        except ValueError:
            try:
                inspection.inspection_date = datetime.strptime(data['inspection_date'], '%Y-%m-%d')
            except ValueError:
                pass
    
    if data.get('rectification_deadline'):
        try:
            inspection.rectification_deadline = datetime.strptime(data['rectification_deadline'], '%Y-%m-%d').date()
        except ValueError:
            pass
    
    db.session.add(inspection)
    db.session.commit()
    
    return jsonify({
        'message': '安全检查记录创建成功',
        'inspection': {
            'id': inspection.id,
            'inspection_type': inspection.inspection_type,
            'status': inspection.status
        }
    }), 201


@notification_bp.route('/overview', methods=['GET'])
@jwt_required()
def get_overview():
    user_id = get_jwt_identity()
    
    unread_count = Message.get_unread_count(user_id)
    
    pending_todos = ToDoItem.get_pending_count(user_id)
    overdue_todos = ToDoItem.get_overdue_count(user_id)
    
    pending_inspections = SafetyInspection.query.filter_by(
        rectification_status='pending',
        rectification_required=True
    ).count()
    
    pending_material_inspections = MaterialArrival.query.filter_by(
        inspection_required=True,
        inspection_status='pending'
    ).count()
    
    from app.models.machinery import Machinery, MachineryStatus
    maintenance_alerts = Machinery.query.filter(
        Machinery.status != MachineryStatus.OUT_OF_SERVICE.value
    ).all()
    maintenance_alert_count = sum(1 for m in maintenance_alerts if m.get_remaining_maintenance_hours() < 20)
    
    active_curing = ConcreteCuringRecord.query.filter_by(status='active').count()
    
    return jsonify({
        'messages': {
            'unread_count': unread_count
        },
        'todos': {
            'pending_count': pending_todos,
            'overdue_count': overdue_todos
        },
        'safety': {
            'pending_inspections': pending_inspections
        },
        'materials': {
            'pending_inspections': pending_material_inspections
        },
        'machinery': {
            'maintenance_alert_count': maintenance_alert_count
        },
        'curing': {
            'active_count': active_curing
        }
    }), 200
