import json
import threading
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models.application import Application
from models.activity import Activity
from models.job import Job
from services.ai_service import generate_handoff_summary
from config import Config
from database import db
from bson import ObjectId

applications_bp = Blueprint('applications', __name__)

ACTIVE_PIPELINE_STAGES = {'APPLIED', 'SCREENING', 'SHORTLISTED', 'INTERVIEW'}
VALID_STATUSES = ['APPLIED', 'SCREENING', 'SHORTLISTED', 'INTERVIEW', 'SELECTED', 'REJECTED']


def _ensure_utc(dt):
    if not dt:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def compute_stage_sla(app, sla_hours, now=None):
    now = now or datetime.now(timezone.utc)
    entered = _ensure_utc(app.get('stage_entered_at') or app.get('updated_at') or app.get('created_at'))
    if not entered:
        return 0.0, False
    hours = round((now - entered).total_seconds() / 3600.0, 1)
    is_stalled = app.get('status') in ACTIVE_PIPELINE_STAGES and hours >= sla_hours
    return hours, is_stalled


def _serialize_history(history):
    serialized = []
    for item in history or []:
        entry = dict(item)
        if entry.get('changed_at'):
            entry['changed_at'] = _ensure_utc(entry['changed_at']).isoformat()
        serialized.append(entry)
    return serialized


@applications_bp.route('/job/<job_id>', methods=['GET'])
@jwt_required()
def get_job_applications(job_id):
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    job = Job.get_by_id(job_id, org_id)
    sla_hours = (job.get('target_sla_hours') if job else None) or Config.DEFAULT_SLA_HOURS

    apps = Application.get_by_job(job_id, org_id)
    now = datetime.now(timezone.utc)

    for app in apps:
        app['_id'] = str(app['_id'])
        app['candidate_id'] = str(app['candidate_id'])
        app['job_id'] = str(app['job_id'])
        app['organization_id'] = str(app['organization_id'])

        hours_in_stage, is_stalled = compute_stage_sla(app, sla_hours, now=now)
        app['hours_in_stage'] = hours_in_stage
        app['is_stalled'] = is_stalled
        app['target_sla_hours'] = sla_hours
        app['stage_history'] = _serialize_history(app.get('stage_history'))

        for dt_field in ('stage_entered_at', 'created_at', 'updated_at'):
            if app.get(dt_field):
                app[dt_field] = _ensure_utc(app[dt_field]).isoformat()

        cand = db['candidates'].find_one({'_id': ObjectId(app['candidate_id'])})
        if cand:
            app['candidate_name'] = cand.get('name')
            app['candidate_email'] = cand.get('email')
            app['candidate_phone'] = cand.get('phone', '')
            app['candidate_experience_months'] = cand.get('total_experience_months', 0)
            app['candidate_skills'] = cand.get('skills', [])
            app['candidate_summary'] = cand.get('summary', '')

    return jsonify({
        "success": True,
        "job": {
            "_id": str(job['_id']),
            "title": job.get('title', ''),
            "client_name": job.get('client_name', 'Internal'),
            "target_sla_hours": sla_hours,
            "role_rubric": job.get('role_rubric'),
        } if job else None,
        "data": apps,
    }), 200


@applications_bp.route('/<app_id>/status', methods=['PATCH'])
@jwt_required()
def update_app_status(app_id):
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    user_id = identity['user_id']

    data = request.get_json() or {}
    status = data.get('status')
    rejection_reason = data.get('rejection_reason')
    if status not in VALID_STATUSES:
        return jsonify({"success": False, "message": "Invalid status"}), 400

    app_doc = Application.get_by_id(app_id, org_id)
    if not app_doc:
        return jsonify({"success": False, "message": "Application not found"}), 404

    Application.update_status(
        app_id,
        org_id,
        status,
        changed_by=user_id,
        rejection_reason=rejection_reason,
    )

    cand_name = "A candidate"
    try:
        cand = db['candidates'].find_one({'_id': ObjectId(app_doc['candidate_id'])})
        job = db['jobs'].find_one({'_id': ObjectId(app_doc['job_id'])})

        if cand and job:
            cand_name = cand.get('name', cand_name)
            from services.email_service import send_status_email
            # Run in a background thread so it doesn't freeze the UI while SMTP connects
            email_thread = threading.Thread(
                target=send_status_email,
                args=(cand.get('email'), cand.get('name'), status, job.get('title')),
            )
            email_thread.start()
    except Exception as e:
        print(f"Failed to trigger email thread: {e}")

    Activity.log(org_id, user_id, "Pipeline Updated", f"{cand_name}'s application status was updated to {status}.")

    return jsonify({"success": True, "message": "Status updated successfully"}), 200


def _clamp_rating(val, default=3):
    try:
        num = int(val)
        return max(1, min(5, num))
    except (TypeError, ValueError):
        return default


@applications_bp.route('/<app_id>/scorecard', methods=['PATCH'])
@jwt_required()
def save_scorecard(app_id):
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    user_id = identity['user_id']

    app_doc = Application.get_by_id(app_id, org_id)
    if not app_doc:
        return jsonify({"success": False, "message": "Application not found"}), 404

    data = request.get_json() or {}
    tech = _clamp_rating(data.get('technical_fit'))
    comm = _clamp_rating(data.get('communication_fit'))
    agency = _clamp_rating(data.get('agency_fit'))
    overall_rating = round((tech + comm + agency) / 3.0, 2)

    scorecard = {
        'technical_fit': tech,
        'communication_fit': comm,
        'agency_fit': agency,
        'overall_rating': overall_rating,
        'current_ctc': str(data.get('current_ctc') or '').strip(),
        'expected_ctc': str(data.get('expected_ctc') or '').strip(),
        'notice_period_days': str(data.get('notice_period_days') or '').strip(),
        'recommendation': str(data.get('recommendation') or 'YES').strip().upper(),
        'call_notes': str(data.get('call_notes') or '').strip(),
        'evaluated_by': user_id,
        'evaluated_at': datetime.now(timezone.utc).isoformat(),
    }

    rejection_reason = data.get('rejection_reason')
    Application.update_scorecard(app_id, org_id, scorecard, rejection_reason=rejection_reason)

    cand = db['candidates'].find_one({'_id': ObjectId(app_doc['candidate_id'])})
    cand_name = cand.get('name', 'Candidate') if cand else 'Candidate'
    Activity.log(
        org_id,
        user_id,
        "Screening Scorecard Saved",
        f"Saved call scorecard ({overall_rating}/5, {scorecard['recommendation']}) for {cand_name}.",
    )

    return jsonify({"success": True, "data": scorecard}), 200


@applications_bp.route('/<app_id>/handoff', methods=['POST'])
@jwt_required()
def generate_handoff(app_id):
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    user_id = identity['user_id']

    app_doc = Application.get_by_id(app_id, org_id)
    if not app_doc:
        return jsonify({"success": False, "message": "Application not found"}), 404

    cand = db['candidates'].find_one({'_id': ObjectId(app_doc['candidate_id'])}) or {}
    job = db['jobs'].find_one({'_id': ObjectId(app_doc['job_id'])}) or {}
    scorecard = app_doc.get('scorecard') or {
        'technical_fit': 3,
        'communication_fit': 3,
        'agency_fit': 3,
        'overall_rating': 3.0,
        'recommendation': 'HOLD',
        'call_notes': '',
    }

    summary, source = generate_handoff_summary(job, cand, app_doc, scorecard)
    Application.update_handoff_summary(app_id, org_id, summary)

    Activity.log(
        org_id,
        user_id,
        "AM Handoff Generated",
        f"Generated Account Manager handoff brief for {cand.get('name', 'Candidate')} ({source}).",
    )

    return jsonify({"success": True, "source": source, "summary": summary}), 200
