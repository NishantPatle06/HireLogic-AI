import json
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models.application import Application
from models.activity import Activity
from database import db
from bson import ObjectId

applications_bp = Blueprint('applications', __name__)

@applications_bp.route('/job/<job_id>', methods=['GET'])
@jwt_required()
def get_job_applications(job_id):
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    apps = Application.get_by_job(job_id, org_id)
    
    for app in apps:
        app['_id'] = str(app['_id'])
        app['candidate_id'] = str(app['candidate_id'])
        app['job_id'] = str(app['job_id'])
        app['organization_id'] = str(app['organization_id'])
        
        cand = db['candidates'].find_one({'_id': ObjectId(app['candidate_id'])})
        if cand:
            app['candidate_name'] = cand.get('name')
            app['candidate_email'] = cand.get('email')
            
    return jsonify({"success": True, "data": apps}), 200

@applications_bp.route('/<app_id>/status', methods=['PATCH'])
@jwt_required()
def update_app_status(app_id):
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    user_id = identity['user_id']
    
    data = request.get_json()
    status = data.get('status')
    valid_statuses = ['APPLIED', 'SCREENING', 'SHORTLISTED', 'INTERVIEW', 'SELECTED', 'REJECTED']
    if status not in valid_statuses:
        return jsonify({"success": False, "message": "Invalid status"}), 400
        
    Application.update_status(app_id, org_id, status)
    
    import threading

    cand_name = "A candidate"
    try:
        app = db['applications'].find_one({'_id': ObjectId(app_id)})
        cand = db['candidates'].find_one({'_id': ObjectId(app['candidate_id'])})
        job = db['jobs'].find_one({'_id': ObjectId(app['job_id'])})
        
        if cand and job:
            cand_name = cand.get('name', cand_name)
            from services.email_service import send_status_email
            # Run in a background thread so it doesn't freeze the UI while SMTP connects
            email_thread = threading.Thread(
                target=send_status_email,
                args=(cand.get('email'), cand.get('name'), status, job.get('title'))
            )
            email_thread.start()
    except Exception as e:
        print(f"Failed to trigger email thread: {e}")
    
    Activity.log(org_id, user_id, "Pipeline Updated", f"{cand_name}'s application status was updated to {status}.")
    
    return jsonify({"success": True, "message": "Status updated successfully"}), 200
