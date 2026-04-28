from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required
from app import db
from app.models.machinery import (
    Machinery, MachineryStatus, MachineryReservation, ReservationStatus,
    MachineryOperationRecord, MaintenanceRecord
)
from app.models.user import User

machinery_bp = Blueprint('machinery', __name__)


@machinery_bp.route('', methods=['GET'])
@jwt_required()
def get_machinery():
    status = request.args.get('status')
    machinery_type = request.args.get('machinery_type')
    project_id = request.args.get('project_id', type=int)
    
    query = Machinery.query
    
    if status:
        query = query.filter_by(status=status)
    if machinery_type:
        query = query.filter_by(machinery_type=machinery_type)
    if project_id:
        query = query.filter_by(project_id=project_id)
    
    machines = query.order_by(Machinery.machinery_code).all()
    
    return jsonify([{
        'id': m.id,
        'machinery_code': m.machinery_code,
        'machinery_name': m.machinery_name,
        'machinery_type': m.machinery_type,
        'required_operation_level': m.required_operation_level,
        'manufacturer': m.manufacturer,
        'model': m.model,
        'serial_number': m.serial_number,
        'status': m.status,
        'total_operation_hours': float(m.total_operation_hours) if m.total_operation_hours else 0,
        'last_maintenance_hours': float(m.last_maintenance_hours) if m.last_maintenance_hours else 0,
        'remaining_maintenance_hours': float(m.get_remaining_maintenance_hours()),
        'needs_maintenance': m.needs_maintenance(),
        'project_id': m.project_id,
        'location': m.location,
        'created_at': str(m.created_at)
    } for m in machines]), 200


@machinery_bp.route('/<int:machinery_id>', methods=['GET'])
@jwt_required()
def get_machinery_detail(machinery_id):
    machine = Machinery.query.get(machinery_id)
    
    if not machine:
        return jsonify({'message': '机械不存在'}), 404
    
    return jsonify({
        'id': machine.id,
        'machinery_code': machine.machinery_code,
        'machinery_name': machine.machinery_name,
        'machinery_type': machine.machinery_type,
        'required_operation_level': machine.required_operation_level,
        'manufacturer': machine.manufacturer,
        'model': machine.model,
        'serial_number': machine.serial_number,
        'purchase_date': str(machine.purchase_date) if machine.purchase_date else None,
        'status': machine.status,
        'total_operation_hours': float(machine.total_operation_hours) if machine.total_operation_hours else 0,
        'last_maintenance_hours': float(machine.last_maintenance_hours) if machine.last_maintenance_hours else 0,
        'last_maintenance_date': str(machine.last_maintenance_date) if machine.last_maintenance_date else None,
        'next_maintenance_hours': float(machine.next_maintenance_hours) if machine.next_maintenance_hours else 0,
        'remaining_maintenance_hours': float(machine.get_remaining_maintenance_hours()),
        'needs_maintenance': machine.needs_maintenance(),
        'qr_code_path': machine.qr_code_path,
        'project_id': machine.project_id,
        'location': machine.location,
        'created_at': str(machine.created_at),
        'updated_at': str(machine.updated_at)
    }), 200


@machinery_bp.route('', methods=['POST'])
@jwt_required()
def create_machinery():
    data = request.get_json()
    
    if not data or not data.get('machinery_code') or not data.get('machinery_name') or not data.get('machinery_type'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    if Machinery.query.filter_by(machinery_code=data['machinery_code']).first():
        return jsonify({'message': '机械编号已存在'}), 400
    
    machine = Machinery(
        machinery_code=data['machinery_code'],
        machinery_name=data['machinery_name'],
        machinery_type=data['machinery_type'],
        required_operation_level=data.get('required_operation_level', 'level_3'),
        manufacturer=data.get('manufacturer'),
        model=data.get('model'),
        serial_number=data.get('serial_number'),
        project_id=data.get('project_id'),
        location=data.get('location')
    )
    
    if data.get('purchase_date'):
        try:
            machine.purchase_date = datetime.strptime(data['purchase_date'], '%Y-%m-%d').date()
        except ValueError:
            pass
    
    db.session.add(machine)
    db.session.commit()
    
    try:
        machine.generate_qr_code()
        db.session.commit()
    except Exception:
        pass
    
    return jsonify({
        'message': '机械创建成功',
        'machinery': {
            'id': machine.id,
            'machinery_code': machine.machinery_code,
            'machinery_name': machine.machinery_name
        }
    }), 201


@machinery_bp.route('/<int:machinery_id>', methods=['PUT'])
@jwt_required()
def update_machinery(machinery_id):
    machine = Machinery.query.get(machinery_id)
    
    if not machine:
        return jsonify({'message': '机械不存在'}), 404
    
    data = request.get_json()
    
    if data.get('machinery_name'):
        machine.machinery_name = data['machinery_name']
    if data.get('machinery_type'):
        machine.machinery_type = data['machinery_type']
    if data.get('required_operation_level'):
        machine.required_operation_level = data['required_operation_level']
    if data.get('manufacturer'):
        machine.manufacturer = data['manufacturer']
    if data.get('model'):
        machine.model = data['model']
    if data.get('project_id'):
        machine.project_id = data['project_id']
    if data.get('location'):
        machine.location = data['location']
    
    if data.get('status'):
        machine.status = data['status']
    
    db.session.commit()
    
    return jsonify({'message': '机械信息更新成功'}), 200


@machinery_bp.route('/reservations', methods=['GET'])
@jwt_required()
def get_reservations():
    machinery_id = request.args.get('machinery_id', type=int)
    operator_id = request.args.get('operator_id', type=int)
    status = request.args.get('status')
    
    query = MachineryReservation.query
    
    if machinery_id:
        query = query.filter_by(machinery_id=machinery_id)
    if operator_id:
        query = query.filter_by(operator_id=operator_id)
    if status:
        query = query.filter_by(status=status)
    
    reservations = query.order_by(MachineryReservation.start_time.desc()).all()
    
    return jsonify([{
        'id': r.id,
        'machinery_id': r.machinery_id,
        'project_id': r.project_id,
        'operator_id': r.operator_id,
        'reservation_code': r.reservation_code,
        'start_time': str(r.start_time) if r.start_time else None,
        'end_time': str(r.end_time) if r.end_time else None,
        'purpose': r.purpose,
        'status': r.status,
        'created_at': str(r.created_at)
    } for r in reservations]), 200


@machinery_bp.route('/reservations', methods=['POST'])
@jwt_required()
def create_reservation():
    data = request.get_json()
    user_id = get_jwt_identity()
    
    if not data or not data.get('machinery_id') or not data.get('start_time') or not data.get('end_time'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    machine = Machinery.query.get(data['machinery_id'])
    if not machine:
        return jsonify({'message': '机械不存在'}), 404
    
    user = User.query.get(user_id)
    if not user:
        return jsonify({'message': '用户不存在'}), 404
    
    can_operate, message = machine.can_be_operated_by(user)
    if not can_operate:
        return jsonify({'message': message}), 403
    
    try:
        start_time = datetime.strptime(data['start_time'], '%Y-%m-%d %H:%M:%S')
        end_time = datetime.strptime(data['end_time'], '%Y-%m-%d %H:%M:%S')
    except ValueError:
        return jsonify({'message': '时间格式错误，应为YYYY-MM-DD HH:MM:SS'}), 400
    
    if start_time >= end_time:
        return jsonify({'message': '结束时间必须晚于开始时间'}), 400
    
    if not machine.is_available(start_time, end_time):
        return jsonify({'message': '该时段机械已被预约'}), 400
    
    reservation_code = f'RES-{datetime.now().strftime("%Y%m%d%H%M%S")}'
    
    reservation = MachineryReservation(
        machinery_id=data['machinery_id'],
        project_id=data.get('project_id'),
        operator_id=user_id,
        reservation_code=reservation_code,
        start_time=start_time,
        end_time=end_time,
        purpose=data.get('purpose')
    )
    
    db.session.add(reservation)
    db.session.commit()
    
    return jsonify({
        'message': '预约创建成功',
        'reservation': {
            'id': reservation.id,
            'reservation_code': reservation.reservation_code,
            'status': reservation.status
        }
    }), 201


@machinery_bp.route('/reservations/<int:reservation_id>/confirm', methods=['POST'])
@jwt_required()
def confirm_reservation(reservation_id):
    reservation = MachineryReservation.query.get(reservation_id)
    
    if not reservation:
        return jsonify({'message': '预约不存在'}), 404
    
    success, message = reservation.confirm()
    
    if success:
        db.session.commit()
        return jsonify({
            'message': message,
            'status': reservation.status
        }), 200
    
    return jsonify({'message': message}), 400


@machinery_bp.route('/reservations/<int:reservation_id>/cancel', methods=['POST'])
@jwt_required()
def cancel_reservation(reservation_id):
    reservation = MachineryReservation.query.get(reservation_id)
    
    if not reservation:
        return jsonify({'message': '预约不存在'}), 404
    
    success, message = reservation.cancel()
    
    if success:
        db.session.commit()
        return jsonify({
            'message': message,
            'status': reservation.status
        }), 200
    
    return jsonify({'message': message}), 400


@machinery_bp.route('/<int:machinery_id>/start', methods=['POST'])
@jwt_required()
def start_machinery(machinery_id):
    machine = Machinery.query.get(machinery_id)
    user_id = get_jwt_identity()
    
    if not machine:
        return jsonify({'message': '机械不存在'}), 404
    
    user = User.query.get(user_id)
    if not user:
        return jsonify({'message': '用户不存在'}), 404
    
    can_operate, message = machine.can_be_operated_by(user)
    if not can_operate:
        return jsonify({'message': message}), 403
    
    data = request.get_json() or {}
    reservation_id = data.get('reservation_id')
    
    if reservation_id:
        reservation = MachineryReservation.query.get(reservation_id)
        if reservation:
            if reservation.machinery_id != machinery_id:
                return jsonify({'message': '预约与机械不匹配'}), 400
            if reservation.status not in [ReservationStatus.CONFIRMED.value, ReservationStatus.IN_USE.value]:
                return jsonify({'message': '预约状态无效'}), 400
            
            reservation.start_use()
    
    success, message = machine.start_operation(user_id, reservation_id)
    
    if success:
        db.session.commit()
        return jsonify({
            'message': message,
            'status': machine.status
        }), 200
    
    return jsonify({'message': message}), 400


@machinery_bp.route('/<int:machinery_id>/stop', methods=['POST'])
@jwt_required()
def stop_machinery(machinery_id):
    machine = Machinery.query.get(machinery_id)
    
    if not machine:
        return jsonify({'message': '机械不存在'}), 404
    
    operation_record = MachineryOperationRecord.query.filter_by(
        machinery_id=machinery_id,
        end_time=None
    ).first()
    
    if operation_record and operation_record.reservation_id:
        reservation = MachineryReservation.query.get(operation_record.reservation_id)
        if reservation:
            reservation.complete()
    
    success, message = machine.end_operation()
    
    if success:
        db.session.commit()
        return jsonify({
            'message': message,
            'status': machine.status
        }), 200
    
    return jsonify({'message': message}), 400


@machinery_bp.route('/<int:machinery_id>/operation-records', methods=['GET'])
@jwt_required()
def get_operation_records(machinery_id):
    machine = Machinery.query.get(machinery_id)
    
    if not machine:
        return jsonify({'message': '机械不存在'}), 404
    
    records = MachineryOperationRecord.query.filter_by(
        machinery_id=machinery_id
    ).order_by(MachineryOperationRecord.start_time.desc()).all()
    
    return jsonify([{
        'id': r.id,
        'machinery_id': r.machinery_id,
        'operator_id': r.operator_id,
        'reservation_id': r.reservation_id,
        'start_time': str(r.start_time) if r.start_time else None,
        'end_time': str(r.end_time) if r.end_time else None,
        'duration_hours': float(r.duration_hours) if r.duration_hours else None,
        'work_content': r.work_content,
        'created_at': str(r.created_at)
    } for r in records]), 200


@machinery_bp.route('/<int:machinery_id>/maintenance-records', methods=['GET'])
@jwt_required()
def get_maintenance_records(machinery_id):
    machine = Machinery.query.get(machinery_id)
    
    if not machine:
        return jsonify({'message': '机械不存在'}), 404
    
    records = MaintenanceRecord.query.filter_by(
        machinery_id=machinery_id
    ).order_by(MaintenanceRecord.maintenance_date.desc()).all()
    
    return jsonify([{
        'id': r.id,
        'machinery_id': r.machinery_id,
        'maintenance_date': str(r.maintenance_date) if r.maintenance_date else None,
        'maintenance_type': r.maintenance_type,
        'operation_hours_at_maintenance': float(r.operation_hours_at_maintenance) if r.operation_hours_at_maintenance else None,
        'maintenance_content': r.maintenance_content,
        'maintenance_result': r.maintenance_result,
        'operator_name': r.operator_name,
        'next_maintenance_date': str(r.next_maintenance_date) if r.next_maintenance_date else None,
        'next_maintenance_hours': float(r.next_maintenance_hours) if r.next_maintenance_hours else None,
        'created_at': str(r.created_at)
    } for r in records]), 200


@machinery_bp.route('/<int:machinery_id>/maintenance', methods=['POST'])
@jwt_required()
def record_maintenance(machinery_id):
    machine = Machinery.query.get(machinery_id)
    user_id = get_jwt_identity()
    
    if not machine:
        return jsonify({'message': '机械不存在'}), 404
    
    data = request.get_json()
    
    if not data or not data.get('maintenance_type'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    user = User.query.get(user_id)
    
    record = MaintenanceRecord(
        machinery_id=machinery_id,
        maintenance_type=data['maintenance_type'],
        operation_hours_at_maintenance=machine.total_operation_hours,
        maintenance_content=data.get('maintenance_content'),
        maintenance_result=data.get('maintenance_result'),
        operator_name=user.real_name if user else None,
        operator_id=user_id
    )
    
    if data.get('next_maintenance_hours'):
        record.next_maintenance_hours = data['next_maintenance_hours']
    
    machine.last_maintenance_date = datetime.utcnow()
    machine.last_maintenance_hours = machine.total_operation_hours
    
    db.session.add(record)
    db.session.commit()
    
    return jsonify({
        'message': '保养记录已保存',
        'record_id': record.id
    }), 200


@machinery_bp.route('/maintenance-alerts', methods=['GET'])
@jwt_required()
def get_maintenance_alerts():
    machines = Machinery.query.filter(
        Machinery.status != MachineryStatus.OUT_OF_SERVICE.value
    ).all()
    
    alerts = []
    for machine in machines:
        remaining = machine.get_remaining_maintenance_hours()
        if remaining < 20:
            alerts.append({
                'machinery_id': machine.id,
                'machinery_code': machine.machinery_code,
                'machinery_name': machine.machinery_name,
                'total_operation_hours': float(machine.total_operation_hours),
                'last_maintenance_hours': float(machine.last_maintenance_hours),
                'remaining_maintenance_hours': float(remaining),
                'needs_maintenance': machine.needs_maintenance(),
                'alert_level': 'critical' if remaining <= 0 else 'warning'
            })
    
    return jsonify(alerts), 200


@machinery_bp.route('/<int:machinery_id>/generate-qr-token', methods=['POST'])
@jwt_required()
def generate_qr_token(machinery_id):
    machine = Machinery.query.get(machinery_id)
    user_id = get_jwt_identity()
    
    if not machine:
        return jsonify({'message': '机械不存在'}), 404
    
    data = request.get_json() or {}
    bind_operator = data.get('bind_operator', False)
    
    operator_id = user_id if bind_operator else None
    
    if operator_id:
        user = User.query.get(operator_id)
        if not user:
            return jsonify({'message': '用户不存在'}), 404
        
        strict_check = current_app.config.get('MACHINERY_OPERATION_CERT_STRICT_CHECK', True)
        if strict_check:
            can_operate, message = machine.can_be_operated_by(user)
            if not can_operate:
                return jsonify({
                    'message': f'操作证校验失败：{message}',
                    'can_operate': False,
                    'reason': message
                }), 403
    
    token_info = machine.generate_dynamic_qr_token(operator_id)
    
    return jsonify({
        'message': 'QR码令牌生成成功',
        'session_id': token_info['session_id'],
        'qr_content': token_info['qr_content'],
        'machinery_id': token_info['machinery_id'],
        'machinery_code': token_info['machinery_code'],
        'expire_at': token_info['expire_at'],
        'operator_bound': operator_id is not None
    }), 200


@machinery_bp.route('/scan-qr-start', methods=['POST'])
@jwt_required()
def scan_qr_start():
    user_id = get_jwt_identity()
    data = request.get_json()
    
    if not data or not data.get('session_id') or not data.get('signature'):
        return jsonify({'message': '缺少必要参数'}), 400
    
    session_id = data.get('session_id')
    signature = data.get('signature')
    
    from app.models.machinery import QRCodeSession
    session = QRCodeSession.query.get(session_id)
    
    if not session:
        return jsonify({'message': 'QR码会话不存在'}), 404
    
    machine = Machinery.query.get(session.machinery_id)
    if not machine:
        return jsonify({'message': '机械不存在'}), 404
    
    success, result = machine.verify_and_start(session_id, signature, user_id)
    
    if success:
        db.session.commit()
        return jsonify({
            'message': result,
            'status': machine.status,
            'machinery_id': machine.id,
            'machinery_code': machine.machinery_code,
            'machinery_name': machine.machinery_name
        }), 200
    
    from app.models.machinery import OperationCertVerifyLog
    user = User.query.get(user_id)
    verify_log = OperationCertVerifyLog(
        user_id=user_id,
        machinery_id=machine.id,
        operation_level=machine.required_operation_level,
        user_operation_level=user.operation_level if user else None,
        cert_valid=user.is_operation_cert_valid() if user else False,
        cert_expiry_date=user.operation_cert_validity if user else None,
        verify_result=False,
        verify_time=datetime.utcnow(),
        failure_reason=result
    )
    db.session.add(verify_log)
    db.session.commit()
    
    return jsonify({
        'message': f'启动失败：{result}',
        'can_start': False,
        'reason': result
    }), 400


@machinery_bp.route('/<int:machinery_id>/verify-operator', methods=['POST'])
@jwt_required()
def verify_operator(machinery_id):
    machine = Machinery.query.get(machinery_id)
    user_id = get_jwt_identity()
    
    if not machine:
        return jsonify({'message': '机械不存在'}), 404
    
    user = User.query.get(user_id)
    if not user:
        return jsonify({'message': '用户不存在'}), 404
    
    can_operate, message = machine.can_be_operated_by(user)
    
    from app.models.machinery import OperationCertVerifyLog
    verify_log = OperationCertVerifyLog(
        user_id=user_id,
        machinery_id=machine.id,
        operation_level=machine.required_operation_level,
        user_operation_level=user.operation_level,
        cert_valid=user.is_operation_cert_valid(),
        cert_expiry_date=user.operation_cert_validity,
        verify_result=can_operate,
        verify_time=datetime.utcnow(),
        failure_reason=None if can_operate else message
    )
    db.session.add(verify_log)
    db.session.commit()
    
    return jsonify({
        'can_operate': can_operate,
        'message': message,
        'verification': {
            'machinery_id': machine.id,
            'machinery_code': machine.machinery_code,
            'required_level': machine.required_operation_level,
            'user_level': user.operation_level,
            'cert_valid': user.is_operation_cert_valid(),
            'cert_expiry': str(user.operation_cert_validity) if user.operation_cert_validity else None
        }
    }), 200


@machinery_bp.route('/cert-verify-logs', methods=['GET'])
@jwt_required()
def get_cert_verify_logs():
    from app.models.machinery import OperationCertVerifyLog
    
    user_id = request.args.get('user_id', type=int)
    machinery_id = request.args.get('machinery_id', type=int)
    limit = request.args.get('limit', 100, type=int)
    
    query = OperationCertVerifyLog.query
    
    if user_id:
        query = query.filter_by(user_id=user_id)
    if machinery_id:
        query = query.filter_by(machinery_id=machinery_id)
    
    logs = query.order_by(OperationCertVerifyLog.verify_time.desc()).limit(limit).all()
    
    return jsonify([{
        'id': l.id,
        'user_id': l.user_id,
        'machinery_id': l.machinery_id,
        'required_level': l.operation_level,
        'user_level': l.user_operation_level,
        'cert_valid': l.cert_valid,
        'cert_expiry': str(l.cert_expiry_date) if l.cert_expiry_date else None,
        'verify_result': l.verify_result,
        'verify_time': str(l.verify_time) if l.verify_time else None,
        'failure_reason': l.failure_reason
    } for l in logs]), 200


from flask import current_app
