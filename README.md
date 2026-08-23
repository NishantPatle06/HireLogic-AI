# HireGenie-AI

An Intelligent Recruitment Automation Platform. Built with Python, Flask, Bootstrap 5, MongoDB, and Google Gemini AI.

## Features
- **Multi-tenant Architecture:** Data isolation per organization.
- **RBAC:** Admin and Recruiter roles.
- **Disposable Email Validation:** Prevents temporary emails during registration.
- **AI-Powered Resume Parsing:** Bulk upload PDFs and extract candidate details using Gemini.
- **Matching Engine:** Deterministic scoring of candidates against job requirements.
- **AI Match Explanation:** Gemini explains the calculated match score.
- **Hiring Pipeline:** Kanban board to manage applications.
- **Analytics Dashboard:** Real-time charts with Chart.js.

## Prerequisites
- Python 3.9+
- MongoDB instance (local or Atlas)
- Google Gemini API Key

## Setup Instructions

1. **Clone & Environment**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Configuration**
   Copy `.env.example` to `.env` and fill in the values:
   ```env
   MONGO_URI=mongodb://localhost:27017/hiregenie_ai
   JWT_SECRET_KEY=your_secret_key
   SECRET_KEY=flask_secret_key
   GEMINI_API_KEY=your_gemini_api_key
   ```

3. **Run the Application**
   ```bash
   python app.py
   ```
   The application will start on `http://localhost:5000`.

## Testing Flow
1. Go to `http://localhost:5000/register`.
2. Register a new company (using a non-disposable email).
3. Log in to access the Dashboard.
4. Go to **Jobs** and create a new Job (e.g., Python Developer, skills: Python, Flask).
5. Go to **Candidates**, click "Bulk Upload Resumes" and select a sample PDF resume.
6. Once uploaded and parsed by AI, click **Match** next to the candidate in the table.
7. Go to **Hiring Pipeline** to move the candidate through the stages.
8. View the updated stats on the **Dashboard**.

## Tech Stack
- **Backend:** Flask, Flask-RESTful, Flask-JWT-Extended, PyMongo, PyPDF2
- **Frontend:** Vanilla JS, Bootstrap 5, Chart.js
- **Database:** MongoDB
- **AI:** Google Generative AI (Gemini 1.5 Flash)
