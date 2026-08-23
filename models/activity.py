from database import db
from datetime import datetime, timezone
from bson import ObjectId

class Activity:
    collection = db['activities']

    @classmethod
    def log(cls, organization_id, user_id, action, message):
        doc = {
            'organization_id': ObjectId(organization_id),
            'user_id': ObjectId(user_id) if user_id else None,
            'action': action,
            'message': message,
            'created_at': datetime.now(timezone.utc)
        }
        cls.collection.insert_one(doc)

    @classmethod
    def get_by_org(cls, org_id, limit=20):
        return list(cls.collection.find({'organization_id': ObjectId(org_id)}).sort('created_at', -1).limit(limit))
