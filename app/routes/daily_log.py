from datetime import datetime, date
from flask import Blueprint, request, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required
from app import db
from app.models.daily_log import DailyLog, DailyLogStatus, DailyLogStatistics, DailyLogAttachment

daily_log_bp = Blueprint('daily_log', __name__)


@daily_log_bp.route('', methods=['GET'])
@jwt_required()
def get_daily_logs():
    project_id = request.args.get('project_id', type=int)
    status = request.args.get('status')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    query = DailyLog.query
    
    if project_id:
        query = query.filter_by(project_id=project_id)
    if status:
        query = query.filter_by(status=status)
    if start_date:
        try:
            start = datetime.strptime(start_date, '%Y-%m-%d').date()
            query = query.filter(DailyLog.log_date >= start)
        except ValueError:
            pass
    if end_date:
        try:
            end = datetime.strptime(end_date, '%Y-%m-%d').date()
            query = query.filter(DailyLog.log_date <= end)
        except ValueError:
            pass
    
    logs = query.order_by(DailyLog.log_date.desc(), DailyLog.created_at.desc()).all()
    
    return jsonify([{
        'id': l.id,
        'project_id': l.project_id,
        'log_date': str(l.log_date),
        'weather_morning': l.weather_morning,
        'weather_afternoon': l.weather_afternoon,
        'temperature_min': l.temperature_min,
        'temperature_max': l.temperature_max,
        'construction_content': l.construction_content,
        'key_work_sections': l.key_work_sections,
        'construction_progress': l.construction_progress,
        'quality_situation': l.quality_situation,
        'safety_situation': l.safety_situation,
        'technical_disclosure': l.technical_disclosure,
        'labor_count': l.labor_count,
        'labor_details': l.labor_details,
        'equipment_usage': l.equipment_usage,
        'material_arrival': l.material_arrival,
        'problems_encountered': l.problems_encountered,
        'solutions': l.solutions,
        'tomorrow_plan': l.tomorrow_plan,
        'status': l.status,
        'review_comment': l.review_comment,
        'creator_id': l.creator_id,
        'reviewer_id': l.reviewer_id,
        'created_at': str(l.created_at),
        'reviewed_at': str(l.reviewed_at) if l.reviewed_at else None
    } for l in logs]), 200


@daily_log_bp.route('/<int:log_id>', methods=['GET'])
@jwt_required()
def get_daily_log(log_id):
    log = DailyLog.query.get(log_id)
    
    if not log:
        return jsonify({'message': '施工日志不存在'}), 404
    
    return jsonify({
        'id': log.id,
        'project_id': log.project_id,
        'log_date': str(log.log_date),
        'weather_morning': log.weather_morning,
        'weather_afternoon': log.weather_afternoon,
        'temperature_min': log.temperature_min,
        'temperature_max': log.temperature_max,
        'construction_content': log.construction_content,
        'key_work_sections': log.key_work_sections,
        'construction_progress': log.construction_progress,
        'quality_situation': log.quality_situation,
        'safety_situation': log.safety_situation,
        'technical_disclosure': log.technical_disclosure,
        'labor_count': log.labor_count,
        'labor_details': log.labor_details,
        'equipment_usage': log.equipment_usage,
        'material_arrival': log.material_arrival,
        'problems_encountered': log.problems_encountered,
        'solutions': log.solutions,
        'tomorrow_plan': log.tomorrow_plan,
        'status': log.status,
        'review_comment': log.review_comment,
        'creator_id': log.creator_id,
        'reviewer_id': log.reviewer_id,
        'created_at': str(log.created_at),
        'updated_at': str(log.updated_at),
        'reviewed_at': str(log.reviewed_at) if log.reviewed_at else None
    }), 200


@daily_log_bp.route('', methods=['POST'])
@jwt_required()
def create_daily_log():
    data = request.get_json()
    user_id = get_jwt_identity()
    
    if not data or not data.get('project_id') or not data.get('log_date'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    try:
        log_date = datetime.strptime(data['log_date'], '%Y-%m-%d').date()
    except ValueError:
        return jsonify({'message': '日期格式错误，应为YYYY-MM-DD'}), 400
    
    existing = DailyLog.query.filter_by(
        project_id=data['project_id'],
        log_date=log_date
    ).first()
    
    if existing:
        return jsonify({'message': '该日期的施工日志已存在'}), 400
    
    log = DailyLog(
        project_id=data['project_id'],
        log_date=log_date,
        creator_id=user_id
    )
    
    _fill_daily_log_fields(log, data)
    
    db.session.add(log)
    db.session.commit()
    
    return jsonify({
        'message': '施工日志创建成功',
        'log': {
            'id': log.id,
            'log_date': str(log.log_date),
            'status': log.status
        }
    }), 201


@daily_log_bp.route('/<int:log_id>', methods=['PUT'])
@jwt_required()
def update_daily_log(log_id):
    log = DailyLog.query.get(log_id)
    
    if not log:
        return jsonify({'message': '施工日志不存在'}), 404
    
    if not log.is_editable():
        return jsonify({'message': '当前状态下无法编辑'}), 400
    
    data = request.get_json()
    _fill_daily_log_fields(log, data)
    
    db.session.commit()
    
    return jsonify({'message': '施工日志更新成功'}), 200


@daily_log_bp.route('/<int:log_id>/submit', methods=['POST'])
@jwt_required()
def submit_daily_log(log_id):
    log = DailyLog.query.get(log_id)
    
    if not log:
        return jsonify({'message': '施工日志不存在'}), 404
    
    if log.status != DailyLogStatus.DRAFT.value:
        return jsonify({'message': '只能提交草稿状态的日志'}), 400
    
    success = log.submit()
    
    if success:
        db.session.commit()
        return jsonify({
            'message': '提交成功',
            'status': log.status
        }), 200
    
    return jsonify({'message': '提交失败'}), 400


@daily_log_bp.route('/<int:log_id>/approve', methods=['POST'])
@jwt_required()
def approve_daily_log(log_id):
    log = DailyLog.query.get(log_id)
    user_id = get_jwt_identity()
    
    if not log:
        return jsonify({'message': '施工日志不存在'}), 404
    
    if log.status != DailyLogStatus.SUBMITTED.value:
        return jsonify({'message': '只能审核已提交的日志'}), 400
    
    data = request.get_json() or {}
    comment = data.get('comment')
    
    success = log.approve(user_id, comment)
    
    if success:
        db.session.commit()
        return jsonify({
            'message': '审核通过',
            'status': log.status
        }), 200
    
    return jsonify({'message': '审核失败'}), 400


@daily_log_bp.route('/<int:log_id>/reject', methods=['POST'])
@jwt_required()
def reject_daily_log(log_id):
    log = DailyLog.query.get(log_id)
    user_id = get_jwt_identity()
    
    if not log:
        return jsonify({'message': '施工日志不存在'}), 404
    
    if log.status != DailyLogStatus.SUBMITTED.value:
        return jsonify({'message': '只能审核已提交的日志'}), 400
    
    data = request.get_json() or {}
    comment = data.get('comment')
    
    if not comment:
        return jsonify({'message': '请填写拒绝原因'}), 400
    
    success = log.reject(user_id, comment)
    
    if success:
        db.session.commit()
        return jsonify({
            'message': '已拒绝',
            'status': log.status
        }), 200
    
    return jsonify({'message': '操作失败'}), 400


@daily_log_bp.route('/statistics', methods=['GET'])
@jwt_required()
def get_statistics():
    project_id = request.args.get('project_id', type=int)
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    if not project_id:
        return jsonify({'message': '请指定工程ID'}), 400
    
    try:
        start = datetime.strptime(start_date, '%Y-%m-%d').date() if start_date else None
        end = datetime.strptime(end_date, '%Y-%m-%d').date() if end_date else None
    except ValueError:
        return jsonify({'message': '日期格式错误'}), 400
    
    log_count = DailyLogStatistics.get_project_log_count(project_id, start, end)
    
    missing_dates = []
    if start and end:
        missing_dates = DailyLogStatistics.get_missing_log_dates(project_id, start, end)
    
    return jsonify({
        'project_id': project_id,
        'start_date': start_date,
        'end_date': end_date,
        'approved_log_count': log_count,
        'missing_dates_count': len(missing_dates),
        'missing_dates': [str(d) for d in missing_dates]
    }), 200


def _fill_daily_log_fields(log, data):
    if data.get('weather_morning'):
        log.weather_morning = data['weather_morning']
    if data.get('weather_afternoon'):
        log.weather_afternoon = data['weather_afternoon']
    if data.get('temperature_min') is not None:
        log.temperature_min = data['temperature_min']
    if data.get('temperature_max') is not None:
        log.temperature_max = data['temperature_max']
    
    if data.get('construction_content'):
        log.construction_content = data['construction_content']
    if data.get('key_work_sections'):
        log.key_work_sections = data['key_work_sections']
    if data.get('construction_progress'):
        log.construction_progress = data['construction_progress']
    
    if data.get('quality_situation'):
        log.quality_situation = data['quality_situation']
    if data.get('safety_situation'):
        log.safety_situation = data['safety_situation']
    if data.get('technical_disclosure'):
        log.technical_disclosure = data['technical_disclosure']
    
    if data.get('labor_count') is not None:
        log.labor_count = data['labor_count']
    if data.get('labor_details'):
        log.labor_details = data['labor_details']
    if data.get('equipment_usage'):
        log.equipment_usage = data['equipment_usage']
    if data.get('material_arrival'):
        log.material_arrival = data['material_arrival']
    
    if data.get('problems_encountered'):
        log.problems_encountered = data['problems_encountered']
    if data.get('solutions'):
        log.solutions = data['solutions']
    if data.get('tomorrow_plan'):
        log.tomorrow_plan = data['tomorrow_plan']
