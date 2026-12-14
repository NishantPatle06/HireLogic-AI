from database import db
from datetime import datetime, timezone
from bson import ObjectId
from config import Config


class Job:
    collection = db['jobs']

    @classmethod
    def create(
        cls,
        title,
        description,
        required_skills,
        min_experience_months,
        employment_type,
        location,
        organization_id,
        created_by,
        client_name='Internal',
        owner_name='',
        target_sla_hours=None,
        required_education='',
    ):
        now = datetime.now(timezone.utc)
        doc = {
            'title': title,
            'description': description,
            'required_skills': required_skills,  # list of strings
            'min_experience_months': min_experience_months,
            'employment_type': employment_type,
            'location': location,
            'client_name': (client_name or 'Internal').strip(),
            'owner_name': (owner_name or '').strip(),
            'target_sla_hours': int(target_sla_hours) if target_sla_hours else Config.DEFAULT_SLA_HOURS,
            'required_education': (required_education or '').strip(),
            'role_rubric': None,
            'status': 'OPEN',  # DRAFT, OPEN, CLOSED
            'organization_id': ObjectId(organization_id),
            'created_by': ObjectId(created_by),
            'created_at': now,
            'updated_at': now,
        }
        result = cls.collection.insert_one(doc)
        return str(result.inserted_id)

    @classmethod
    def get_by_org(cls, org_id, client_name=None):
        query = {'organization_id': ObjectId(org_id)}
        if client_name:
            query['client_name'] = client_name
        return list(cls.collection.find(query).sort('created_at', -1))

    @classmethod
    def get_by_id(cls, job_id, org_id):
        return cls.collection.find_one({'_id': ObjectId(job_id), 'organization_id': ObjectId(org_id)})

    @classmethod
    def update_status(cls, job_id, org_id, status):
        cls.collection.update_one(
            {'_id': ObjectId(job_id), 'organization_id': ObjectId(org_id)},
            {'$set': {'status': status, 'updated_at': datetime.now(timezone.utc)}},
        )

    @classmethod
    def update_rubric(cls, job_id, org_id, rubric):
        cls.collection.update_one(
            {'_id': ObjectId(job_id), 'organization_id': ObjectId(org_id)},
            {'$set': {'role_rubric': rubric, 'updated_at': datetime.now(timezone.utc)}},
        )
