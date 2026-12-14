import re

SKILL_ALIASES = {
    'js': 'javascript',
    'javascript': 'javascript',
    'ts': 'typescript',
    'typescript': 'typescript',
    'py': 'python',
    'python': 'python',
    'node': 'nodejs',
    'node.js': 'nodejs',
    'nodejs': 'nodejs',
    'react': 'react',
    'reactjs': 'react',
    'react.js': 'react',
    'next': 'nextjs',
    'next.js': 'nextjs',
    'nextjs': 'nextjs',
    'postgres': 'postgresql',
    'postgresql': 'postgresql',
    'mongo': 'mongodb',
    'mongodb': 'mongodb',
    'k8s': 'kubernetes',
    'kubernetes': 'kubernetes',
    'aws': 'amazon web services',
    'amazon web services': 'amazon web services',
    'gcp': 'google cloud',
    'google cloud platform': 'google cloud',
    'ml': 'machine learning',
    'machine learning': 'machine learning',
    'ai': 'artificial intelligence',
    'rest': 'rest api',
    'rest apis': 'rest api',
    'restful apis': 'rest api',
    'c++': 'cpp',
    'cpp': 'cpp',
    'c#': 'csharp',
    'csharp': 'csharp',
}

DEGREE_LEVELS = {
    'phd': 4,
    'ph.d': 4,
    'doctorate': 4,
    'master': 3,
    'masters': 3,
    'm.tech': 3,
    'mtech': 3,
    'm.sc': 3,
    'msc': 3,
    'mba': 3,
    'mca': 3,
    'ms': 3,
    'bachelor': 2,
    'bachelors': 2,
    'b.tech': 2,
    'btech': 2,
    'b.e': 2,
    'be': 2,
    'b.sc': 2,
    'bsc': 2,
    'bba': 2,
    'bca': 2,
    'b.com': 2,
    'diploma': 1,
}


def normalize_string(s):
    return re.sub(r'\s+', ' ', str(s or '').strip().lower())


def canonicalize_skill(skill):
    norm = normalize_string(skill)
    return SKILL_ALIASES.get(norm, norm)


def _skill_tokens(skill):
    return [t for t in re.split(r'[^a-z0-9+#]+', normalize_string(skill)) if t]


def skills_match(required_skill, candidate_skills):
    """Match skills using canonical aliases and token boundaries to avoid substring false positives."""
    req_canon = canonicalize_skill(required_skill)
    if not req_canon:
        return False

    req_tokens = _skill_tokens(req_canon)
    for cand in candidate_skills:
        cand_canon = canonicalize_skill(cand)
        if not cand_canon:
            continue
        if req_canon == cand_canon:
            return True
        # Multi-word phrase match on full token sequence (e.g., "machine learning" in "python & machine learning")
        cand_tokens = _skill_tokens(cand_canon)
        if len(req_tokens) >= 2 and all(t in cand_tokens for t in req_tokens):
            return True
    return False


def _infer_degree_level(education_entries):
    max_level = 0
    combined_text = ' '.join(normalize_string(e) for e in (education_entries or []))
    if not combined_text:
        return 0, ''
    tokens = set(re.split(r'[^a-z0-9.]+', combined_text))
    for keyword, level in DEGREE_LEVELS.items():
        if keyword in tokens or (len(keyword) > 3 and keyword in combined_text):
            max_level = max(max_level, level)
    return max_level, combined_text


def calculate_education_score(job_required_education, candidate_education):
    """Evaluate candidate education against an optional job education requirement."""
    req_norm = normalize_string(job_required_education)
    cand_list = candidate_education if isinstance(candidate_education, list) else ([candidate_education] if candidate_education else [])
    cand_level, cand_text = _infer_degree_level(cand_list)

    if not req_norm:
        if not cand_list:
            return 50.0
        return 100.0 if cand_level >= 2 else 75.0

    req_level, _ = _infer_degree_level([req_norm])
    if req_level > 0:
        if cand_level >= req_level:
            base = 100.0
        elif cand_level > 0:
            base = round((cand_level / req_level) * 70.0, 2)
        else:
            base = 30.0
    else:
        req_words = [w for w in re.split(r'[^a-z0-9]+', req_norm) if len(w) > 2]
        if req_words and cand_text:
            hits = sum(1 for w in req_words if w in cand_text)
            base = round((hits / len(req_words)) * 100.0, 2)
        else:
            base = 100.0 if cand_list else 40.0

    return min(100.0, base)


def calculate_match_scores(
    job_required_skills,
    candidate_skills,
    job_min_experience,
    candidate_experience,
    job_required_education='',
    candidate_education=None,
):
    req_skills = [normalize_string(s) for s in (job_required_skills or []) if normalize_string(s)]
    cand_skills = [s for s in (candidate_skills or []) if normalize_string(s)]

    matched_skills = []
    missing_skills = []

    if not req_skills:
        skill_score = 100.0
    else:
        for rs in req_skills:
            if skills_match(rs, cand_skills):
                matched_skills.append(rs)
            else:
                missing_skills.append(rs)
        skill_score = (len(matched_skills) / len(req_skills)) * 100

    min_exp = max(0, job_min_experience or 0)
    cand_exp = max(0, candidate_experience or 0)
    if min_exp == 0:
        experience_score = 100.0
    else:
        experience_score = min(100.0, (cand_exp / min_exp) * 100)

    education_score = calculate_education_score(job_required_education, candidate_education)

    match_score = (skill_score * 0.60) + (experience_score * 0.30) + (education_score * 0.10)

    return {
        'skill_score': round(skill_score, 2),
        'experience_score': round(experience_score, 2),
        'education_score': round(education_score, 2),
        'match_score': round(match_score, 2),
        'matched_skills': matched_skills,
        'missing_skills': missing_skills
    }
