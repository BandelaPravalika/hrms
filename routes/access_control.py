from flask import Blueprint, request, jsonify, g
from models import db
from models.user import User
from models.employee import Employee
from models.role import Role, RolePermission
from models.permission import Permission, UserPermission
from utils.audit_logger import log_action
from utils.decorators import token_required, role_required
from werkzeug.security import generate_password_hash
from datetime import datetime
from constants.permissions import MODULES, ACTIONS, get_permission_code

access_control_bp = Blueprint('access_control', __name__)

@access_control_bp.route('/users', methods=['GET'])
@token_required
@role_required(['ADMIN', 'HR'])
def get_users_list():
    """
    Returns the list of users for the Access Control table.
    """
    try:
        users = User.query.filter_by(company_id=g.user.company_id).all()
        output = []
        for user in users:
            # Human-readable last login (simplified for now)
            last_login_str = "Never"
            if user.last_login:
                diff = datetime.utcnow() - user.last_login
                if diff.days == 0:
                    last_login_str = f"Today, {user.last_login.strftime('%I:%M %p')}"
                elif diff.days == 1:
                    last_login_str = f"Yesterday, {user.last_login.strftime('%I:%M %p')}"
                elif diff.days < 7:
                    last_login_str = f"{diff.days} days ago"
                else:
                    last_login_str = f"{diff.days // 7} weeks ago"

            output.append({
                'id': user.id,
                'name': user.name,
                'email': user.email,
                'role': user.role,
                'status': user.status,
                'last_login': last_login_str,
                'username': user.username,
                'permissions': user.get_all_permissions_matrix()
            })
        return jsonify({'success': True, 'users': output}), 200
    except Exception as e:
        return jsonify({'message': 'Failed to fetch users', 'error': str(e)}), 500

@access_control_bp.route('/users/<int:user_id>', methods=['GET'])
@token_required
@role_required(['ADMIN', 'HR'])
def get_user_details(user_id):
    """
    Returns the details of a single user along with their active permissions matrix.
    """
    try:
        user = User.query.get_or_404(user_id)
        if user.company_id != g.user.company_id:
            return jsonify({'message': 'Unauthorized'}), 403
            
        return jsonify({
            'success': True,
            'user': {
                'id': user.id,
                'name': user.name,
                'email': user.email,
                'role': user.role,
                'status': user.status,
                'username': user.username,
                'permissions': user.get_all_permissions_matrix()
            }
        }), 200
    except Exception as e:
        return jsonify({'message': 'Failed to fetch user details', 'error': str(e)}), 500


@access_control_bp.route('/users', methods=['POST'])
@token_required
@role_required(['ADMIN', 'HR'])
def create_access_user():
    data = request.get_json()
    try:
        # Check if email exists
        if User.query.filter_by(email=data['email'], company_id=g.user.company_id).first():
            return jsonify({'message': 'Email already exists for this company'}), 400
            
        new_user = User(
            email=data['email'],
            username=data.get('username', data['email'].split('@')[0]),
            password=generate_password_hash(data['password']),
            role=data['role'],
            company_id=g.user.company_id,
            status=data.get('status', 'ACTIVE')
        )
        db.session.add(new_user)
        db.session.flush() # Get user ID
        
        # Add granular permissions
        permissions = data.get('permissions', [])
        if isinstance(permissions, dict):
            for module, actions in permissions.items():
                for action in actions:
                    perm_code = get_permission_code(module, action)
                    up = UserPermission(
                        user_id=new_user.id,
                        permission_code=perm_code,
                        granted_by=g.user.id
                    )
                    db.session.add(up)
        else:
            for perm_code in permissions:
                up = UserPermission(
                    user_id=new_user.id,
                    permission_code=perm_code,
                    granted_by=g.user.id
                )
                db.session.add(up)
            
        db.session.commit()
        return jsonify({'message': 'User created successfully', 'user_id': new_user.id}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': 'Failed to create user', 'error': str(e)}), 500

@access_control_bp.route('/users/<int:user_id>', methods=['PUT'])
@token_required
@role_required(['ADMIN', 'HR'])
def update_access_user(user_id):
    data = request.get_json()
    try:
        user = User.query.get_or_404(user_id)
        if user.company_id != g.user.company_id:
            return jsonify({'message': 'Unauthorized'}), 403
            
        if 'role' in data:
            user.role = data['role']
        if 'status' in data:
            user.status = data['status']
        if 'email' in data:
            user.email = data['email']
            
        # Update permissions
        if 'permissions' in data:
            # Delete old permissions
            UserPermission.query.filter_by(user_id=user.id).delete()
            
            permissions = data['permissions']
            if isinstance(permissions, dict):
                for module, actions in permissions.items():
                    for action in actions:
                        perm_code = get_permission_code(module, action)
                        up = UserPermission(
                            user_id=user.id,
                            permission_code=perm_code,
                            granted_by=g.user.id
                        )
                        db.session.add(up)
            else:
                for perm_code in permissions:
                    up = UserPermission(
                        user_id=user.id,
                        permission_code=perm_code,
                        granted_by=g.user.id
                    )
                    db.session.add(up)
                
        db.session.commit()
        return jsonify({'message': 'User updated successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': 'Failed to update user', 'error': str(e)}), 500

@access_control_bp.route('/users/<int:user_id>/status', methods=['PATCH'])
@token_required
@role_required(['ADMIN', 'HR'])
def toggle_user_status(user_id):
    data = request.get_json()
    try:
        user = User.query.get_or_404(user_id)
        if user.company_id != g.user.company_id:
            return jsonify({'message': 'Unauthorized'}), 403
            
        user.status = data.get('status', 'ACTIVE' if user.status == 'INACTIVE' else 'INACTIVE')
        db.session.commit()
        return jsonify({'message': 'Status updated', 'status': user.status}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': 'Failed to update status', 'error': str(e)}), 500

@access_control_bp.route('/users/<int:user_id>', methods=['DELETE'])
@token_required
@role_required(['ADMIN', 'HR'])
def delete_access_user(user_id):
    try:
        user = User.query.get_or_404(user_id)
        if user.company_id != g.user.company_id:
            return jsonify({'message': 'Unauthorized'}), 403
            
        # Optional: Delete permissions first if not using cascade
        UserPermission.query.filter_by(user_id=user.id).delete()
        db.session.delete(user)
        db.session.commit()
        return jsonify({'message': 'User deleted successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': 'Failed to delete user', 'error': str(e)}), 500

def seed_default_company_roles(company_id):
    """
    Seeds default roles (ADMIN, HR, MANAGER, EMPLOYEE) and their default permissions
    for a specific company.
    """
    from constants.permissions import ALL_PERMISSIONS
    
    default_roles = {
        'ADMIN': {
            'description': 'Full administrative control over company HR settings, users, and payroll.',
            'perms': ALL_PERMISSIONS
        },
        'HR': {
            'description': 'Manages employee onboarding, profiles, training, and attendance.',
            'perms': [
                'DASHBOARD_VIEW',
                'EMPLOYEES_VIEW', 'EMPLOYEES_CREATE', 'EMPLOYEES_EDIT', 'EMPLOYEES_DELETE', 'EMPLOYEES_EXPORT',
                'ATTENDANCE_VIEW', 'ATTENDANCE_CREATE', 'ATTENDANCE_EDIT', 'ATTENDANCE_EXPORT',
                'REQUESTS_VIEW', 'REQUESTS_CREATE', 'REQUESTS_EDIT', 'REQUESTS_EXPORT',
                'ONBOARDING_VIEW', 'ONBOARDING_CREATE', 'ONBOARDING_EDIT', 'ONBOARDING_DELETE',
                'DOCUMENTS_VIEW', 'DOCUMENTS_CREATE', 'DOCUMENTS_EDIT', 'DOCUMENTS_DELETE',
                'RECRUITMENT_VIEW', 'RECRUITMENT_CREATE', 'RECRUITMENT_EDIT', 'RECRUITMENT_DELETE'
            ]
        },
        'MANAGER': {
            'description': 'Oversees team requests, shift delegation, and department activities.',
            'perms': [
                'DASHBOARD_VIEW',
                'MY_TEAM_VIEW', 'MY_TEAM_CREATE', 'MY_TEAM_EDIT', 'MY_TEAM_EXPORT',
                'EMPLOYEES_VIEW',
                'ATTENDANCE_VIEW',
                'REQUESTS_VIEW', 'REQUESTS_EDIT'
            ]
        },
        'EMPLOYEE': {
            'description': 'Regular employee profile access, punch-in, leaves, and documents.',
            'perms': [
                'DASHBOARD_VIEW',
                'ATTENDANCE_VIEW', 'ATTENDANCE_CREATE',
                'REQUESTS_VIEW', 'REQUESTS_CREATE',
                'DOCUMENTS_VIEW'
            ]
        }
    }
    
    for role_name, config in default_roles.items():
        role = Role(
            name=role_name,
            description=config['description'],
            company_id=company_id
        )
        db.session.add(role)
        db.session.flush()
        
        for perm in config['perms']:
            rp = RolePermission(
                role_id=role.id,
                permission_code=perm
            )
            db.session.add(rp)
            
    db.session.commit()

@access_control_bp.route('/roles', methods=['GET'])
@token_required
@role_required(['ADMIN', 'HR'])
def get_roles():
    """
    Returns all roles for the company including their permission matrix.
    """
    try:
        roles = Role.query.filter_by(company_id=g.user.company_id).all()
        # Fallback and auto-seed if empty
        if not roles:
            seed_default_company_roles(g.user.company_id)
            roles = Role.query.filter_by(company_id=g.user.company_id).all()
            
        return jsonify({'success': True, 'roles': [r.to_dict() for r in roles]}), 200
    except Exception as e:
        return jsonify({'message': 'Failed to fetch roles', 'error': str(e)}), 500

@access_control_bp.route('/roles', methods=['POST'])
@token_required
@role_required(['ADMIN', 'HR'])
def create_role():
    data = request.get_json()
    try:
        # Check if role exists
        if Role.query.filter_by(name=data['name'], company_id=g.user.company_id).first():
            return jsonify({'message': 'Role already exists'}), 400
            
        new_role = Role(
            name=data['name'],
            description=data.get('description'),
            company_id=g.user.company_id
        )
        db.session.add(new_role)
        db.session.flush()
        
        # Save permissions (Matrix)
        permissions = data.get('permissions', [])
        for perm_code in permissions:
            rp = RolePermission(role_id=new_role.id, permission_code=perm_code)
            db.session.add(rp)
            
        # Log Action
        log_action(
            user_id=g.user.id,
            action="Created Role",
            module="Auth",
            target_entity="Role",
            entity_id=new_role.id,
            meta_data={'role_name': new_role.name}
        )
        
        db.session.commit()
        return jsonify({'message': 'Role created successfully', 'role_id': new_role.id}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': 'Failed to create role', 'error': str(e)}), 500

@access_control_bp.route('/roles/<int:role_id>', methods=['PUT'])
@token_required
@role_required(['ADMIN', 'HR'])
def update_role(role_id):
    data = request.get_json()
    try:
        role = Role.query.get_or_404(role_id)
        if role.company_id != g.user.company_id:
            return jsonify({'message': 'Unauthorized'}), 403
            
        if 'name' in data:
            role.name = data['name']
        if 'description' in data:
            role.description = data['description']
            
        if 'permissions' in data:
            # Delete old permissions
            RolePermission.query.filter_by(role_id=role.id).delete()
            # Add new ones
            for perm_code in data['permissions']:
                rp = RolePermission(role_id=role.id, permission_code=perm_code)
                db.session.add(rp)
                
        # Log Action
        log_action(
            user_id=g.user.id,
            action="Updated Role",
            module="Auth",
            target_entity="Role",
            entity_id=role.id,
            meta_data={'role_name': role.name}
        )
        
        db.session.commit()
        return jsonify({'message': 'Role updated successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': 'Failed to update role', 'error': str(e)}), 500

@access_control_bp.route('/roles/<int:role_id>', methods=['DELETE'])
@token_required
@role_required(['ADMIN', 'HR'])
def delete_role(role_id):
    try:
        role = Role.query.get_or_404(role_id)
        if role.company_id != g.user.company_id:
            return jsonify({'message': 'Unauthorized'}), 403
            
        # Log Action
        log_action(
            user_id=g.user.id,
            action="Deleted Role",
            module="Auth",
            target_entity="Role",
            entity_id=role.id,
            meta_data={'role_name': role.name}
        )
        
        db.session.delete(role)
        db.session.commit()
        return jsonify({'message': 'Role deleted successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': 'Failed to delete role', 'error': str(e)}), 500
