# 📄 Resume Analyzer

An AI-powered ATS resume analyzer built with Flask and Google Gemini AI.

## Features

- 📤 Upload PDF or DOCX resumes
- 🤖 AI-powered ATS score analysis (via Gemini 1.5 Flash)
- 📊 Skill gap analysis with present vs. missing skills
- 💡 Actionable improvement suggestions
- 📝 PDF report download
- 🌙 Dark/Light mode toggle
- 📜 Analysis history sidebar

## Setup (Local)

```bash
# Clone the repo
git clone https://github.com/YOUR_USERNAME/resume-analyzer.git
cd resume-analyzer

# Create virtual environment
python -m venv venv
venv\Scripts\activate   # Windows
# source venv/bin/activate  # Mac/Linux

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env and add your GEMINI_API_KEY

# Run
python app.py
```

## Environment Variables

Create a `.env` file:

```
GEMINI_API_KEY=your_gemini_api_key_here
SECRET_KEY=your_secret_key_here
```

Get a free Gemini API key at [Google AI Studio](https://aistudio.google.com/app/apikey).

## Tech Stack

- **Backend:** Python, Flask
- **AI:** Google Gemini 1.5 Flash
- **PDF Parsing:** pdfplumber, python-docx
- **PDF Generation:** ReportLab
- **Frontend:** Vanilla HTML/CSS/JS

## Deploy

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com)

Set `GEMINI_API_KEY` in Render's environment variables dashboard.
