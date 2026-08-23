import json
import os
import uuid
from flask import Blueprint, request, jsonify
from werkzeug.utils import secure_filename
from flask_jwt_extended import jwt_required, get_jwt_identity
from models.resume_processing import ResumeProcessing
from models.candidate import Candidate
from models.job import Job
from models.activity import Activity
from services.pdf_service import extract_text_from_pdf
from services.ai_service import parse_resume
from config import Config
from database import db
from bson import ObjectId

resumes_bp = Blueprint('resumes', __name__)

ALLOWED_EXTENSIONS = {'pdf'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@resumes_bp.route('/upload', methods=['POST'])
@jwt_required()
def upload_resumes():
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    user_id = identity['user_id']
    
    job_id = request.form.get('job_id')
    if job_id:
        job = Job.get_by_id(job_id, org_id)
        if not job:
            return jsonify({"success": False, "message": "Job not found"}), 404
            
    if 'files' not in request.files:
        return jsonify({"success": False, "message": "No files part"}), 400
        
    files = request.files.getlist('files')
    if not files or files[0].filename == '':
        return jsonify({"success": False, "message": "No selected file"}), 400
        
    results = []
    
    for file in files:
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            unique_filename = f"{uuid.uuid4()}_{filename}"
            file_path = os.path.join(Config.UPLOAD_FOLDER, unique_filename)
            file.save(file_path)
            
            p_id = ResumeProcessing.create(
                file_name=filename,
                file_path=file_path,
                job_id=job_id,
                organization_id=org_id,
                uploaded_by=user_id
            )
            results.append({
                "id": p_id,
                "file_name": filename,
                "status": "UPLOADED"
            })
            
    Activity.log(org_id, user_id, "Resumes Uploaded", f"{len(results)} resumes uploaded.")
            
    return jsonify({
        "success": True, 
        "data": results
    }), 201

@resumes_bp.route('/<processing_id>/process', methods=['POST'])
@jwt_required()
def process_resume(processing_id):
    identity = json.loads(get_jwt_identity())
    org_id = identity['org_id']
    user_id = identity['user_id']
    
    doc = db['resume_processing'].find_one({'_id': ObjectId(processing_id), 'organization_id': ObjectId(org_id)})
    
    if not doc:
        return jsonify({"success": False, "message": "Record not found"}), 404
        
    if doc['status'] == 'COMPLETED':
        return jsonify({"success": True, "message": "Already processed"}), 200
        
    ResumeProcessing.update_status(processing_id, 'PROCESSING')
    
    try:
        text = extract_text_from_pdf(doc['file_path'])
        candidate_data = parse_resume(text)
        
        email = candidate_data.get('email', '').strip()
        existing_cand = None
        if email:
            existing_cand = db['candidates'].find_one({'email': email, 'organization_id': ObjectId(org_id)})
            
        if existing_cand:
            cand_id = str(existing_cand['_id'])
        else:
            cand_id = Candidate.create(
                name=candidate_data.get('name', 'Unknown'),
                email=email,
                phone=candidate_data.get('phone', ''),
                skills=candidate_data.get('skills', []),
                total_experience_months=candidate_data.get('totalExperienceMonths', 0),
                education=candidate_data.get('education', []),
                summary=candidate_data.get('summary', ''),
                resume_processing_id=processing_id,
                organization_id=org_id,
                uploaded_by=user_id
            )
        
        ResumeProcessing.update_status(processing_id, 'COMPLETED')
        Activity.log(org_id, user_id, "Resume Processed", f"Processed {doc['file_name']}.")
        
        return jsonify({"success": True, "candidate_id": cand_id}), 200
        
    except Exception as e:
        error_msg = str(e)
        if "429" in error_msg or "quota" in error_msg.lower():
            error_msg = "AI Rate Limit Exceeded. Please wait 10 seconds and try again."
        ResumeProcessing.update_status(processing_id, 'FAILED', error_message=error_msg)
        return jsonify({"success": False, "message": error_msg}), 500
