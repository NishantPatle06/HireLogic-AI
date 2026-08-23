from database import db
from datetime import datetime, timezone
from bson import ObjectId

class Candidate:
    collection = db['candidates']

    @classmethod
    def create(cls, name, email, phone, skills, total_experience_months, education, summary, resume_processing_id, organization_id, uploaded_by):
        doc = {
            'name': name,
            'email': email,
            'phone': phone,
            'skills': skills, # list of strings
            'total_experience_months': total_experience_months,
            'education': education, # list of dicts or strings
            'summary': summary,
            'resume_processing_id': ObjectId(resume_processing_id) if resume_processing_id else None,
            'organization_id': ObjectId(organization_id),
            'uploaded_by': ObjectId(uploaded_by),
            'created_at': datetime.now(timezone.utc),
            'updated_at': datetime.now(timezone.utc)
        }
        result = cls.collection.insert_one(doc)
        return str(result.inserted_id)

    @classmethod
    def get_by_org(cls, org_id):
        return list(cls.collection.find({'organization_id': ObjectId(org_id)}).sort('created_at', -1))

    @classmethod
    def get_by_id(cls, candidate_id, org_id):
        return cls.collection.find_one({'_id': ObjectId(candidate_id), 'organization_id': ObjectId(org_id)})

    @classmethod
    def delete(cls, candidate_id, org_id):
        # We also want to delete any associated applications when a candidate is deleted
        db['applications'].delete_many({'candidate_id': ObjectId(candidate_id), 'organization_id': ObjectId(org_id)})
        result = cls.collection.delete_one({'_id': ObjectId(candidate_id), 'organization_id': ObjectId(org_id)})
        return result.deleted_count > 0
