# HireLogic-AI

An AI-powered **Talent Operations & Key Account Management (KAM) Platform** built with Python, Flask, MongoDB, Bootstrap 5, Chart.js, and Google Gemini AI.

## Key Capabilities
- **Multi-Tenant Workspaces & RBAC:** Create isolated recruiting workspaces (Admin) and invite team members via unique workspace invite codes (`HL-XXXXXX`, Recruiter), with disposable-email validation on registration.
- **Client Mandates & Role Research Rubrics:** Track client accounts (e.g., Zepto, CRED), KAM owners, and stage SLA targets (`target_sla_hours`). Generate structured **Role Research Briefs & Screening Call Rubrics** (must-have signals, target talent pools, and probe questions with strong/red-flag signals).
- **Bulk PDF Resume Parsing:** Upload multiple PDF resumes, extract text via `PyPDF2`, parse structured profiles (skills, experience months, education, summary) with Gemini, and deduplicate candidates per workspace.
- **Deterministic + Alias-Aware Matching & Batch Ranking:** Score and rank all workspace candidates against any mandate in one click using alias/token skill matching (60%), experience fit (30%), and degree-level education matching (10%), plus AI match explanations.
- **Screening Call Scorecards & AM Handoff Briefs:** Evaluate candidates on a 1–5 structured rubric (Technical/Domain Fit, Communication Clarity, Ownership/Agency, CTC & Notice Period), auto-generate client-ready **Account Manager / Founder Handoff Briefs**, and track stage history & SLA breaches on the Kanban pipeline.
- **KAM & Pod Lead Operational Analytics:** Monitor stage-to-stage conversion funnels, SLA-stalled candidate alerts, recurring talent-pool skill gaps, and per-client portfolio health.

## Prerequisites
- Python 3.9+
- MongoDB instance (local or Atlas)
- Google Gemini API Key (optional for deterministic scoring/fallback mode; required for live AI parsing & generation)

## Setup Instructions

1. **Clone & Environment**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Configuration**
   Copy `.env.example` to `.env` and fill in your values:
   ```env
   MONGO_URI=mongodb://localhost:27017/hirelogic_ai
   JWT_SECRET_KEY=your_secret_key
   SECRET_KEY=flask_secret_key
   GEMINI_API_KEY=your_gemini_api_key
   GEMINI_MODEL=gemini-2.0-flash
   DEFAULT_SLA_HOURS=48
   ```

3. **Run the Application**
   ```bash
   python app.py
   ```
   The application starts at `http://localhost:5000`.

## Running Tests
```bash
python3 -m unittest discover -s tests -v
```

## Tech Stack
- **Backend:** Flask, Flask-JWT-Extended, PyMongo, PyPDF2, bcrypt
- **Frontend:** Vanilla JS, Bootstrap 5, Chart.js
- **Database:** MongoDB
- **AI:** Google Generative AI (configurable via `GEMINI_MODEL`, default `gemini-2.0-flash`)
