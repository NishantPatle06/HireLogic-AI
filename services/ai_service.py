import google.generativeai as genai
import json
import time
from google.api_core.exceptions import ResourceExhausted
from config import Config

def get_gemini_model():
    if not Config.GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY is not set.")
    genai.configure(api_key=Config.GEMINI_API_KEY)
    return genai.GenerativeModel('gemini-3.6-flash')

def _generate_with_retry(model, prompt, max_retries=3, delay=15):
    for attempt in range(max_retries):
        try:
            return model.generate_content(prompt)
        except Exception as e:
            error_str = str(e).lower()
            if "429" in error_str or "quota" in error_str or "exhausted" in error_str:
                if attempt < max_retries - 1:
                    print(f"Rate limit hit. Waiting {delay} seconds before retry {attempt + 1}/{max_retries}...")
                    time.sleep(delay)
                else:
                    raise
            else:
                raise

def parse_resume(text):
    model = get_gemini_model()
    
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
    
    response = _generate_with_retry(model, prompt)
    
    try:
        clean_text = response.text.strip()
        if clean_text.startswith("```json"):
            clean_text = clean_text[7:]
        if clean_text.endswith("```"):
            clean_text = clean_text[:-3]
            
        data = json.loads(clean_text)
        return data
    except Exception as e:
        raise ValueError(f"Failed to parse AI response into JSON: {str(e)}\nRaw Response: {response.text}")

def generate_match_explanation(job_title, req_skills, cand_skills, req_exp, cand_exp, scores):
    model = get_gemini_model()
    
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
    
    Provide only the explanation text.
    """
    
    response = _generate_with_retry(model, prompt)
    return response.text.strip()
