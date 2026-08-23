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
    data = request.get_json()
    name = data.get('name')
    email = data.get('email')
    password = data.get('password')
    org_name = data.get('organization_name')
    
    if not all([name, email, password, org_name]):
        return jsonify({"success": False, "message": "Missing required fields"}), 400
        
    is_valid, email_result = is_valid_email(email)
    if not is_valid:
        return jsonify({"success": False, "message": email_result}), 400
    email = email_result
    
    if User.get_by_email(email):
        return jsonify({"success": False, "message": "Email already exists"}), 400
        
    # Single-Tenant Logic
    existing_org = Organization.get_first()
    if existing_org:
        org_id = str(existing_org['_id'])
        role = 'RECRUITER'
    else:
        org_id = Organization.create(name=org_name)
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
            "organization_id": org_id
        }
    }), 201

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')
    
    user = User.get_by_email(email)
    if not user:
        return jsonify({"success": False, "message": "Invalid credentials"}), 401
        
    if not bcrypt.checkpw(password.encode('utf-8'), user['password'].encode('utf-8')):
        return jsonify({"success": False, "message": "Invalid credentials"}), 401
        
    org_id = str(user['organization_id'])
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
            "organization_id": org_id
        }
    }), 200

@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def get_me():
    identity = json.loads(get_jwt_identity())
    user = User.get_by_id(identity['user_id'])
    if not user:
        return jsonify({"success": False, "message": "User not found"}), 404
        
    return jsonify({
        "success": True,
        "data": {
            "id": str(user['_id']),
            "name": user['name'],
            "email": user['email'],
            "role": user['role'],
            "organization_id": str(user['organization_id'])
        }
    }), 200
