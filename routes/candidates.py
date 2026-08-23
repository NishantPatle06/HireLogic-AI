import json
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models.candidate import Candidate
from models.job import Job
from models.application import Application
from models.activity import Activity
from services.matching_service import calculate_match_scores
from services.ai_service import generate_match_explanation

candidates_bp = Blueprint('candidates', __name__)

@candidates_bp.route('/', methods=['GET'])
@jwt_required()
def get_candidates():
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    candidates = Candidate.get_by_org(org_id)
    
    for c in candidates:
        c['_id'] = str(c['_id'])
        c['organization_id'] = str(c['organization_id'])
        if 'uploaded_by' in c and c['uploaded_by']: c['uploaded_by'] = str(c['uploaded_by'])
        if c.get('resume_processing_id'): c['resume_processing_id'] = str(c['resume_processing_id'])
        
    return jsonify({"success": True, "data": candidates}), 200

@candidates_bp.route('/<candidate_id>', methods=['GET'])
@jwt_required()
def get_candidate(candidate_id):
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    candidate = Candidate.get_by_id(candidate_id, org_id)
    
    if not candidate:
        return jsonify({"success": False, "message": "Candidate not found"}), 404
        
    candidate['_id'] = str(candidate['_id'])
    candidate['organization_id'] = str(candidate['organization_id'])
    if 'uploaded_by' in candidate and candidate['uploaded_by']: candidate['uploaded_by'] = str(candidate['uploaded_by'])
    if candidate.get('resume_processing_id'): candidate['resume_processing_id'] = str(candidate['resume_processing_id'])
    
    return jsonify({"success": True, "data": candidate}), 200

@candidates_bp.route('/<candidate_id>/match/<job_id>', methods=['POST'])
@jwt_required()
def match_candidate_to_job(candidate_id, job_id):
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    user_id = identity['user_id']
    
    candidate = Candidate.get_by_id(candidate_id, org_id)
    job = Job.get_by_id(job_id, org_id)
    
    if not candidate or not job:
        return jsonify({"success": False, "message": "Candidate or Job not found"}), 404
        
    scores = calculate_match_scores(
        job.get('required_skills', []),
        candidate.get('skills', []),
        job.get('min_experience_months', 0),
        candidate.get('total_experience_months', 0)
    )
    
    try:
        explanation = generate_match_explanation(
            job['title'],
            job.get('required_skills', []),
            candidate.get('skills', []),
            job.get('min_experience_months', 0),
            candidate.get('total_experience_months', 0),
            scores
        )
    except Exception as e:
        error_msg = str(e)
        if "429" in error_msg or "quota" in error_msg.lower():
            explanation = "AI explanation unavailable (API Rate Limit Exceeded)."
        else:
            explanation = "AI explanation unavailable."
        
    scores['ai_explanation'] = explanation
    scores['status'] = 'APPLIED'
    
    app_id = Application.create_or_update(candidate_id, job_id, org_id, scores)
    
    Activity.log(org_id, user_id, "Candidate Matched", f"Candidate {candidate['name']} matched with job {job['title']} (Score: {scores['match_score']}%).")
    
    return jsonify({"success": True, "application_id": app_id, "scores": scores}), 200

from utils.auth import role_required

@candidates_bp.route('/<candidate_id>', methods=['DELETE'])
@jwt_required()
@role_required('ADMIN')
def delete_candidate(candidate_id):
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    user_id = identity['user_id']
    
    candidate = Candidate.get_by_id(candidate_id, org_id)
    if not candidate:
        return jsonify({"success": False, "message": "Candidate not found"}), 404
        
    deleted = Candidate.delete(candidate_id, org_id)
    if deleted:
        Activity.log(org_id, user_id, "Candidate Deleted", f"Candidate {candidate.get('name', 'Unknown')} deleted.")
        return jsonify({"success": True, "message": "Candidate deleted successfully"}), 200
    else:
        return jsonify({"success": False, "message": "Failed to delete candidate"}), 500
