# HireLogic-AI

An AI-powered **Talent Operations & Key Account Management (KAM) Platform** built with Python, Flask, MongoDB, Bootstrap 5, Chart.js, and multi-provider REST AI (**Groq**, **xAI Grok**, and **Google Gemini**).

Designed for high-velocity startup recruiting pods: from **bulk PDF resume parsing** and **deterministic batch ranking** to **structured screening rubrics**, **live call scorecards**, **Account Manager handoff briefs**, and **SLA/conversion analytics**.

---

## System Architecture

```mermaid
flowchart LR
    UI["Bootstrap 5 + Chart.js UI\n(/jobs, /candidates, /pipeline, /dashboard)"]
    API["Flask REST API\n(JWT + RBAC Blueprints)"]
    MATCH["Deterministic Matching Engine\n(60% Skills · 30% Exp · 10% Edu)"]
    LLM["Multi-Provider REST AI\n(Groq · xAI Grok · Gemini + Fallbacks)"]
    PDF["PyPDF2 Extractor"]
    DB[("MongoDB\norganizations · users · jobs\ncandidates · applications · activities")]

    UI -->|fetchAPI + JWT| API
    API --> MATCH
    API --> PDF
    API --> LLM
    API --> DB
```

### Module Breakdown
| Layer | Key Files | Responsibility |
| :--- | :--- | :--- |
| **App & Config** | `app.py`, `config.py`, `database.py` | Flask factory, Blueprint registration, env config, MongoDB connection |
| **Auth & Multi-Tenancy** | `routes/auth.py`, `utils/auth.py`, `models/organization.py` | Workspace creation (`ADMIN`), `HL-XXXXXX` invite-code joining (`RECRUITER`), JWT + RBAC |
| **Mandates & Rubrics** | `routes/jobs.py`, `models/job.py` | Client mandates (`client_name`, `owner_name`, `target_sla_hours`), AI role rubrics, batch ranking |
| **Resume Ingestion** | `routes/resumes.py`, `services/pdf_service.py` | Bulk PDF upload, `PyPDF2` text extraction, structured JSON parsing & email deduplication |
| **Matching Engine** | `services/matching_service.py` | Canonical alias & token-boundary skill matching, experience fit, degree-level education scoring |
| **Pipeline & Scorecards** | `routes/applications.py`, `models/application.py`, `services/email_service.py` | 6-stage Kanban, `stage_history` & SLA tracking, 1–5 call scorecards, AM handoff briefs, async SMTP emails |
| **AI Service** | `services/ai_service.py` | HTTPS REST client for Groq, xAI Grok, and Gemini with retry handling and deterministic fallbacks |
| **KAM Analytics** | `routes/analytics.py`, `templates/dashboard.html` | Stage conversion funnel, SLA-stalled alerts, talent-pool skill gaps, client portfolio summary |

---

## Key Capabilities
- **Multi-Tenant Workspaces & RBAC:** Isolated organization workspaces with `HL-XXXXXX` invite codes (`ADMIN` full access; `RECRUITER` pipeline/screening access without destructive delete permissions) and disposable-email validation.
- **Client Mandates & Role Research Rubrics:** Track client accounts (e.g., *Zepto*, *CRED*), KAM owners, and stage SLA targets. Generate structured **Role Research Briefs & Screening Call Rubrics** (must-have signals, target talent pools, and probe questions with look-for / red-flag cues).
- **Bulk PDF Resume Parsing:** Upload multiple PDF resumes, extract text via `PyPDF2`, parse structured profiles (`name`, `email`, `phone`, `skills`, `totalExperienceMonths`, `education`, `summary`), and deduplicate per workspace.
- **Deterministic + Alias-Aware Matching & Batch Ranking:** Score and rank all workspace candidates against any mandate in one click (`POST /api/jobs/<job_id>/match-all`), preserving existing pipeline stages and scorecards.
- **Screening Call Scorecards & AM Handoff Briefs:** Evaluate candidates on a 1–5 rubric (Technical/Domain Fit, Communication Clarity, Ownership/Agency, CTC & Notice Period) and auto-generate client-ready **Account Manager / Founder Handoff Briefs**.
- **KAM & Pod Lead Operational Analytics:** Monitor stage-to-stage conversion funnels, SLA-stalled candidate alerts, recurring talent-pool skill gaps, and per-client portfolio health.

---

## End-to-End Workflow
1. **Workspace Setup (`/register`):** Admin creates a workspace (receives `HL-XXXXXX` invite code) or Recruiters join via invite code.
2. **Mandate & Rubric (`/jobs`):** Create a client mandate with SLA hours and click **Build Rubric** to generate structured screening questions.
3. **Upload & Rank (`/candidates`):** Bulk upload PDF resumes, then select a mandate and click **Match & Rank All**.
4. **Screen & Handoff (`/pipeline`):** Move candidates across stages, open **Screen / AM Handoff** to record 1–5 ratings + notes, and generate/copy the **AM Handoff Brief**.
5. **Operational Review (`/dashboard`):** Filter by client account to inspect conversion rates, SLA breaches, and top missing skills.

---

## Setup & Deployment

### 1. Local Setup
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Configure `.env` (supports **Groq**, **xAI Grok**, or **Gemini**):
```env
MONGO_URI=mongodb://localhost:27017/hirelogic_ai
JWT_SECRET_KEY=your_32_char_secret_key
SECRET_KEY=your_flask_secret_key

# AI Provider (auto-detected from key, or set AI_PROVIDER=groq|grok|gemini)
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
DEFAULT_SLA_HOURS=48
```

Run the app:
```bash
python app.py
```
Open `http://127.0.0.1:5000`.

### 2. Render Deployment
- Uses `Procfile` (`gunicorn app:app`).
- Add `MONGO_URI`, `JWT_SECRET_KEY`, `SECRET_KEY`, `GROQ_API_KEY`, and `GROQ_MODEL` in Render **Environment Variables**.

### 3. Running Tests
```bash
python3 -m unittest discover -s tests -v
```
