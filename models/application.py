from database import db
from datetime import datetime, timezone
from bson import ObjectId

class Application:
    collection = db['applications']

    @classmethod
    def create_or_update(cls, candidate_id, job_id, organization_id, scores_data):
        doc = {
            'candidate_id': ObjectId(candidate_id),
            'job_id': ObjectId(job_id),
            'organization_id': ObjectId(organization_id),
            
            'skill_score': scores_data.get('skill_score', 0),
            'experience_score': scores_data.get('experience_score', 0),
            'education_score': scores_data.get('education_score', 0),
            'match_score': scores_data.get('match_score', 0),
            
            'matched_skills': scores_data.get('matched_skills', []),
            'missing_skills': scores_data.get('missing_skills', []),
            'ai_explanation': scores_data.get('ai_explanation', ''),
            
            'status': scores_data.get('status', 'APPLIED'),
            'updated_at': datetime.now(timezone.utc)
        }
        
        existing = cls.collection.find_one({
            'candidate_id': ObjectId(candidate_id),
            'job_id': ObjectId(job_id)
        })
        
        if existing:
            cls.collection.update_one({'_id': existing['_id']}, {'$set': doc})
            return str(existing['_id'])
        else:
            doc['created_at'] = datetime.now(timezone.utc)
            result = cls.collection.insert_one(doc)
            return str(result.inserted_id)

    @classmethod
    def get_by_job(cls, job_id, org_id):
        return list(cls.collection.find({
            'job_id': ObjectId(job_id), 
            'organization_id': ObjectId(org_id)
        }).sort('match_score', -1))
        
    @classmethod
    def update_status(cls, application_id, org_id, status):
        cls.collection.update_one(
            {'_id': ObjectId(application_id), 'organization_id': ObjectId(org_id)},
            {'$set': {'status': status, 'updated_at': datetime.now(timezone.utc)}}
        )
