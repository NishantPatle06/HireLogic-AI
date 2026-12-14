import json
from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
import bcrypt
from models.user import User
from models.organization import Organization
from services.email_validation import is_valid_email

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    email = (data.get('email') or '').strip()
    password = data.get('password') or ''
    org_name = (data.get('organization_name') or '').strip()
    invite_code = (data.get('invite_code') or '').strip().upper()
    
    if not all([name, email, password]):
        return jsonify({"success": False, "message": "Name, email, and password are required"}), 400
    if not invite_code and not org_name:
        return jsonify({"success": False, "message": "Provide an organization name or an invite code"}), 400
        
    is_valid, email_result = is_valid_email(email)
    if not is_valid:
        return jsonify({"success": False, "message": email_result}), 400
    email = email_result
    
    if User.get_by_email(email):
        return jsonify({"success": False, "message": "Email already exists"}), 400
        
    # Multi-tenant workspace resolution:
    # - Join existing workspace if invite_code is provided (RECRUITER)
    # - Create a new isolated workspace otherwise (ADMIN)
    if invite_code:
        existing_org = Organization.get_by_invite_code(invite_code)
        if not existing_org:
            return jsonify({"success": False, "message": "Invalid organization invite code"}), 404
        org_id = str(existing_org['_id'])
        org_display_name = existing_org['name']
        org_invite_code = existing_org.get('invite_code', invite_code)
        role = 'RECRUITER'
    else:
        if Organization.get_by_name(org_name):
            return jsonify({"success": False, "message": "Organization already exists. Ask your admin for an invite code to join."}), 409
        org_id = Organization.create(name=org_name)
        created_org = Organization.get_by_id(org_id)
        org_display_name = created_org['name']
        org_invite_code = created_org.get('invite_code', '')
        role = 'ADMIN'
    
    # Hash password
    salt = bcrypt.gensalt()
    password_hash = bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')
    
    # Create User
    user_id = User.create(
        name=name,
        email=email,
        password_hash=password_hash,
        role=role,
        organization_id=org_id
    )
    
    # Generate token
    token = create_access_token(identity=json.dumps({'user_id': user_id, 'org_id': org_id, 'role': role}))
    
    return jsonify({
        "success": True,
        "token": token,
        "user": {
            "id": user_id,
            "name": name,
            "email": email,
            "role": role,
            "organization_id": org_id,
            "organization_name": org_display_name,
            "invite_code": org_invite_code
        }
    }), 201

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    
    user = User.get_by_email(email)
    if not user:
        return jsonify({"success": False, "message": "Invalid credentials"}), 401
        
    if not bcrypt.checkpw(password.encode('utf-8'), user['password'].encode('utf-8')):
        return jsonify({"success": False, "message": "Invalid credentials"}), 401
        
    org_id = str(user['organization_id'])
    org = Organization.get_by_id(org_id)
    user_id = str(user['_id'])
    role = user['role']
    
    token = create_access_token(identity=json.dumps({'user_id': user_id, 'org_id': org_id, 'role': role}))
    
    return jsonify({
        "success": True,
        "token": token,
        "user": {
            "id": user_id,
            "name": user['name'],
            "email": user['email'],
            "role": role,
            "organization_id": org_id,
            "organization_name": org['name'] if org else '',
            "invite_code": org.get('invite_code', '') if org else ''
        }
    }), 200

@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def get_me():
    identity = json.loads(get_jwt_identity())
    user = User.get_by_id(identity['user_id'])
    if not user:
        return jsonify({"success": False, "message": "User not found"}), 404
    org = Organization.get_by_id(str(user['organization_id']))
        
    return jsonify({
        "success": True,
        "data": {
            "id": str(user['_id']),
            "name": user['name'],
            "email": user['email'],
            "role": user['role'],
            "organization_id": str(user['organization_id']),
            "organization_name": org['name'] if org else '',
            "invite_code": org.get('invite_code', '') if org else ''
        }
    }), 200
