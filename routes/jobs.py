import json
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models.job import Job
from models.activity import Activity

jobs_bp = Blueprint('jobs', __name__)

@jobs_bp.route('/', methods=['GET'])
@jwt_required()
def get_jobs():
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    jobs = Job.get_by_org(org_id)
    for job in jobs:
        job['_id'] = str(job['_id'])
        job['organization_id'] = str(job['organization_id'])
        job['created_by'] = str(job['created_by'])
    return jsonify({"success": True, "data": jobs}), 200

@jobs_bp.route('/', methods=['POST'])
@jwt_required()
def create_job():
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    user_id = identity['user_id']
    
    data = request.get_json()
    title = data.get('title')
    description = data.get('description')
    required_skills = data.get('required_skills', [])
    min_experience_months = data.get('min_experience_months', 0)
    employment_type = data.get('employment_type', 'Full-time')
    location = data.get('location', 'Remote')
    
    if not title:
        return jsonify({"success": False, "message": "Title is required"}), 400
        
    job_id = Job.create(
        title=title,
        description=description,
        required_skills=required_skills,
        min_experience_months=min_experience_months,
        employment_type=employment_type,
        location=location,
        organization_id=org_id,
        created_by=user_id
    )
    
    Activity.log(org_id, user_id, "Job Created", f"Job '{title}' was created.")
    
    return jsonify({"success": True, "job_id": job_id}), 201

@jobs_bp.route('/<job_id>', methods=['GET'])
@jwt_required()
def get_job(job_id):
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    job = Job.get_by_id(job_id, org_id)
    
    if not job:
        return jsonify({"success": False, "message": "Job not found"}), 404
        
    job['_id'] = str(job['_id'])
    job['organization_id'] = str(job['organization_id'])
    job['created_by'] = str(job['created_by'])
    
    return jsonify({"success": True, "data": job}), 200

@jobs_bp.route('/<job_id>/status', methods=['PATCH'])
@jwt_required()
def update_job_status(job_id):
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    user_id = identity['user_id']
    
    data = request.get_json()
    status = data.get('status')
    if status not in ['DRAFT', 'OPEN', 'CLOSED']:
        return jsonify({"success": False, "message": "Invalid status"}), 400
        
    job = Job.get_by_id(job_id, org_id)
    if not job:
        return jsonify({"success": False, "message": "Job not found"}), 404
        
    Job.update_status(job_id, org_id, status)
    
    Activity.log(org_id, user_id, "Job Status Updated", f"Job '{job['title']}' status changed to {status}.")
    
    return jsonify({"success": True, "message": "Status updated successfully"}), 200

from utils.auth import role_required
@jobs_bp.route('/<job_id>', methods=['DELETE'])
@jwt_required()
@role_required('ADMIN')
def delete_job(job_id):
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    user_id = identity['user_id']
    
    job = Job.get_by_id(job_id, org_id)
    if not job:
        return jsonify({"success": False, "message": "Job not found"}), 404
        
    Job.collection.delete_one({'_id': job['_id']})
    
    Activity.log(org_id, user_id, "Job Deleted", f"Job '{job['title']}' was deleted.")
    
    return jsonify({"success": True, "message": "Job deleted successfully"}), 200
