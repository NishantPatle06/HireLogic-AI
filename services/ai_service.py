import json
import time
import requests
from config import Config

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
XAI_CHAT_URL = "https://api.x.ai/v1/chat/completions"


def _is_real_key(val):
    if not val:
        return False
    cleaned = str(val).strip()
    return bool(cleaned) and not cleaned.startswith('your_')


def resolve_ai_provider():
    """Choose active LLM provider from AI_PROVIDER or available API keys."""
    explicit = (getattr(Config, 'AI_PROVIDER', '') or '').strip().lower()
    if explicit in ('groq', 'grok', 'xai', 'gemini'):
        return 'grok' if explicit == 'xai' else explicit

    if _is_real_key(getattr(Config, 'GROQ_API_KEY', None)):
        return 'groq'
    if _is_real_key(getattr(Config, 'XAI_API_KEY', None)):
        return 'grok'
    if _is_real_key(getattr(Config, 'GEMINI_API_KEY', None)):
        return 'gemini'
    return None


def _post_with_retry(url, headers=None, params=None, json_payload=None, max_retries=3, delay=5):
    last_error = None
    for attempt in range(max_retries):
        try:
            resp = requests.post(
                url,
                headers=headers or {},
                params=params or {},
                json=json_payload,
                timeout=30,
            )
            if resp.status_code in (429, 503):
                last_error = RuntimeError(f"AI provider rate limit or temporary error ({resp.status_code}): {resp.text[:300]}")
                if attempt < max_retries - 1:
                    time.sleep(delay)
                    continue
                raise last_error
            if not resp.ok:
                raise RuntimeError(f"AI API error ({resp.status_code}): {resp.text[:300]}")
            return resp.json()
        except requests.RequestException as exc:
            last_error = exc
            if attempt < max_retries - 1:
                time.sleep(delay)
            else:
                raise RuntimeError(f"AI request failed: {exc}") from exc
    raise last_error


def call_llm(prompt):
    """Call Gemini, Groq, or xAI Grok over HTTPS REST (avoids macOS gRPC DNS issues)."""
    provider = resolve_ai_provider()
    if not provider:
        raise ValueError("No valid AI API key configured (set GEMINI_API_KEY, GROQ_API_KEY, or XAI_API_KEY).")

    if provider == 'gemini':
        model_name = getattr(Config, 'GEMINI_MODEL', 'gemini-2.5-flash') or 'gemini-2.5-flash'
        url = f"{GEMINI_BASE_URL}/{model_name}:generateContent"
        data = _post_with_retry(
            url,
            params={'key': Config.GEMINI_API_KEY},
            json_payload={'contents': [{'parts': [{'text': prompt}]}]},
        )
        candidates = data.get('candidates') or []
        if not candidates:
            raise ValueError(f"Gemini returned no candidates: {data}")
        parts = candidates[0].get('content', {}).get('parts') or []
        return ''.join(p.get('text', '') for p in parts).strip()

    if provider == 'groq':
        url = GROQ_CHAT_URL
        api_key = Config.GROQ_API_KEY
        model_name = getattr(Config, 'GROQ_MODEL', 'openai/gpt-oss-20b') or 'openai/gpt-oss-20b'
    else:
        url = XAI_CHAT_URL
        api_key = Config.XAI_API_KEY
        model_name = getattr(Config, 'XAI_MODEL', 'grok-3-mini') or 'grok-3-mini'

    data = _post_with_retry(
        url,
        headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'},
        json_payload={
            'model': model_name,
            'messages': [{'role': 'user', 'content': prompt}],
            'temperature': 0.2,
        },
    )
    choices = data.get('choices') or []
    if not choices:
        raise ValueError(f"{provider} returned no choices: {data}")
    return (choices[0].get('message', {}).get('content') or '').strip()


def _parse_json_response(raw_text):
    clean_text = (raw_text or '').strip()
    if clean_text.startswith("```json"):
        clean_text = clean_text[7:]
    elif clean_text.startswith("```"):
        clean_text = clean_text[3:]
    if clean_text.endswith("```"):
        clean_text = clean_text[:-3]
    return json.loads(clean_text.strip())


def parse_resume(text):
    prompt = f"""
    You are an expert HR assistant. Extract the following information from the resume text provided below.
    Return ONLY a valid JSON object with the following keys and data types, and nothing else. Do not use markdown code blocks like ```json.
    {{
      "name": "string (Full name)",
      "email": "string (Email address)",
      "phone": "string (Phone number)",
      "skills": ["array of strings (e.g., Python, React, MongoDB)"],
      "totalExperienceMonths": number (Total professional experience in months. Estimate if necessary, e.g., 2 years = 24),
      "education": ["array of strings (Degrees and institutions)"],
      "summary": "string (A short 2-3 sentence professional summary)"
    }}

    Resume Text:
    {text}
    """

    raw = call_llm(prompt)
    try:
        return _parse_json_response(raw)
    except Exception as e:
        raise ValueError(f"Failed to parse AI response into JSON: {str(e)}\nRaw Response: {raw}")


def generate_match_explanation(job_title, req_skills, cand_skills, req_exp, cand_exp, scores):
    if not resolve_ai_provider():
        return build_fallback_match_explanation(job_title, scores)

    prompt = f"""
    You are an expert recruitment AI. Explain the match score for a candidate applying for the '{job_title}' position.
    Keep the explanation short, professional, and max 3 sentences.

    Job Required Skills: {req_skills}
    Candidate Skills: {cand_skills}
    Job Required Experience: {req_exp} months
    Candidate Experience: {cand_exp} months

    Scores (Out of 100):
    Overall Match Score: {scores['match_score']}%
    Skill Score: {scores['skill_score']}%
    Experience Score: {scores['experience_score']}%
    Education Score: {scores.get('education_score', 0)}%

    Provide only the explanation text.
    """

    return call_llm(prompt)


def build_fallback_match_explanation(job_title, scores):
    matched = ', '.join(scores.get('matched_skills') or []) or 'none listed'
    missing = ', '.join(scores.get('missing_skills') or []) or 'none'
    return (
        f"Overall match for {job_title} is {scores['match_score']}% "
        f"(Skills: {scores['skill_score']}%, Experience: {scores['experience_score']}%). "
        f"Matched skills: {matched}. Gaps to probe in screening: {missing}."
    )


def _build_fallback_rubric(title, description, required_skills, min_experience_months, client_name):
    skills = [s for s in (required_skills or []) if s] or ['Core Domain Skills']
    primary_skill = skills[0]
    secondary_skill = skills[1] if len(skills) > 1 else primary_skill
    client_label = client_name or 'the client'
    exp_years = round((min_experience_months or 0) / 12, 1)

    return {
        "role_summary": (
            f"{client_label} is hiring a {title} requiring ~{exp_years} years of hands-on experience "
            f"across {', '.join(skills[:5])}. Screening should verify real ownership and production depth."
        ),
        "must_have_signals": [
            f"Demonstrated hands-on delivery using {s}" for s in skills[:4]
        ] + [f"At least {min_experience_months or 0} months of relevant execution experience"],
        "nice_to_have_signals": [
            "Experience in fast-paced startup environments with high ownership",
            "Clear, structured communication and measurable impact metrics"
        ],
        "target_talent_pools": [
            f"High-growth product startups hiring for {title}",
            f"Engineers/operators with strong {primary_skill} and {secondary_skill} track records"
        ],
        "screening_questions": [
            {
                "question": f"Walk me through the most complex project you delivered using {primary_skill}. What trade-offs did you make?",
                "what_to_look_for": "Clear ownership, architectural reasoning, and measurable outcomes.",
                "red_flag": "Vague team-level descriptions without personal contribution."
            },
            {
                "question": f"How have you applied {secondary_skill} in production, and what broke or needed optimization?",
                "what_to_look_for": "Debugging depth, root-cause thinking, and practical lessons learned.",
                "red_flag": "Only textbook definitions or tutorial-level exposure."
            },
            {
                "question": "Tell me about a time requirements changed mid-execution. How did you align stakeholders and deliver?",
                "what_to_look_for": "High agency, proactive communication, and adaptability under ambiguity.",
                "red_flag": "Blaming others or waiting passively for instructions."
            },
            {
                "question": "What is your current compensation, expected compensation, and notice period / earliest joining date?",
                "what_to_look_for": "Alignment with client budget and realistic joining timeline.",
                "red_flag": "Unrealistic comp jumps or undisclosed notice-period buyout constraints."
            }
        ]
    }


def generate_role_rubric(title, description, required_skills, min_experience_months=0, client_name='Internal'):
    """Generate a structured role research brief and screening call rubric."""
    if not resolve_ai_provider():
        return _build_fallback_rubric(title, description, required_skills, min_experience_months, client_name), 'fallback'

    prompt = f"""
    You are a Senior Talent Operations Lead preparing a screening call rubric for recruiters.
    Return ONLY valid JSON (no markdown fences) matching this exact schema:
    {{
      "role_summary": "2-sentence summary of what success looks like for this role",
      "must_have_signals": ["3-5 concrete non-negotiable signals to verify"],
      "nice_to_have_signals": ["2-3 bonus multiplier signals"],
      "target_talent_pools": ["2-3 types of companies or backgrounds to source from"],
      "screening_questions": [
        {{
          "question": "specific interview probe question",
          "what_to_look_for": "strong candidate answer signal",
          "red_flag": "warning sign to watch out for"
        }}
      ]
    }}

    Client: {client_name}
    Job Title: {title}
    Min Experience: {min_experience_months} months
    Required Skills: {required_skills}
    Job Description: {description}
    """

    try:
        raw = call_llm(prompt)
        rubric = _parse_json_response(raw)
        return rubric, 'ai'
    except Exception:
        return _build_fallback_rubric(title, description, required_skills, min_experience_months, client_name), 'fallback'


def _build_fallback_handoff(job, candidate, application, scorecard):
    cand_name = candidate.get('name', 'Candidate')
    job_title = job.get('title', 'Role')
    client_name = job.get('client_name', 'Client')
    rec = scorecard.get('recommendation', 'HOLD')
    avg_rating = scorecard.get('overall_rating', 0)
    matched = ', '.join(application.get('matched_skills') or []) or 'None'
    missing = ', '.join(application.get('missing_skills') or []) or 'None'
    notes = (scorecard.get('call_notes') or 'No recruiter call notes recorded yet.').strip()

    return (
        f"CANDIDATE HANDOFF BRIEF — {cand_name} for {job_title} ({client_name})\n"
        f"Recommendation: {rec} | Call Scorecard: {avg_rating}/5 | Resume Match: {application.get('match_score', 0)}%\n"
        f"Strengths: Verified skills in {matched}; {candidate.get('total_experience_months', 0)} months total experience.\n"
        f"Gaps / Watchouts: Missing required skills ({missing}).\n"
        f"Logistics: Current CTC: {scorecard.get('current_ctc') or 'N/A'} | Expected CTC: {scorecard.get('expected_ctc') or 'N/A'} | Notice: {scorecard.get('notice_period_days') or 'N/A'} days.\n"
        f"Recruiter Notes: {notes}"
    )


def generate_handoff_summary(job, candidate, application, scorecard):
    """Synthesize match data + screening call scorecard into an Account Manager handoff brief."""
    if not resolve_ai_provider():
        return _build_fallback_handoff(job, candidate, application, scorecard), 'fallback'

    prompt = f"""
    You are a Talent Operations Associate writing a crisp Account Manager & Founder handoff brief after a screening call.
    Keep it under 140 words, structured with clear bullet points: Recommendation, Key Strengths, Risks/Skill Gaps, Comp & Notice Logistics, and Suggested Next Step.

    Client: {job.get('client_name', 'Client')}
    Role: {job.get('title')}
    Candidate: {candidate.get('name')} ({candidate.get('total_experience_months', 0)} months exp)
    Resume Match Score: {application.get('match_score', 0)}%
    Matched Skills: {application.get('matched_skills', [])}
    Missing Skills: {application.get('missing_skills', [])}
    Scorecard Ratings (out of 5): Technical={scorecard.get('technical_fit')}, Communication={scorecard.get('communication_fit')}, Agency={scorecard.get('agency_fit')}, Avg={scorecard.get('overall_rating')}
    Recommendation: {scorecard.get('recommendation')}
    Comp & Notice: Current CTC={scorecard.get('current_ctc')}, Expected CTC={scorecard.get('expected_ctc')}, Notice={scorecard.get('notice_period_days')} days
    Recruiter Call Notes: {scorecard.get('call_notes', '')}
    """

    try:
        summary = call_llm(prompt)
        return summary, 'ai'
    except Exception:
        return _build_fallback_handoff(job, candidate, application, scorecard), 'fallback'
