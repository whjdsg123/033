from datetime import datetime, date
from flask import Blueprint, request, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required
from app import db
from app.models.project import Project, ProjectStatus, ProjectEvent

project_bp = Blueprint('project', __name__)


@project_bp.route('', methods=['GET'])
@jwt_required()
def get_projects():
    status = request.args.get('status')
    project_type = request.args.get('project_type')
    
    query = Project.query
    
    if status:
        query = query.filter_by(status=status)
    if project_type:
        query = query.filter_by(project_type=project_type)
    
    projects = query.order_by(Project.created_at.desc()).all()
    
    return jsonify([{
        'id': p.id,
        'project_code': p.project_code,
        'project_name': p.project_name,
        'project_location': p.project_location,
        'project_type': p.project_type,
        'description': p.description,
        'total_budget': float(p.total_budget) if p.total_budget else 0,
        'total_area': float(p.total_area) if p.total_area else 0,
        'planned_start_date': str(p.planned_start_date) if p.planned_start_date else None,
        'planned_end_date': str(p.planned_end_date) if p.planned_end_date else None,
        'actual_start_date': str(p.actual_start_date) if p.actual_start_date else None,
        'actual_end_date': str(p.actual_end_date) if p.actual_end_date else None,
        'status': p.status,
        'owner_unit': p.owner_unit,
        'design_unit': p.design_unit,
        'supervision_unit': p.supervision_unit,
        'construction_unit': p.construction_unit,
        'created_at': str(p.created_at)
    } for p in projects]), 200


@project_bp.route('/<int:project_id>', methods=['GET'])
@jwt_required()
def get_project(project_id):
    project = Project.query.get(project_id)
    
    if not project:
        return jsonify({'message': '工程不存在'}), 404
    
    return jsonify({
        'id': project.id,
        'project_code': project.project_code,
        'project_name': project.project_name,
        'project_location': project.project_location,
        'project_type': project.project_type,
        'description': project.description,
        'total_budget': float(project.total_budget) if project.total_budget else 0,
        'total_area': float(project.total_area) if project.total_area else 0,
        'planned_start_date': str(project.planned_start_date) if project.planned_start_date else None,
        'planned_end_date': str(project.planned_end_date) if project.planned_end_date else None,
        'actual_start_date': str(project.actual_start_date) if project.actual_start_date else None,
        'actual_end_date': str(project.actual_end_date) if project.actual_end_date else None,
        'status': project.status,
        'owner_unit': project.owner_unit,
        'design_unit': project.design_unit,
        'supervision_unit': project.supervision_unit,
        'construction_unit': project.construction_unit,
        'creator_id': project.creator_id,
        'created_at': str(project.created_at),
        'updated_at': str(project.updated_at)
    }), 200


@project_bp.route('', methods=['POST'])
@jwt_required()
def create_project():
    data = request.get_json()
    user_id = get_jwt_identity()
    
    if not data or not data.get('project_code') or not data.get('project_name'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    if Project.query.filter_by(project_code=data['project_code']).first():
        return jsonify({'message': '工程编号已存在'}), 400
    
    project = Project(
        project_code=data['project_code'],
        project_name=data['project_name'],
        project_location=data.get('project_location'),
        project_type=data.get('project_type'),
        description=data.get('description'),
        total_budget=data.get('total_budget', 0),
        total_area=data.get('total_area', 0),
        owner_unit=data.get('owner_unit'),
        design_unit=data.get('design_unit'),
        supervision_unit=data.get('supervision_unit'),
        construction_unit=data.get('construction_unit'),
        creator_id=user_id
    )
    
    if data.get('planned_start_date'):
        try:
            project.planned_start_date = datetime.strptime(data['planned_start_date'], '%Y-%m-%d').date()
        except ValueError:
            pass
    
    if data.get('planned_end_date'):
        try:
            project.planned_end_date = datetime.strptime(data['planned_end_date'], '%Y-%m-%d').date()
        except ValueError:
            pass
    
    db.session.add(project)
    db.session.commit()
    
    return jsonify({
        'message': '工程创建成功',
        'project': {
            'id': project.id,
            'project_code': project.project_code,
            'project_name': project.project_name,
            'status': project.status
        }
    }), 201


@project_bp.route('/<int:project_id>', methods=['PUT'])
@jwt_required()
def update_project(project_id):
    project = Project.query.get(project_id)
    
    if not project:
        return jsonify({'message': '工程不存在'}), 404
    
    data = request.get_json()
    
    if data.get('project_name'):
        project.project_name = data['project_name']
    if data.get('project_location'):
        project.project_location = data['project_location']
    if data.get('description'):
        project.description = data['description']
    if data.get('total_budget') is not None:
        project.total_budget = data['total_budget']
    if data.get('total_area') is not None:
        project.total_area = data['total_area']
    
    if data.get('planned_start_date'):
        try:
            project.planned_start_date = datetime.strptime(data['planned_start_date'], '%Y-%m-%d').date()
        except ValueError:
            pass
    if data.get('planned_end_date'):
        try:
            project.planned_end_date = datetime.strptime(data['planned_end_date'], '%Y-%m-%d').date()
        except ValueError:
            pass
    
    if data.get('owner_unit'):
        project.owner_unit = data['owner_unit']
    if data.get('design_unit'):
        project.design_unit = data['design_unit']
    if data.get('supervision_unit'):
        project.supervision_unit = data['supervision_unit']
    if data.get('construction_unit'):
        project.construction_unit = data['construction_unit']
    
    db.session.commit()
    
    return jsonify({'message': '工程更新成功'}), 200


@project_bp.route('/<int:project_id>/enter-site', methods=['POST'])
@jwt_required()
def enter_site(project_id):
    project = Project.query.get(project_id)
    
    if not project:
        return jsonify({'message': '工程不存在'}), 404
    
    if not project.can_enter_site():
        return jsonify({'message': f'当前状态({project.status})无法进场'}), 400
    
    actual_date = None
    if request.get_json() and request.get_json().get('actual_date'):
        try:
            actual_date = datetime.strptime(request.get_json()['actual_date'], '%Y-%m-%d').date()
        except ValueError:
            pass
    
    success = project.enter_site(actual_date)
    
    if success:
        db.session.commit()
        return jsonify({
            'message': '进场成功',
            'status': project.status,
            'actual_start_date': str(project.actual_start_date) if project.actual_start_date else None
        }), 200
    
    return jsonify({'message': '进场失败'}), 400


@project_bp.route('/<int:project_id>/start-construction', methods=['POST'])
@jwt_required()
def start_construction(project_id):
    project = Project.query.get(project_id)
    
    if not project:
        return jsonify({'message': '工程不存在'}), 404
    
    if not project.can_start_construction():
        return jsonify({'message': f'当前状态({project.status})无法开始施工'}), 400
    
    success = project.start_construction()
    
    if success:
        db.session.commit()
        return jsonify({
            'message': '施工开始',
            'status': project.status
        }), 200
    
    return jsonify({'message': '开始施工失败'}), 400


@project_bp.route('/<int:project_id>/start-acceptance', methods=['POST'])
@jwt_required()
def start_acceptance(project_id):
    project = Project.query.get(project_id)
    
    if not project:
        return jsonify({'message': '工程不存在'}), 404
    
    if not project.can_start_acceptance():
        return jsonify({'message': f'当前状态({project.status})无法进入验收阶段'}), 400
    
    success = project.start_acceptance()
    
    if success:
        db.session.commit()
        return jsonify({
            'message': '进入验收阶段',
            'status': project.status
        }), 200
    
    return jsonify({'message': '进入验收阶段失败'}), 400


@project_bp.route('/<int:project_id>/complete', methods=['POST'])
@jwt_required()
def complete_project(project_id):
    project = Project.query.get(project_id)
    
    if not project:
        return jsonify({'message': '工程不存在'}), 404
    
    if not project.can_complete():
        return jsonify({'message': f'当前状态({project.status})无法竣工'}), 400
    
    actual_date = None
    if request.get_json() and request.get_json().get('actual_date'):
        try:
            actual_date = datetime.strptime(request.get_json()['actual_date'], '%Y-%m-%d').date()
        except ValueError:
            pass
    
    success = project.complete_project(actual_date)
    
    if success:
        db.session.commit()
        return jsonify({
            'message': '工程竣工',
            'status': project.status,
            'actual_end_date': str(project.actual_end_date) if project.actual_end_date else None
        }), 200
    
    return jsonify({'message': '竣工失败'}), 400


@project_bp.route('/<int:project_id>/events', methods=['GET'])
@jwt_required()
def get_project_events(project_id):
    project = Project.query.get(project_id)
    
    if not project:
        return jsonify({'message': '工程不存在'}), 404
    
    events = ProjectEvent.query.filter_by(project_id=project_id).order_by(
        ProjectEvent.event_time.desc()
    ).all()
    
    return jsonify([{
        'id': e.id,
        'event_type': e.event_type,
        'description': e.description,
        'event_time': str(e.event_time),
        'created_at': str(e.created_at)
    } for e in events]), 200


@project_bp.route('/<int:project_id>/status-flow', methods=['GET'])
@jwt_required()
def get_status_flow(project_id):
    project = Project.query.get(project_id)
    
    if not project:
        return jsonify({'message': '工程不存在'}), 404
    
    status_flow = [
        {
            'status': ProjectStatus.DRAFT.value,
            'name': '草稿',
            'description': '工程信息创建阶段',
            'can_transition': project.status == ProjectStatus.DRAFT.value,
            'next_status': ProjectStatus.APPROVED.value
        },
        {
            'status': ProjectStatus.APPROVED.value,
            'name': '已批准',
            'description': '工程已批准，可进场',
            'can_transition': project.status == ProjectStatus.APPROVED.value,
            'next_status': ProjectStatus.ENTERED.value
        },
        {
            'status': ProjectStatus.ENTERED.value,
            'name': '已进场',
            'description': '工程已进场，准备施工',
            'can_transition': project.status == ProjectStatus.ENTERED.value,
            'next_status': ProjectStatus.IN_PROGRESS.value
        },
        {
            'status': ProjectStatus.IN_PROGRESS.value,
            'name': '施工中',
            'description': '工程正在施工',
            'can_transition': project.status == ProjectStatus.IN_PROGRESS.value,
            'next_status': ProjectStatus.ACCEPTING.value
        },
        {
            'status': ProjectStatus.ACCEPTING.value,
            'name': '验收中',
            'description': '工程进入验收阶段',
            'can_transition': project.status == ProjectStatus.ACCEPTING.value,
            'next_status': ProjectStatus.COMPLETED.value
        },
        {
            'status': ProjectStatus.COMPLETED.value,
            'name': '已竣工',
            'description': '工程已竣工',
            'can_transition': False,
            'next_status': None
        }
    ]
    
    current_status_info = next((s for s in status_flow if s['status'] == project.status), None)
    
    return jsonify({
        'current_status': project.status,
        'current_status_info': current_status_info,
        'status_flow': status_flow
    }), 200
