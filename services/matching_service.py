def normalize_string(s):
    return s.strip().lower()

def calculate_match_scores(job_required_skills, candidate_skills, job_min_experience, candidate_experience):
    req_skills_normalized = [normalize_string(s) for s in job_required_skills]
    cand_skills_normalized = [normalize_string(s) for s in candidate_skills]
    
    matched_skills = []
    missing_skills = []
    
    if not req_skills_normalized:
        skill_score = 100.0
    else:
        for rs in req_skills_normalized:
            matched = any(rs in cs or cs in rs for cs in cand_skills_normalized)
            if matched:
                matched_skills.append(rs)
            else:
                missing_skills.append(rs)
                
        skill_score = (len(matched_skills) / len(req_skills_normalized)) * 100
        
    if job_min_experience == 0:
        experience_score = 100.0
    else:
        experience_score = (candidate_experience / job_min_experience) * 100
        if experience_score > 100:
            experience_score = 100.0
            
    education_score = 100.0
    
    match_score = (skill_score * 0.60) + (experience_score * 0.30) + (education_score * 0.10)
    
    return {
        'skill_score': round(skill_score, 2),
        'experience_score': round(experience_score, 2),
        'education_score': round(education_score, 2),
        'match_score': round(match_score, 2),
        'matched_skills': matched_skills,
        'missing_skills': missing_skills
    }
