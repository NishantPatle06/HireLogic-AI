from functools import wraps
from flask import jsonify
from flask_jwt_extended import get_jwt_identity
import json

def role_required(required_role):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            identity_str = get_jwt_identity()
            if not identity_str:
                return jsonify({"success": False, "message": "Missing authentication"}), 401
                
            try:
                identity = json.loads(identity_str)
                user_role = identity.get('role', 'RECRUITER')
                
                # Currently simple hierarchy: ADMIN can do anything
                if required_role == 'ADMIN' and user_role != 'ADMIN':
                    return jsonify({"success": False, "message": "Admin privileges required"}), 403
                    
            except json.JSONDecodeError:
                return jsonify({"success": False, "message": "Invalid token format"}), 401
                
            return fn(*args, **kwargs)
        return wrapper
    return decorator
