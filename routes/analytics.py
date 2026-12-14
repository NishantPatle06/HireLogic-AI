import json
from collections import Counter
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from config import Config
from database import db
from bson import ObjectId

analytics_bp = Blueprint('analytics', __name__)

STAGE_ORDER = ['APPLIED', 'SCREENING', 'SHORTLISTED', 'INTERVIEW', 'SELECTED']
ACTIVE_STAGES = {'APPLIED', 'SCREENING', 'SHORTLISTED', 'INTERVIEW'}


def _ensure_utc(dt):
    if not dt:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def compute_operational_metrics(jobs, applications, candidates_by_id, now=None):
    """Compute funnel conversions, SLA breaches, skill gaps, and client portfolio metrics."""
    now = now or datetime.now(timezone.utc)
    jobs_by_id = {str(j['_id']): j for j in jobs}

    status_counts = {
        'APPLIED': 0,
        'SCREENING': 0,
        'SHORTLISTED': 0,
        'INTERVIEW': 0,
        'SELECTED': 0,
        'REJECTED': 0,
    }
    reached_counts = {stage: 0 for stage in STAGE_ORDER}

    stalled_applications = []
    missing_skill_counter = Counter()
    match_scores = []
    call_scores = []
    client_stats = {}

    for job in jobs:
        c_name = job.get('client_name') or 'Internal'
        entry = client_stats.setdefault(c_name, {
            'client_name': c_name,
            'open_jobs': 0,
            'total_applications': 0,
            'selected': 0,
            'stalled': 0,
        })
        if job.get('status') == 'OPEN':
            entry['open_jobs'] += 1

    for app in applications:
        status = app.get('status', 'APPLIED')
        if status in status_counts:
            status_counts[status] += 1

        job = jobs_by_id.get(str(app.get('job_id')))
        client_name = (job.get('client_name') if job else None) or 'Internal'
        c_entry = client_stats.setdefault(client_name, {
            'client_name': client_name,
            'open_jobs': 0,
            'total_applications': 0,
            'selected': 0,
            'stalled': 0,
        })
        c_entry['total_applications'] += 1
        if status == 'SELECTED':
            c_entry['selected'] += 1

        # Determine furthest stage reached via stage_history or current stage rank
        history_stages = {h.get('status') for h in (app.get('stage_history') or []) if h.get('status')}
        if not history_stages:
            history_stages = {status}

        max_rank = 0
        for st in history_stages:
            if st in STAGE_ORDER:
                max_rank = max(max_rank, STAGE_ORDER.index(st))
        for idx in range(max_rank + 1):
            reached_counts[STAGE_ORDER[idx]] += 1

        if app.get('match_score') is not None:
            match_scores.append(float(app['match_score']))

        scorecard = app.get('scorecard') or {}
        if scorecard.get('overall_rating') is not None:
            call_scores.append(float(scorecard['overall_rating']))

        for ms in app.get('missing_skills') or []:
            if ms:
                missing_skill_counter[ms.strip().lower()] += 1

        sla_hours = (job.get('target_sla_hours') if job else None) or Config.DEFAULT_SLA_HOURS
        entered = _ensure_utc(app.get('stage_entered_at') or app.get('updated_at') or app.get('created_at'))
        if status in ACTIVE_STAGES and entered:
            hours_in_stage = round((now - entered).total_seconds() / 3600.0, 1)
            if hours_in_stage >= sla_hours:
                c_entry['stalled'] += 1
                cand = candidates_by_id.get(str(app.get('candidate_id'))) or {}
                stalled_applications.append({
                    'application_id': str(app.get('_id', '')),
                    'candidate_name': cand.get('name', 'Unknown'),
                    'job_title': job.get('title', 'Unknown') if job else 'Unknown',
                    'client_name': client_name,
                    'status': status,
                    'hours_in_stage': hours_in_stage,
                    'sla_hours': sla_hours,
                })

    stalled_applications.sort(key=lambda x: x['hours_in_stage'], reverse=True)
    total_apps = len(applications)

    def _pct(num, den):
        return round((num / den) * 100.0, 1) if den > 0 else 0.0

    conversion_funnel = {
        'reached': reached_counts,
        'applied_to_screening': _pct(reached_counts['SCREENING'], reached_counts['APPLIED']),
        'screening_to_shortlisted': _pct(reached_counts['SHORTLISTED'], reached_counts['SCREENING']),
        'shortlisted_to_interview': _pct(reached_counts['INTERVIEW'], reached_counts['SHORTLISTED']),
        'interview_to_selected': _pct(reached_counts['SELECTED'], reached_counts['INTERVIEW']),
        'overall_hire_rate': _pct(reached_counts['SELECTED'], total_apps),
    }

    top_missing_skills = [
        {
            'skill': skill,
            'count': count,
            'percentage': _pct(count, total_apps),
        }
        for skill, count in missing_skill_counter.most_common(8)
    ]

    client_portfolio = sorted(
        client_stats.values(),
        key=lambda c: (c['total_applications'], c['open_jobs']),
        reverse=True,
    )

    return {
        'active_jobs': sum(1 for j in jobs if j.get('status') == 'OPEN'),
        'total_applications': total_apps,
        'stalled_count': len(stalled_applications),
        'avg_match_score': round(sum(match_scores) / len(match_scores), 1) if match_scores else 0.0,
        'avg_call_score': round(sum(call_scores) / len(call_scores), 2) if call_scores else 0.0,
        'pipeline': status_counts,
        'conversion_funnel': conversion_funnel,
        'stalled_applications': stalled_applications[:10],
        'top_missing_skills': top_missing_skills,
        'client_portfolio': client_portfolio,
    }


@analytics_bp.route('/', methods=['GET'])
@jwt_required()
def get_dashboard_stats():
    identity = json.loads(get_jwt_identity())
    org_id = ObjectId(identity['org_id'])
    client_filter = request.args.get('client_name') or None

    all_jobs = list(db['jobs'].find({'organization_id': org_id}))
    clients = sorted({j.get('client_name') or 'Internal' for j in all_jobs})

    jobs = [j for j in all_jobs if not client_filter or (j.get('client_name') or 'Internal') == client_filter]
    job_ids = [j['_id'] for j in jobs]

    app_query = {'organization_id': org_id}
    if client_filter:
        app_query['job_id'] = {'$in': job_ids}
    applications = list(db['applications'].find(app_query))

    candidates = list(db['candidates'].find({'organization_id': org_id}))
    candidates_by_id = {str(c['_id']): c for c in candidates}

    metrics = compute_operational_metrics(jobs, applications, candidates_by_id)
    metrics['total_candidates'] = len(candidates)
    metrics['clients'] = clients

    recent_activities = list(db['activities'].find({'organization_id': org_id}).sort('created_at', -1).limit(8))
    for a in recent_activities:
        a['_id'] = str(a['_id'])
        a['organization_id'] = str(a['organization_id'])
        a['user_id'] = str(a['user_id']) if a.get('user_id') else None
    metrics['recent_activities'] = recent_activities

    return jsonify({"success": True, "data": metrics}), 200
