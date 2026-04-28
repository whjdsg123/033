from datetime import datetime
from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required
from flask_login import login_user, logout_user, login_required, current_user
from app import db
from app.models.user import User
from werkzeug.security import generate_password_hash

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    
    if not data or not data.get('username') or not data.get('email') or not data.get('password'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    if User.query.filter_by(username=data['username']).first():
        return jsonify({'message': '用户名已存在'}), 400
    
    if User.query.filter_by(email=data['email']).first():
        return jsonify({'message': '邮箱已被注册'}), 400
    
    user = User(
        username=data['username'],
        email=data['email'],
        real_name=data.get('real_name', data['username']),
        phone=data.get('phone'),
        role=data.get('role', 'worker')
    )
    user.set_password(data['password'])
    
    if data.get('operation_level'):
        user.operation_level = data['operation_level']
        user.operation_cert_no = data.get('operation_cert_no')
        if data.get('operation_cert_validity'):
            try:
                user.operation_cert_validity = datetime.strptime(
                    data['operation_cert_validity'], '%Y-%m-%d'
                ).date()
            except ValueError:
                pass
    
    db.session.add(user)
    db.session.commit()
    
    return jsonify({
        'message': '注册成功',
        'user': {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'real_name': user.real_name,
            'role': user.role
        }
    }), 201


@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    
    if not data or not data.get('username') or not data.get('password'):
        return jsonify({'message': '缺少用户名或密码'}), 400
    
    user = User.query.filter_by(username=data['username']).first()
    
    if not user or not user.check_password(data['password']):
        return jsonify({'message': '用户名或密码错误'}), 401
    
    if not user.is_active:
        return jsonify({'message': '账户已被禁用'}), 403
    
    login_user(user)
    
    access_token = create_access_token(identity=user.id)
    
    return jsonify({
        'message': '登录成功',
        'access_token': access_token,
        'user': {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'real_name': user.real_name,
            'role': user.role,
            'operation_level': user.operation_level,
            'operation_cert_valid': user.is_operation_cert_valid()
        }
    }), 200


@auth_bp.route('/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    return jsonify({'message': '已退出登录'}), 200


@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def get_current_user():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if not user:
        return jsonify({'message': '用户不存在'}), 404
    
    return jsonify({
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'real_name': user.real_name,
        'phone': user.phone,
        'role': user.role,
        'operation_level': user.operation_level,
        'operation_cert_no': user.operation_cert_no,
        'operation_cert_validity': str(user.operation_cert_validity) if user.operation_cert_validity else None,
        'operation_cert_valid': user.is_operation_cert_valid()
    }), 200


@auth_bp.route('/me', methods=['PUT'])
@jwt_required()
def update_current_user():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if not user:
        return jsonify({'message': '用户不存在'}), 404
    
    data = request.get_json()
    
    if data.get('email') and data['email'] != user.email:
        if User.query.filter_by(email=data['email']).first():
            return jsonify({'message': '邮箱已被使用'}), 400
        user.email = data['email']
    
    if data.get('real_name'):
        user.real_name = data['real_name']
    
    if data.get('phone'):
        user.phone = data['phone']
    
    if data.get('password'):
        user.set_password(data['password'])
    
    db.session.commit()
    
    return jsonify({'message': '更新成功'}), 200


@auth_bp.route('/users', methods=['GET'])
@jwt_required()
def get_users():
    users = User.query.all()
    
    return jsonify([{
        'id': u.id,
        'username': u.username,
        'email': u.email,
        'real_name': u.real_name,
        'phone': u.phone,
        'role': u.role,
        'operation_level': u.operation_level,
        'operation_cert_valid': u.is_operation_cert_valid(),
        'is_active': u.is_active
    } for u in users]), 200


@auth_bp.route('/users/<int:user_id>', methods=['GET'])
@jwt_required()
def get_user(user_id):
    user = User.query.get(user_id)
    
    if not user:
        return jsonify({'message': '用户不存在'}), 404
    
    return jsonify({
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'real_name': user.real_name,
        'phone': user.phone,
        'role': user.role,
        'operation_level': user.operation_level,
        'operation_cert_no': user.operation_cert_no,
        'operation_cert_validity': str(user.operation_cert_validity) if user.operation_cert_validity else None,
        'operation_cert_valid': user.is_operation_cert_valid(),
        'is_active': user.is_active,
        'created_at': str(user.created_at)
    }), 200


@auth_bp.route('/users/<int:user_id>/deactivate', methods=['POST'])
@jwt_required()
def deactivate_user(user_id):
    user = User.query.get(user_id)
    
    if not user:
        return jsonify({'message': '用户不存在'}), 404
    
    current_user_id = get_jwt_identity()
    if current_user_id == user_id:
        return jsonify({'message': '不能禁用自己的账户'}), 400
    
    user.is_active = False
    db.session.commit()
    
    return jsonify({'message': '账户已禁用'}), 200
