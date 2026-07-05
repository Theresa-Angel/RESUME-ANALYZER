import os
import re
import io
import json
import uuid
import random
import datetime
from pathlib import Path

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, jsonify, send_file
)
from dotenv import load_dotenv
import pdfplumber
import docx

# ─── Load env vars ────────────────────────────────────────────────────────────
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
HAS_API_KEY = bool(GEMINI_API_KEY)

# ─── Flask App ────────────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "resumeintellect-secret-2026")

UPLOAD_FOLDER = Path(__file__).parent / "uploads"
UPLOAD_FOLDER.mkdir(exist_ok=True)

HISTORY_FILE = UPLOAD_FOLDER / "history.json"
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
ALLOWED_EXTENSIONS = {"pdf", "docx"}


# ─── Helpers ──────────────────────────────────────────────────────────────────

def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def extract_text_from_pdf(file_bytes: bytes) -> str:
    text = ""
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            text += (page.extract_text() or "") + "\n"
    return text.strip()


def extract_text_from_docx(file_bytes: bytes) -> str:
    doc = docx.Document(io.BytesIO(file_bytes))
    return "\n".join(p.text for p in doc.paragraphs).strip()


def parse_resume_text(text: str) -> dict:
    """Rudimentary regex-based parser to extract structured info from raw text."""
    name = "Candidate"
    email_match = re.search(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", text, re.I)
    email = email_match.group(0) if email_match else "Not Found"
    phone_match = re.search(r"(\+?\d[\d\s\-().]{7,}\d)", text)
    phone = phone_match.group(0).strip() if phone_match else "Not Found"

    # Attempt to grab a name from the first non-empty line
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if lines:
        candidate = lines[0]
        if len(candidate.split()) <= 5 and "@" not in candidate:
            name = candidate

    # Skill keywords catalogue
    skill_keywords = [
        "Python", "Java", "JavaScript", "TypeScript", "C++", "C#", "Go", "Rust",
        "SQL", "MySQL", "PostgreSQL", "MongoDB", "Redis", "SQLite",
        "HTML", "CSS", "React", "Vue", "Angular", "Next.js", "Node.js", "Express",
        "Flask", "Django", "FastAPI", "Spring Boot", "Laravel",
        "AWS", "Azure", "GCP", "Docker", "Kubernetes", "Terraform",
        "Git", "CI/CD", "Linux", "REST API", "GraphQL",
        "Machine Learning", "TensorFlow", "PyTorch", "Scikit-learn", "Pandas",
        "NumPy", "Data Analysis", "Deep Learning", "NLP", "Computer Vision",
        "Excel", "Power BI", "Tableau", "Figma", "Photoshop",
        "Agile", "Scrum", "JIRA", "Confluence", "Selenium", "Pytest",
    ]
    text_lower = text.lower()
    skills = [s for s in skill_keywords if s.lower() in text_lower]

    # Rough section extraction
    education, experience, projects, certifications = [], [], [], []

    edu_pattern = re.compile(
        r"(b\.?sc|m\.?sc|b\.?tech|m\.?tech|bachelor|master|ph\.?d|mba|b\.?e|m\.?e|degree|university|college|institute)",
        re.I
    )
    exp_pattern = re.compile(r"(engineer|developer|analyst|intern|manager|lead|architect|consultant)", re.I)
    proj_pattern = re.compile(r"(project|developed|built|created|designed|implemented)", re.I)
    cert_pattern = re.compile(r"(certified|certification|certificate|aws certified|google cloud|microsoft certified)", re.I)

    for line in lines[1:]:
        if edu_pattern.search(line) and len(line) < 200:
            education.append(line)
        elif exp_pattern.search(line) and len(line) < 200:
            experience.append(line)
        elif proj_pattern.search(line) and len(line) < 200:
            projects.append(line)
        elif cert_pattern.search(line) and len(line) < 200:
            certifications.append(line)

    return {
        "name": name,
        "email": email,
        "phone": phone,
        "skills": skills[:30],
        "education": education[:6],
        "experience": experience[:8],
        "projects": projects[:6],
        "certifications": certifications[:5],
    }


# ─── Gemini AI Analysis ───────────────────────────────────────────────────────

def analyze_with_gemini(resume_text: str, job_description: str = "") -> dict:
    """Call Gemini API for in-depth resume analysis. Returns structured dict."""
    import google.generativeai as genai

    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel("gemini-1.5-flash")

    jd_block = f"\n\nJob Description:\n{job_description}" if job_description.strip() else ""

    prompt = f"""You are an expert ATS (Applicant Tracking System) resume analyzer and career coach.
Analyze the following resume text and return a JSON object with EXACTLY these keys:

{{
  "ats_score": <integer 0-100>,
  "skill_match_percentage": <integer 0-100>,
  "completeness_percentage": <integer 0-100>,
  "readability_score": <integer 0-100>,
  "strengths": [<list of 3-5 strength strings>],
  "weaknesses": [<list of 3-5 weakness strings>],
  "missing_skills_technical": [<list of up to 8 missing technical skill strings>],
  "missing_skills_soft": [<list of up to 5 soft skill strings>],
  "recommended_keywords": [<list of 8-12 ATS keyword strings>],
  "formatting_suggestions": [<list of 3-5 formatting suggestion strings>],
  "grammar_suggestions": [<list of 2-4 grammar/language suggestion strings>],
  "recommended_certifications": [<list of 2-4 certification recommendation strings>],
  "recommended_projects": [<list of 2-3 project idea strings>],
  "career_objective": "<single tailored career objective string>",
  "overall_feedback": "<comprehensive 3-4 sentence overall recruiter feedback paragraph>",
  "industry_suggestions": [<list of 3-5 industry-specific advice strings>],
  "job_compatibility": {{
    "match_percentage": <integer 0-100 or null if no JD provided>,
    "compatibility_feedback": "<string or null>",
    "missing_required_keywords": [<list of strings or empty list>]
  }}
}}

Resume Text:
{resume_text[:6000]}{jd_block}

Return ONLY valid JSON. No markdown fences, no extra text."""

    response = model.generate_content(prompt)
    raw = response.text.strip()

    # Strip possible markdown code fences
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-zA-Z]*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw)

    return json.loads(raw)


# ─── Mock Analysis (Demo Mode) ────────────────────────────────────────────────

def generate_mock_analysis(extracted: dict, job_description: str = "") -> dict:
    """Returns a plausible mock analysis when no API key is configured."""
    skills_count = len(extracted.get("skills", []))
    exp_count = len(extracted.get("experience", []))
    edu_count = len(extracted.get("education", []))
    cert_count = len(extracted.get("certifications", []))

    ats = min(95, max(38, 40 + skills_count * 3 + exp_count * 4 + edu_count * 2 + cert_count * 3 + random.randint(-5, 10)))
    skill_match = min(95, max(30, ats - random.randint(0, 15)))
    completeness = min(98, max(40, ats + random.randint(-5, 12)))
    readability = min(95, max(50, ats + random.randint(-8, 10)))

    job_compat = {"match_percentage": None, "compatibility_feedback": None, "missing_required_keywords": []}
    if job_description.strip():
        jd_words = set(re.findall(r"\b[a-zA-Z]{4,}\b", job_description.lower()))
        resume_words = set(re.findall(r"\b[a-zA-Z]{4,}\b", " ".join(extracted.get("skills", [])).lower()))
        common = jd_words & resume_words
        match_pct = min(95, int(len(common) / max(len(jd_words), 1) * 100) + random.randint(5, 25))
        job_compat = {
            "match_percentage": match_pct,
            "compatibility_feedback": (
                f"Your resume aligns well with several requirements in the job posting. "
                f"You match approximately {match_pct}% of the identified keywords. "
                f"Strengthening the missing keywords below can further boost compatibility."
            ),
            "missing_required_keywords": list(jd_words - resume_words)[:8] if jd_words - resume_words else []
        }

    return {
        "ats_score": ats,
        "skill_match_percentage": skill_match,
        "completeness_percentage": completeness,
        "readability_score": readability,
        "strengths": [
            f"Strong technical profile with {skills_count} identified skills",
            "Clean and structured document layout detected",
            "Education credentials clearly presented" if edu_count else "Professional summary is concise",
            "Relevant experience entries identified" if exp_count else "Projects demonstrate practical capability",
            "Good use of action verbs in descriptions",
        ],
        "weaknesses": [
            "Quantified metrics and achievements are sparse",
            "LinkedIn / GitHub profile links not prominently placed",
            "Summary/objective section could be more targeted",
            "Consider adding more industry-specific keywords",
        ],
        "missing_skills_technical": ["Docker", "Kubernetes", "CI/CD Pipeline", "REST API Design", "Cloud (AWS/GCP/Azure)"],
        "missing_skills_soft": ["Leadership", "Cross-functional Collaboration", "Technical Writing"],
        "recommended_keywords": [
            "Agile Methodology", "System Design", "Microservices", "DevOps",
            "Data Structures", "Scalability", "API Integration", "Test-Driven Development",
            "Code Review", "Version Control", "Performance Optimization"
        ],
        "formatting_suggestions": [
            "Use consistent bullet point style throughout all sections",
            "Ensure section headings use the same font weight and size",
            "Keep margins uniform (0.75\"-1\" recommended for ATS parsers)",
            "Avoid tables and columns — ATS often struggles to parse them",
        ],
        "grammar_suggestions": [
            "Begin each bullet point with a strong past-tense action verb",
            "Avoid first-person pronouns (I, my, me) in all sections",
        ],
        "recommended_certifications": [
            "AWS Certified Solutions Architect – Associate",
            "Google Professional Cloud Developer",
            "Docker Certified Associate",
            "Microsoft Azure Fundamentals (AZ-900)",
        ],
        "recommended_projects": [
            "Build a full-stack CRUD application with REST API and cloud deployment",
            "Create an automated CI/CD pipeline using GitHub Actions and Docker",
            "Develop a personal portfolio site with dark mode and responsive design",
        ],
        "career_objective": (
            f"Results-driven professional with expertise in {', '.join(extracted.get('skills', ['software development'])[:3])}, "
            f"seeking a challenging role where I can leverage my technical skills to deliver impactful solutions "
            f"and contribute to organizational growth through innovative engineering practices."
        ),
        "overall_feedback": (
            f"This resume demonstrates a solid technical foundation with {skills_count} identified skills "
            f"and achieves an ATS score of {ats}/100. The document structure is adequate but could benefit from "
            f"stronger quantification of achievements and more targeted keyword optimization. "
            f"Adding certifications and measurable impact metrics will significantly elevate recruiter appeal."
        ),
        "industry_suggestions": [
            "Tailor your resume for each specific job application using the posted JD keywords",
            "Add a 'GitHub' or portfolio link with live projects in the contact header",
            "Include metrics: 'Improved performance by 30%' is more compelling than 'Improved performance'",
            "Keep the resume to 1 page if under 5 years experience, 2 pages maximum otherwise",
            "Use a modern, single-column ATS-friendly template for maximum parse accuracy",
        ],
        "job_compatibility": job_compat,
        "is_demo": True,
    }


# ─── History Persistence ───────────────────────────────────────────────────────

def load_history() -> list:
    if HISTORY_FILE.exists():
        try:
            return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []


def save_history(history: list):
    HISTORY_FILE.write_text(json.dumps(history, indent=2), encoding="utf-8")


def add_to_history(entry_id: str, name: str, filename: str, score: int):
    history = load_history()
    # Check for duplicate filename (previous version comparison)
    previous = next((h for h in history if h["filename"] == filename), None)

    history.insert(0, {
        "id": entry_id,
        "name": name,
        "filename": filename,
        "score": score,
        "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    })

    # Keep last 20 entries
    save_history(history[:20])
    return previous


# ─── PDF Report Generation ────────────────────────────────────────────────────

def generate_pdf_report(analysis: dict) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
    )

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        rightMargin=2*cm, leftMargin=2*cm, topMargin=2*cm, bottomMargin=2*cm
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("Title", parent=styles["Heading1"], fontSize=20, textColor=colors.HexColor("#6366f1"), spaceAfter=6)
    h2_style = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=13, textColor=colors.HexColor("#334155"), spaceBefore=14, spaceAfter=4)
    body_style = ParagraphStyle("Body", parent=styles["Normal"], fontSize=10, leading=14)
    tag_style = ParagraphStyle("Tag", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#6366f1"))

    ex = analysis.get("extracted_data", {})
    story = []

    story.append(Paragraph("Resume Analyzer – ATS Analysis Report", title_style))
    story.append(Paragraph(f"Generated: {datetime.datetime.now().strftime('%B %d, %Y at %H:%M')}", body_style))
    story.append(HRFlowable(width="100%", color=colors.HexColor("#e2e8f0"), spaceAfter=10))

    # Candidate info
    story.append(Paragraph(f"Candidate: <b>{ex.get('name', 'N/A')}</b>", body_style))
    story.append(Paragraph(f"Email: {ex.get('email', 'N/A')}   |   Phone: {ex.get('phone', 'N/A')}", body_style))
    story.append(Spacer(1, 10))

    # Scores table
    score_data = [
        ["Metric", "Score"],
        ["ATS Overall Score", f"{analysis.get('ats_score', 0)}/100"],
        ["Keyword / Skill Match", f"{analysis.get('skill_match_percentage', 0)}%"],
        ["Profile Completeness", f"{analysis.get('completeness_percentage', 0)}%"],
        ["Layout & Readability", f"{analysis.get('readability_score', 0)}%"],
    ]
    t = Table(score_data, colWidths=[10*cm, 5*cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6366f1")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#f8fafc"), colors.white]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("ALIGN", (1, 0), (1, -1), "CENTER"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t)
    story.append(Spacer(1, 12))

    # Sections
    def add_list_section(title, items, prefix="• "):
        if items:
            story.append(Paragraph(title, h2_style))
            for item in items:
                story.append(Paragraph(f"{prefix}{item}", body_style))
            story.append(Spacer(1, 6))

    add_list_section("Key Strengths", analysis.get("strengths", []), "✔ ")
    add_list_section("Weaknesses & Gaps", analysis.get("weaknesses", []), "✘ ")
    add_list_section("Missing Technical Skills", analysis.get("missing_skills_technical", []))
    add_list_section("Suggested Soft Skills", analysis.get("missing_skills_soft", []), "✦ ")
    add_list_section("Recommended ATS Keywords", analysis.get("recommended_keywords", []))
    add_list_section("Formatting Suggestions", analysis.get("formatting_suggestions", []), "# ")
    add_list_section("Grammar / Language Tips", analysis.get("grammar_suggestions", []), "✎ ")
    add_list_section("Recommended Certifications", analysis.get("recommended_certifications", []), "🎓 ")
    add_list_section("Suggested Projects", analysis.get("recommended_projects", []), "💻 ")

    if analysis.get("career_objective"):
        story.append(Paragraph("AI-Optimized Career Objective", h2_style))
        story.append(Paragraph(f'"{analysis["career_objective"]}"', body_style))
        story.append(Spacer(1, 6))

    if analysis.get("overall_feedback"):
        story.append(Paragraph("Overall Recruiter Feedback", h2_style))
        story.append(Paragraph(analysis["overall_feedback"], body_style))
        story.append(Spacer(1, 6))

    add_list_section("Industry-Specific Advice", analysis.get("industry_suggestions", []))

    doc.build(story)
    return buf.getvalue()


# ─── Routes ───────────────────────────────────────────────────────────────────

@app.route("/", methods=["GET"])
def index():
    history = load_history()
    return render_template("index.html", has_api_key=HAS_API_KEY, history=history[:10])


@app.route("/analyze", methods=["POST"])
def analyze():
    """AJAX endpoint: receives resume file + optional JD, runs analysis, stores in session."""
    if "resume" not in request.files:
        return jsonify({"error": "No resume file provided."}), 400

    file = request.files["resume"]
    job_description = request.form.get("job_description", "").strip()

    if not file.filename or not allowed_file(file.filename):
        return jsonify({"error": "Invalid file type. Please upload a PDF or DOCX file."}), 400

    file_bytes = file.read()
    if len(file_bytes) > MAX_FILE_SIZE:
        return jsonify({"error": "File is too large. Maximum size is 10MB."}), 400

    # Extract text
    ext = file.filename.rsplit(".", 1)[1].lower()
    try:
        if ext == "pdf":
            raw_text = extract_text_from_pdf(file_bytes)
        else:
            raw_text = extract_text_from_docx(file_bytes)
    except Exception as e:
        return jsonify({"error": f"Failed to parse file: {str(e)}"}), 500

    if not raw_text.strip():
        return jsonify({"error": "Could not extract text from file. The document may be image-based or corrupted."}), 400

    # Parse
    extracted = parse_resume_text(raw_text)

    # Analyze
    try:
        if HAS_API_KEY:
            ai_result = analyze_with_gemini(raw_text, job_description)
            ai_result["is_demo"] = False
        else:
            ai_result = generate_mock_analysis(extracted, job_description)
    except Exception as e:
        # Fall back to mock on API failure
        ai_result = generate_mock_analysis(extracted, job_description)
        ai_result["is_demo"] = True

    # Merge extracted data into result
    ai_result["extracted_data"] = extracted

    # History version comparison
    entry_id = str(uuid.uuid4())
    previous = add_to_history(entry_id, extracted["name"], file.filename, ai_result.get("ats_score", 0))
    if previous:
        ai_result["previous_version"] = previous
    else:
        ai_result["previous_version"] = None

    # Store in session for /result page
    session["last_analysis"] = ai_result
    session["last_entry_id"] = entry_id

    return jsonify({"success": True, "redirect": "/result"})


@app.route("/result", methods=["GET"])
def result():
    analysis = session.get("last_analysis")
    if not analysis:
        flash("No analysis found. Please upload a resume first.", "error")
        return redirect(url_for("index"))
    return render_template("result.html", analysis=analysis)


@app.route("/history/<entry_id>", methods=["GET"])
def history_detail(entry_id):
    """Show a previous analysis — in this implementation we redirect to index
    since we only keep the latest analysis in session for simplicity."""
    flash("Historical report replay is not available in this session. Please re-upload the resume.", "error")
    return redirect(url_for("index"))


@app.route("/download-report", methods=["GET"])
def download_report():
    analysis = session.get("last_analysis")
    if not analysis:
        flash("No analysis to download. Please upload a resume first.", "error")
        return redirect(url_for("index"))

    try:
        pdf_bytes = generate_pdf_report(analysis)
        name = analysis.get("extracted_data", {}).get("name", "candidate").replace(" ", "_")
        filename = f"ATS_Report_{name}_{datetime.datetime.now().strftime('%Y%m%d')}.pdf"
        return send_file(
            io.BytesIO(pdf_bytes),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=filename
        )
    except Exception as e:
        flash(f"Failed to generate PDF report: {str(e)}", "error")
        return redirect(url_for("result"))


# ─── Entry point ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  Resume Analyzer – AI Resume Analyzer")
    print(f"  Mode: {'LIVE (Gemini AI)' if HAS_API_KEY else 'DEMO (Mock Analysis)'}")
    print("  URL:  http://127.0.0.1:5000")
    print("=" * 60)
    app.run(debug=True, host="0.0.0.0", port=5000)
