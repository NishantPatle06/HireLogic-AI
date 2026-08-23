from database import db
from datetime import datetime, timezone
from bson import ObjectId

class Organization:
    collection = db['organizations']

    @classmethod
    def create(cls, name, created_by=None):
        doc = {
            'name': name,
            'created_by': created_by,
            'created_at': datetime.now(timezone.utc),
            'updated_at': datetime.now(timezone.utc)
        }
        result = cls.collection.insert_one(doc)
        return str(result.inserted_id)

    @classmethod
    def get_by_id(cls, org_id):
        return cls.collection.find_one({'_id': ObjectId(org_id)})

    @classmethod
    def get_first(cls):
        return cls.collection.find_one({})
