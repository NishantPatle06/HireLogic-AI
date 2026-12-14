from database import db
from datetime import datetime, timezone
from bson import ObjectId


class Application:
    collection = db['applications']

    @classmethod
    def create_or_update(cls, candidate_id, job_id, organization_id, scores_data):
        now = datetime.now(timezone.utc)
        existing = cls.collection.find_one({
            'candidate_id': ObjectId(candidate_id),
            'job_id': ObjectId(job_id),
            'organization_id': ObjectId(organization_id),
        })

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
            'updated_at': now,
        }

        if existing:
            # Preserve pipeline progress, scorecard, and handoff brief on re-scoring
            cls.collection.update_one({'_id': existing['_id']}, {'$set': doc})
            return str(existing['_id'])

        initial_status = scores_data.get('status', 'APPLIED')
        doc['status'] = initial_status
        doc['stage_entered_at'] = now
        doc['stage_history'] = [{'status': initial_status, 'changed_at': now}]
        doc['scorecard'] = None
        doc['handoff_summary'] = ''
        doc['rejection_reason'] = ''
        doc['created_at'] = now
        result = cls.collection.insert_one(doc)
        return str(result.inserted_id)

    @classmethod
    def get_by_id(cls, application_id, org_id):
        return cls.collection.find_one({'_id': ObjectId(application_id), 'organization_id': ObjectId(org_id)})

    @classmethod
    def get_by_job(cls, job_id, org_id):
        return list(cls.collection.find({
            'job_id': ObjectId(job_id),
            'organization_id': ObjectId(org_id),
        }).sort('match_score', -1))

    @classmethod
    def update_status(cls, application_id, org_id, status, changed_by=None, rejection_reason=None):
        now = datetime.now(timezone.utc)
        update_fields = {
            'status': status,
            'stage_entered_at': now,
            'updated_at': now,
        }
        if rejection_reason is not None:
            update_fields['rejection_reason'] = rejection_reason.strip()

        history_entry = {'status': status, 'changed_at': now}
        if changed_by:
            history_entry['changed_by'] = str(changed_by)

        cls.collection.update_one(
            {'_id': ObjectId(application_id), 'organization_id': ObjectId(org_id)},
            {
                '$set': update_fields,
                '$push': {'stage_history': history_entry},
            },
        )

    @classmethod
    def update_scorecard(cls, application_id, org_id, scorecard_data, rejection_reason=None):
        now = datetime.now(timezone.utc)
        update_fields = {
            'scorecard': scorecard_data,
            'updated_at': now,
        }
        if rejection_reason is not None:
            update_fields['rejection_reason'] = rejection_reason.strip()

        cls.collection.update_one(
            {'_id': ObjectId(application_id), 'organization_id': ObjectId(org_id)},
            {'$set': update_fields},
        )

    @classmethod
    def update_handoff_summary(cls, application_id, org_id, summary_text):
        cls.collection.update_one(
            {'_id': ObjectId(application_id), 'organization_id': ObjectId(org_id)},
            {'$set': {'handoff_summary': summary_text, 'updated_at': datetime.now(timezone.utc)}},
        )
