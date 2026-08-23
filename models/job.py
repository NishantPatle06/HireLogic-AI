from database import db
from datetime import datetime, timezone
from bson import ObjectId

class Job:
    collection = db['jobs']

    @classmethod
    def create(cls, title, description, required_skills, min_experience_months, employment_type, location, organization_id, created_by):
        doc = {
            'title': title,
            'description': description,
            'required_skills': required_skills, # list of strings
            'min_experience_months': min_experience_months,
            'employment_type': employment_type,
            'location': location,
            'status': 'OPEN', # DRAFT, OPEN, CLOSED
            'organization_id': ObjectId(organization_id),
            'created_by': ObjectId(created_by),
            'created_at': datetime.now(timezone.utc),
            'updated_at': datetime.now(timezone.utc)
        }
        result = cls.collection.insert_one(doc)
        return str(result.inserted_id)

    @classmethod
    def get_by_org(cls, org_id):
        return list(cls.collection.find({'organization_id': ObjectId(org_id)}).sort('created_at', -1))

    @classmethod
    def get_by_id(cls, job_id, org_id):
        return cls.collection.find_one({'_id': ObjectId(job_id), 'organization_id': ObjectId(org_id)})
    
    @classmethod
    def update_status(cls, job_id, org_id, status):
        cls.collection.update_one(
            {'_id': ObjectId(job_id), 'organization_id': ObjectId(org_id)},
            {'$set': {'status': status, 'updated_at': datetime.now(timezone.utc)}}
        )
