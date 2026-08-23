import json
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from database import db
from bson import ObjectId

analytics_bp = Blueprint('analytics', __name__)

@analytics_bp.route('/', methods=['GET'])
@jwt_required()
def get_dashboard_stats():
    identity = json.loads(get_jwt_identity())
    org_id = ObjectId(identity['org_id'])
    
    active_jobs = db['jobs'].count_documents({'organization_id': org_id, 'status': 'OPEN'})
    total_candidates = db['candidates'].count_documents({'organization_id': org_id})
    
    pipeline = list(db['applications'].aggregate([
        {'$match': {'organization_id': org_id}},
        {'$group': {'_id': '$status', 'count': {'$sum': 1}}}
    ]))
    
    status_counts = {
        'APPLIED': 0, 'SCREENING': 0, 'SHORTLISTED': 0,
        'INTERVIEW': 0, 'SELECTED': 0, 'REJECTED': 0
    }
    for p in pipeline:
        if p['_id'] in status_counts:
            status_counts[p['_id']] = p['count']
            
    recent_activities = list(db['activities'].find({'organization_id': org_id}).sort('created_at', -1).limit(5))
    for a in recent_activities:
        a['_id'] = str(a['_id'])
        a['organization_id'] = str(a['organization_id'])
        a['user_id'] = str(a['user_id']) if a.get('user_id') else None
        
    return jsonify({
        "success": True,
        "data": {
            "active_jobs": active_jobs,
            "total_candidates": total_candidates,
            "total_applications": sum(status_counts.values()),
            "pipeline": status_counts,
            "recent_activities": recent_activities
        }
    }), 200
