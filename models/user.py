from database import db
from datetime import datetime, timezone
from bson import ObjectId

class User:
    collection = db['users']

    @classmethod
    def create(cls, name, email, password_hash, role, organization_id):
        doc = {
            'name': name,
            'email': email,
            'password': password_hash,
            'role': role, # ADMIN or RECRUITER
            'organization_id': ObjectId(organization_id),
            'created_at': datetime.now(timezone.utc),
            'updated_at': datetime.now(timezone.utc)
        }
        result = cls.collection.insert_one(doc)
        return str(result.inserted_id)

    @classmethod
    def get_by_email(cls, email):
        return cls.collection.find_one({'email': email})

    @classmethod
    def get_by_id(cls, user_id):
        return cls.collection.find_one({'_id': ObjectId(user_id)})
