import secrets
import string
from database import db
from datetime import datetime, timezone
from bson import ObjectId


def _generate_invite_code(length=6):
    alphabet = string.ascii_uppercase + string.digits
    code = ''.join(secrets.choice(alphabet) for _ in range(length))
    return f"HL-{code}"


class Organization:
    collection = db['organizations']

    @classmethod
    def create(cls, name, created_by=None):
        invite_code = _generate_invite_code()
        while cls.collection.find_one({'invite_code': invite_code}):
            invite_code = _generate_invite_code()

        doc = {
            'name': name.strip(),
            'invite_code': invite_code,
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
    def get_by_invite_code(cls, invite_code):
        if not invite_code:
            return None
        return cls.collection.find_one({'invite_code': invite_code.strip().upper()})

    @classmethod
    def get_by_name(cls, name):
        if not name:
            return None
        return cls.collection.find_one({'name': name.strip()})

    @classmethod
    def get_first(cls):
        return cls.collection.find_one({})
