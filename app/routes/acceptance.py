from datetime import datetime
from flask import Blueprint, request, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required
from app import db
from app.models.acceptance import AcceptanceApplication, AcceptanceStatus, AcceptanceType, AcceptanceAttachment

acceptance_bp = Blueprint('acceptance', __name__)


@acceptance_bp.route('', methods=['GET'])
@jwt_required()
def get_acceptances():
    project_id = request.args.get('project_id', type=int)
    status = request.args.get('status')
    acceptance_type = request.args.get('acceptance_type')
    is_duplicate = request.args.get('is_duplicate', type=bool)
    
    query = AcceptanceApplication.query
    
    if project_id:
        query = query.filter_by(project_id=project_id)
    if status:
        query = query.filter_by(status=status)
    if acceptance_type:
        query = query.filter_by(acceptance_type=acceptance_type)
    if is_duplicate is not None:
        query = query.filter_by(is_duplicate=is_duplicate)
    
    acceptances = query.order_by(AcceptanceApplication.application_time.desc()).all()
    
    return jsonify([{
        'id': a.id,
        'project_id': a.project_id,
        'application_code': a.application_code,
        'acceptance_type': a.acceptance_type,
        'work_section': a.work_section,
        'work_content': a.work_content,
        'construction_team': a.construction_team,
        'team_leader': a.team_leader,
        'team_leader_id': a.team_leader_id,
        'submitter_id': a.submitter_id,
        'reviewer_id': a.reviewer_id,
        'quality_standard': a.quality_standard,
        'inspection_result': a.inspection_result,
        'measurement_data': a.measurement_data,
        'is_duplicate': a.is_duplicate,
        'duplicate_with_id': a.duplicate_with_id,
        'status': a.status,
        'review_comment': a.review_comment,
        'work_start_time': str(a.work_start_time) if a.work_start_time else None,
        'work_end_time': str(a.work_end_time) if a.work_end_time else None,
        'application_time': str(a.application_time) if a.application_time else None,
        'created_at': str(a.created_at),
        'reviewed_at': str(a.reviewed_at) if a.reviewed_at else None,
        'archived_at': str(a.archived_at) if a.archived_at else None
    } for a in acceptances]), 200


@acceptance_bp.route('/<int:acceptance_id>', methods=['GET'])
@jwt_required()
def get_acceptance(acceptance_id):
    acceptance = AcceptanceApplication.query.get(acceptance_id)
    
    if not acceptance:
        return jsonify({'message': '验收申请不存在'}), 404
    
    return jsonify({
        'id': acceptance.id,
        'project_id': acceptance.project_id,
        'application_code': acceptance.application_code,
        'acceptance_type': acceptance.acceptance_type,
        'work_section': acceptance.work_section,
        'work_content': acceptance.work_content,
        'construction_team': acceptance.construction_team,
        'team_leader': acceptance.team_leader,
        'team_leader_id': acceptance.team_leader_id,
        'submitter_id': acceptance.submitter_id,
        'reviewer_id': acceptance.reviewer_id,
        'quality_standard': acceptance.quality_standard,
        'inspection_result': acceptance.inspection_result,
        'measurement_data': acceptance.measurement_data,
        'is_duplicate': acceptance.is_duplicate,
        'duplicate_with_id': acceptance.duplicate_with_id,
        'status': acceptance.status,
        'review_comment': acceptance.review_comment,
        'work_start_time': str(acceptance.work_start_time) if acceptance.work_start_time else None,
        'work_end_time': str(acceptance.work_end_time) if acceptance.work_end_time else None,
        'application_time': str(acceptance.application_time) if acceptance.application_time else None,
        'created_at': str(acceptance.created_at),
        'updated_at': str(acceptance.updated_at),
        'reviewed_at': str(acceptance.reviewed_at) if acceptance.reviewed_at else None,
        'archived_at': str(acceptance.archived_at) if acceptance.archived_at else None
    }), 200


@acceptance_bp.route('', methods=['POST'])
@jwt_required()
def create_acceptance():
    data = request.get_json()
    user_id = get_jwt_identity()
    
    if not data or not data.get('project_id') or not data.get('work_section') or not data.get('work_content'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    application_code = f'ACC-{datetime.now().strftime("%Y%m%d%H%M%S")}'
    
    acceptance = AcceptanceApplication(
        project_id=data['project_id'],
        application_code=application_code,
        acceptance_type=data.get('acceptance_type', AcceptanceType.HIDDEN_WORK.value),
        work_section=data['work_section'],
        work_content=data['work_content'],
        construction_team=data.get('construction_team'),
        team_leader=data.get('team_leader'),
        team_leader_id=data.get('team_leader_id'),
        quality_standard=data.get('quality_standard'),
        inspection_result=data.get('inspection_result'),
        measurement_data=data.get('measurement_data')
    )
    
    if data.get('work_start_time'):
        try:
            acceptance.work_start_time = datetime.strptime(data['work_start_time'], '%Y-%m-%d %H:%M:%S')
        except ValueError:
            try:
                acceptance.work_start_time = datetime.strptime(data['work_start_time'], '%Y-%m-%d')
            except ValueError:
                pass
    
    if data.get('work_end_time'):
        try:
            acceptance.work_end_time = datetime.strptime(data['work_end_time'], '%Y-%m-%d %H:%M:%S')
        except ValueError:
            try:
                acceptance.work_end_time = datetime.strptime(data['work_end_time'], '%Y-%m-%d')
            except ValueError:
                pass
    
    db.session.add(acceptance)
    db.session.commit()
    
    return jsonify({
        'message': '验收申请创建成功',
        'acceptance': {
            'id': acceptance.id,
            'application_code': acceptance.application_code,
            'status': acceptance.status
        }
    }), 201


@acceptance_bp.route('/<int:acceptance_id>', methods=['PUT'])
@jwt_required()
def update_acceptance(acceptance_id):
    acceptance = AcceptanceApplication.query.get(acceptance_id)
    
    if not acceptance:
        return jsonify({'message': '验收申请不存在'}), 404
    
    if acceptance.status != AcceptanceStatus.DRAFT.value:
        return jsonify({'message': '只能编辑草稿状态的申请'}), 400
    
    data = request.get_json()
    
    if data.get('work_section'):
        acceptance.work_section = data['work_section']
    if data.get('work_content'):
        acceptance.work_content = data['work_content']
    if data.get('acceptance_type'):
        acceptance.acceptance_type = data['acceptance_type']
    if data.get('construction_team'):
        acceptance.construction_team = data['construction_team']
    if data.get('team_leader'):
        acceptance.team_leader = data['team_leader']
    if data.get('quality_standard'):
        acceptance.quality_standard = data['quality_standard']
    if data.get('inspection_result'):
        acceptance.inspection_result = data['inspection_result']
    if data.get('measurement_data'):
        acceptance.measurement_data = data['measurement_data']
    
    if data.get('work_start_time'):
        try:
            acceptance.work_start_time = datetime.strptime(data['work_start_time'], '%Y-%m-%d %H:%M:%S')
        except ValueError:
            pass
    if data.get('work_end_time'):
        try:
            acceptance.work_end_time = datetime.strptime(data['work_end_time'], '%Y-%m-%d %H:%M:%S')
        except ValueError:
            pass
    
    db.session.commit()
    
    return jsonify({'message': '验收申请更新成功'}), 200


@acceptance_bp.route('/<int:acceptance_id>/submit', methods=['POST'])
@jwt_required()
def submit_acceptance(acceptance_id):
    acceptance = AcceptanceApplication.query.get(acceptance_id)
    user_id = get_jwt_identity()
    
    if not acceptance:
        return jsonify({'message': '验收申请不存在'}), 404
    
    if acceptance.status != AcceptanceStatus.DRAFT.value:
        return jsonify({'message': '只能提交草稿状态的申请'}), 400
    
    success, message = acceptance.submit(user_id)
    
    if success:
        db.session.commit()
        return jsonify({
            'message': message,
            'status': acceptance.status,
            'is_duplicate': acceptance.is_duplicate,
            'duplicate_with_id': acceptance.duplicate_with_id
        }), 200
    
    return jsonify({'message': message}), 400


@acceptance_bp.route('/<int:acceptance_id>/check-duplicate', methods=['GET'])
@jwt_required()
def check_duplicate(acceptance_id):
    acceptance = AcceptanceApplication.query.get(acceptance_id)
    
    if not acceptance:
        return jsonify({'message': '验收申请不存在'}), 404
    
    from flask import current_app
    check_days = current_app.config.get('ACCEPTANCE_DUPLICATE_CHECK_DAYS', 30)
    
    is_duplicate, duplicate_id = acceptance.check_duplicate(check_days)
    
    duplicate_info = None
    if duplicate_id:
        duplicate = AcceptanceApplication.query.get(duplicate_id)
        if duplicate:
            duplicate_info = {
                'id': duplicate.id,
                'application_code': duplicate.application_code,
                'work_section': duplicate.work_section,
                'work_content': duplicate.work_content,
                'status': duplicate.status,
                'application_time': str(duplicate.application_time) if duplicate.application_time else None
            }
    
    return jsonify({
        'is_duplicate': is_duplicate,
        'duplicate_with_id': duplicate_id,
        'duplicate_info': duplicate_info,
        'check_days': check_days
    }), 200


@acceptance_bp.route('/<int:acceptance_id>/approve', methods=['POST'])
@jwt_required()
def approve_acceptance(acceptance_id):
    acceptance = AcceptanceApplication.query.get(acceptance_id)
    user_id = get_jwt_identity()
    
    if not acceptance:
        return jsonify({'message': '验收申请不存在'}), 404
    
    if acceptance.status != AcceptanceStatus.PENDING_REVIEW.value:
        return jsonify({'message': '只能审核待审核状态的申请'}), 400
    
    data = request.get_json() or {}
    comment = data.get('comment')
    
    success, message = acceptance.review_approve(user_id, comment)
    
    if success:
        db.session.commit()
        return jsonify({
            'message': message,
            'status': acceptance.status
        }), 200
    
    return jsonify({'message': message}), 400


@acceptance_bp.route('/<int:acceptance_id>/reject', methods=['POST'])
@jwt_required()
def reject_acceptance(acceptance_id):
    acceptance = AcceptanceApplication.query.get(acceptance_id)
    user_id = get_jwt_identity()
    
    if not acceptance:
        return jsonify({'message': '验收申请不存在'}), 404
    
    if acceptance.status != AcceptanceStatus.PENDING_REVIEW.value:
        return jsonify({'message': '只能审核待审核状态的申请'}), 400
    
    data = request.get_json() or {}
    comment = data.get('comment')
    
    if not comment:
        return jsonify({'message': '请填写拒绝原因'}), 400
    
    success, message = acceptance.review_reject(user_id, comment)
    
    if success:
        db.session.commit()
        return jsonify({
            'message': message,
            'status': acceptance.status
        }), 200
    
    return jsonify({'message': message}), 400


@acceptance_bp.route('/<int:acceptance_id>/archive', methods=['POST'])
@jwt_required()
def archive_acceptance(acceptance_id):
    acceptance = AcceptanceApplication.query.get(acceptance_id)
    
    if not acceptance:
        return jsonify({'message': '验收申请不存在'}), 404
    
    success, message = acceptance.archive()
    
    if success:
        db.session.commit()
        return jsonify({
            'message': message,
            'status': acceptance.status
        }), 200
    
    return jsonify({'message': message}), 400


@acceptance_bp.route('/pending-review', methods=['GET'])
@jwt_required()
def get_pending_review():
    acceptances = AcceptanceApplication.query.filter(
        AcceptanceApplication.status.in_([
            AcceptanceStatus.PENDING_REVIEW.value,
            AcceptanceStatus.BLOCKED.value
        ])
    ).order_by(AcceptanceApplication.application_time.desc()).all()
    
    return jsonify([{
        'id': a.id,
        'project_id': a.project_id,
        'application_code': a.application_code,
        'acceptance_type': a.acceptance_type,
        'work_section': a.work_section,
        'work_content': a.work_content,
        'is_duplicate': a.is_duplicate,
        'duplicate_with_id': a.duplicate_with_id,
        'duplicate_confidence': float(a.duplicate_confidence) if a.duplicate_confidence else None,
        'status': a.status,
        'block_reason': a.block_reason,
        'application_time': str(a.application_time) if a.application_time else None
    } for a in acceptances]), 200


@acceptance_bp.route('/blocked', methods=['GET'])
@jwt_required()
def get_blocked_acceptances():
    acceptances = AcceptanceApplication.query.filter_by(
        status=AcceptanceStatus.BLOCKED.value
    ).order_by(AcceptanceApplication.application_time.desc()).all()
    
    return jsonify([{
        'id': a.id,
        'project_id': a.project_id,
        'application_code': a.application_code,
        'acceptance_type': a.acceptance_type,
        'work_section': a.work_section,
        'work_content': a.work_content,
        'is_duplicate': a.is_duplicate,
        'duplicate_with_id': a.duplicate_with_id,
        'duplicate_confidence': float(a.duplicate_confidence) if a.duplicate_confidence else None,
        'block_reason': a.block_reason,
        'application_time': str(a.application_time) if a.application_time else None
    } for a in acceptances]), 200


@acceptance_bp.route('/<int:acceptance_id>/unblock', methods=['POST'])
@jwt_required()
def unblock_acceptance(acceptance_id):
    acceptance = AcceptanceApplication.query.get(acceptance_id)
    user_id = get_jwt_identity()
    
    if not acceptance:
        return jsonify({'message': '验收申请不存在'}), 404
    
    if acceptance.status != AcceptanceStatus.BLOCKED.value:
        return jsonify({'message': '非拦截状态，无法解除拦截'}), 400
    
    data = request.get_json() or {}
    comment = data.get('comment')
    
    success, message = acceptance.unblock(user_id, comment)
    
    if success:
        db.session.commit()
        
        from app.models.project import Project
        project = Project.query.get(acceptance.project_id)
        if project:
            from app.services.notification_service import NotificationService
            NotificationService.send_site_message(
                recipient_id=acceptance.submitter_id,
                title=f"验收单解除拦截：{acceptance.application_code}",
                content=f"您提交的验收单（{acceptance.application_code}）已由监理解除拦截，进入审核流程。\n监理备注：{comment or '无'}",
                is_important=True,
                related_type='acceptance',
                related_id=acceptance.id
            )
        
        return jsonify({
            'message': message,
            'status': acceptance.status
        }), 200
    
    return jsonify({'message': message}), 400


@acceptance_bp.route('/<int:acceptance_id>/duplicate-check-history', methods=['GET'])
@jwt_required()
def get_duplicate_check_history(acceptance_id):
    acceptance = AcceptanceApplication.query.get(acceptance_id)
    
    if not acceptance:
        return jsonify({'message': '验收申请不存在'}), 404
    
    from app.models.acceptance import DuplicateCheckHistory
    
    history = DuplicateCheckHistory.query.filter_by(
        acceptance_application_id=acceptance_id
    ).order_by(DuplicateCheckHistory.check_time.desc()).all()
    
    return jsonify([{
        'id': h.id,
        'is_duplicate': h.is_duplicate,
        'duplicate_with_id': h.duplicate_with_id,
        'confidence': float(h.confidence) if h.confidence else None,
        'check_time': str(h.check_time) if h.check_time else None,
        'check_days': h.check_days,
        'check_level': h.check_level
    } for h in history]), 200


@acceptance_bp.route('/<int:acceptance_id>/approve', methods=['POST'])
@jwt_required()
def approve_acceptance(acceptance_id):
    acceptance = AcceptanceApplication.query.get(acceptance_id)
    user_id = get_jwt_identity()
    
    if not acceptance:
        return jsonify({'message': '验收申请不存在'}), 404
    
    if acceptance.status == AcceptanceStatus.BLOCKED.value:
        unblock_success, unblock_msg = acceptance.unblock(user_id)
        if not unblock_success:
            return jsonify({'message': f'解除拦截失败：{unblock_msg}'}), 400
    
    if acceptance.status != AcceptanceStatus.PENDING_REVIEW.value:
        return jsonify({'message': '只能审核待审核状态的申请'}), 400
    
    data = request.get_json() or {}
    comment = data.get('comment')
    
    success, message = acceptance.review_approve(user_id, comment)
    
    if success:
        db.session.commit()
        return jsonify({
            'message': message,
            'status': acceptance.status
        }), 200
    
    return jsonify({'message': message}), 400


@acceptance_bp.route('/<int:acceptance_id>/reject', methods=['POST'])
@jwt_required()
def reject_acceptance(acceptance_id):
    acceptance = AcceptanceApplication.query.get(acceptance_id)
    user_id = get_jwt_identity()
    
    if not acceptance:
        return jsonify({'message': '验收申请不存在'}), 404
    
    if acceptance.status not in [AcceptanceStatus.PENDING_REVIEW.value, AcceptanceStatus.BLOCKED.value]:
        return jsonify({'message': '只能审核待审核或被拦截状态的申请'}), 400
    
    data = request.get_json() or {}
    comment = data.get('comment')
    
    if not comment:
        return jsonify({'message': '请填写拒绝原因'}), 400
    
    success, message = acceptance.review_reject(user_id, comment)
    
    if success:
        db.session.commit()
        return jsonify({
            'message': message,
            'status': acceptance.status
        }), 200
    
    return jsonify({'message': message}), 400
