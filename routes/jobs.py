import json
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models.job import Job
from models.candidate import Candidate
from models.application import Application
from models.activity import Activity
from services.matching_service import calculate_match_scores
from services.ai_service import (
    generate_role_rubric,
    generate_match_explanation,
    build_fallback_match_explanation,
)
from utils.auth import role_required

jobs_bp = Blueprint('jobs', __name__)


def _serialize_job(job):
    job['_id'] = str(job['_id'])
    job['organization_id'] = str(job['organization_id'])
    job['created_by'] = str(job['created_by'])
    return job


@jobs_bp.route('/', methods=['GET'])
@jwt_required()
def get_jobs():
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    client_name = request.args.get('client_name') or None
    jobs = [_serialize_job(job) for job in Job.get_by_org(org_id, client_name=client_name)]
    return jsonify({"success": True, "data": jobs}), 200


@jobs_bp.route('/', methods=['POST'])
@jwt_required()
def create_job():
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    user_id = identity['user_id']

    data = request.get_json() or {}
    title = (data.get('title') or '').strip()
    description = data.get('description') or ''
    required_skills = [s.strip() for s in data.get('required_skills', []) if s and s.strip()]
    min_experience_months = int(data.get('min_experience_months') or 0)
    employment_type = data.get('employment_type', 'Full-time')
    location = data.get('location', 'Remote')
    client_name = data.get('client_name', 'Internal')
    owner_name = data.get('owner_name', '')
    target_sla_hours = data.get('target_sla_hours', 48)
    required_education = data.get('required_education', '')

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
        created_by=user_id,
        client_name=client_name,
        owner_name=owner_name,
        target_sla_hours=target_sla_hours,
        required_education=required_education,
    )

    Activity.log(org_id, user_id, "Job Created", f"Job '{title}' for {client_name or 'Internal'} was created.")

    return jsonify({"success": True, "job_id": job_id}), 201


@jobs_bp.route('/<job_id>', methods=['GET'])
@jwt_required()
def get_job(job_id):
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    job = Job.get_by_id(job_id, org_id)

    if not job:
        return jsonify({"success": False, "message": "Job not found"}), 404

    return jsonify({"success": True, "data": _serialize_job(job)}), 200


@jobs_bp.route('/<job_id>/status', methods=['PATCH'])
@jwt_required()
def update_job_status(job_id):
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    user_id = identity['user_id']

    data = request.get_json() or {}
    status = data.get('status')
    if status not in ['DRAFT', 'OPEN', 'CLOSED']:
        return jsonify({"success": False, "message": "Invalid status"}), 400

    job = Job.get_by_id(job_id, org_id)
    if not job:
        return jsonify({"success": False, "message": "Job not found"}), 404

    Job.update_status(job_id, org_id, status)

    Activity.log(org_id, user_id, "Job Status Updated", f"Job '{job['title']}' status changed to {status}.")

    return jsonify({"success": True, "message": "Status updated successfully"}), 200


@jobs_bp.route('/<job_id>/rubric', methods=['POST'])
@jwt_required()
def generate_or_save_rubric(job_id):
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    user_id = identity['user_id']

    job = Job.get_by_id(job_id, org_id)
    if not job:
        return jsonify({"success": False, "message": "Job not found"}), 404

    data = request.get_json(silent=True) or {}
    if data.get('role_rubric'):
        rubric = data['role_rubric']
        source = 'custom'
    else:
        rubric, source = generate_role_rubric(
            title=job.get('title', ''),
            description=job.get('description', ''),
            required_skills=job.get('required_skills', []),
            min_experience_months=job.get('min_experience_months', 0),
            client_name=job.get('client_name', 'Internal'),
        )

    Job.update_rubric(job_id, org_id, rubric)
    Activity.log(org_id, user_id, "Role Rubric Updated", f"Screening rubric updated for '{job['title']}' ({source}).")

    return jsonify({"success": True, "source": source, "data": rubric}), 200


@jobs_bp.route('/<job_id>/match-all', methods=['POST'])
@jwt_required()
def batch_match_candidates(job_id):
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    user_id = identity['user_id']

    job = Job.get_by_id(job_id, org_id)
    if not job:
        return jsonify({"success": False, "message": "Job not found"}), 404

    data = request.get_json(silent=True) or {}
    with_ai_top_n = int(data.get('with_ai_top_n') or 0)

    candidates = Candidate.get_by_org(org_id)
    ranked = []

    for cand in candidates:
        scores = calculate_match_scores(
            job.get('required_skills', []),
            cand.get('skills', []),
            job.get('min_experience_months', 0),
            cand.get('total_experience_months', 0),
            job_required_education=job.get('required_education', ''),
            candidate_education=cand.get('education', []),
        )
        ranked.append((cand, scores))

    ranked.sort(key=lambda item: item[1]['match_score'], reverse=True)

    results = []
    for idx, (cand, scores) in enumerate(ranked):
        if with_ai_top_n > 0 and idx < with_ai_top_n:
            try:
                explanation = generate_match_explanation(
                    job['title'],
                    job.get('required_skills', []),
                    cand.get('skills', []),
                    job.get('min_experience_months', 0),
                    cand.get('total_experience_months', 0),
                    scores,
                )
            except Exception:
                explanation = build_fallback_match_explanation(job['title'], scores)
        else:
            explanation = build_fallback_match_explanation(job['title'], scores)

        scores['ai_explanation'] = explanation
        scores['status'] = 'APPLIED'
        app_id = Application.create_or_update(str(cand['_id']), job_id, org_id, scores)

        results.append({
            "application_id": app_id,
            "candidate_id": str(cand['_id']),
            "candidate_name": cand.get('name', 'Unknown'),
            "candidate_email": cand.get('email', ''),
            "experience_months": cand.get('total_experience_months', 0),
            **scores,
        })

    Activity.log(
        org_id,
        user_id,
        "Batch Match Run",
        f"Ranked {len(results)} candidates against '{job['title']}' ({job.get('client_name', 'Internal')}).",
    )

    return jsonify({"success": True, "count": len(results), "data": results}), 200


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

    Application.collection.delete_many({'job_id': job['_id'], 'organization_id': job['organization_id']})
    Job.collection.delete_one({'_id': job['_id']})

    Activity.log(org_id, user_id, "Job Deleted", f"Job '{job['title']}' was deleted.")

    return jsonify({"success": True, "message": "Job deleted successfully"}), 200
