from database import db
from datetime import datetime, timezone
from bson import ObjectId

class ResumeProcessing:
    collection = db['resume_processing']

    @classmethod
    def create(cls, file_name, file_path, job_id, organization_id, uploaded_by):
        doc = {
            'file_name': file_name,
            'file_path': file_path,
            'job_id': ObjectId(job_id) if job_id else None,
            'organization_id': ObjectId(organization_id),
            'uploaded_by': ObjectId(uploaded_by),
            'status': 'UPLOADED', # UPLOADED, PROCESSING, COMPLETED, FAILED
            'error_message': None,
            'created_at': datetime.now(timezone.utc),
            'updated_at': datetime.now(timezone.utc)
        }
        result = cls.collection.insert_one(doc)
        return str(result.inserted_id)

    @classmethod
    def update_status(cls, processing_id, status, error_message=None):
        update_data = {
            'status': status,
            'updated_at': datetime.now(timezone.utc)
        }
        if error_message is not None:
            update_data['error_message'] = error_message
            
        cls.collection.update_one(
            {'_id': ObjectId(processing_id)},
            {'$set': update_data}
        )
