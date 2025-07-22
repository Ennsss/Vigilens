# backend/vigilens_core/api/auth_routes.py
from flask import Blueprint, request, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from vigilens_core.database.models import db, User, Role
from functools import wraps

auth_bp = Blueprint('auth_bp', __name__)

def role_required(role):
    """Decorator to restrict access to certain roles."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated or current_user.role != role:
                return jsonify({'message': 'Access forbidden: insufficient permissions'}), 403
            return f(*args, **kwargs)
        return decorated_function
    return decorator

@auth_bp.route('/login', methods=['POST'])
def login():
    """Logs a user in."""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    user = User.query.filter_by(username=username).first()
    
    if user and user.check_password(password):
        login_user(user)
        return jsonify({'message': 'Logged in successfully', 'user': user.to_dict()})
    
    return jsonify({'message': 'Invalid username or password'}), 401

@auth_bp.route('/logout', methods=['POST'])
@login_required
def logout():
    """Logs a user out."""
    logout_user()
    return jsonify({'message': 'Logged out successfully'})

@auth_bp.route('/status', methods=['GET'])
def status():
    """Returns the current user's status."""
    if current_user.is_authenticated:
        return jsonify({'is_logged_in': True, 'user': current_user.to_dict()})
    return jsonify({'is_logged_in': False})

@auth_bp.route('/users', methods=['GET'])
@login_required
@role_required(Role.ADMIN)
def get_users():
    """Returns a list of all users."""
    users = User.query.all()
    return jsonify([user.to_dict() for user in users])

@auth_bp.route('/create_user', methods=['POST'])
@login_required
@role_required(Role.ADMIN)
def create_user():
    """Creates a new user. Only accessible by admins."""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    role_str = data.get('role', 'investigator')

    if not username or not password:
        return jsonify({'message': 'Username and password are required'}), 400

    if User.query.filter_by(username=username).first():
        return jsonify({'message': 'Username already exists'}), 409

    try:
        role = Role(role_str)
    except ValueError:
        return jsonify({'message': 'Invalid role specified'}), 400

    new_user = User(username=username, role=role)
    new_user.set_password(password)
    db.session.add(new_user)
    db.session.commit()

    return jsonify({'message': 'User created successfully', 'user': new_user.to_dict()}), 201

@auth_bp.route('/users/<int:user_id>', methods=['PUT'])
@login_required
@role_required(Role.ADMIN)
def update_user(user_id):
    """Updates an existing user. Only accessible by admins."""
    data = request.get_json()
    user = User.query.get_or_404(user_id)
    
    # Prevent admin from modifying their own role
    if user.id == current_user.id and 'role' in data:
        return jsonify({'message': 'Cannot modify your own role'}), 400
    
    # Update username if provided
    if 'username' in data:
        if data['username'] != user.username and User.query.filter_by(username=data['username']).first():
            return jsonify({'message': 'Username already exists'}), 409
        user.username = data['username']
    
    # Update role if provided
    if 'role' in data:
        try:
            user.role = Role(data['role'])
        except ValueError:
            return jsonify({'message': 'Invalid role specified'}), 400
    
    # Update password if provided
    if 'password' in data and data['password']:
        user.set_password(data['password'])
    
    db.session.commit()
    return jsonify({'message': 'User updated successfully', 'user': user.to_dict()})

@auth_bp.route('/users/<int:user_id>', methods=['DELETE'])
@login_required
@role_required(Role.ADMIN)
def delete_user(user_id):
    """Deletes a user. Only accessible by admins."""
    user = User.query.get_or_404(user_id)
    
    # Prevent admin from deleting themselves
    if user.id == current_user.id:
        return jsonify({'message': 'Cannot delete your own account'}), 400
    
    db.session.delete(user)
    db.session.commit()
    return jsonify({'message': 'User deleted successfully'})
