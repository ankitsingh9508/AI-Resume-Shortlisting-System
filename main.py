
import os
import re
import uuid
import json
import csv
import sqlite3

from io import StringIO
from pathlib import Path
from typing import Annotated

import auth

from fastapi import (
    FastAPI,
    UploadFile,
    File,
    Form,
    HTTPException,
    Request
)

from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi

from fastapi.responses import (
    FileResponse,
    RedirectResponse,
    StreamingResponse
)

from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from pydantic import BaseModel, Field

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from resume_extractor import extract_resume_text as extract_resume_file_text


# =====================================================
# CONFIGURATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parent

DB_PATH = BASE_DIR / "candidates.db"
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "Templates"
UPLOAD_DIR = BASE_DIR / "uploads" / "resumes"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = 5 * 1024 * 1024
MAX_RESUMES = 5000

ENVIRONMENT = os.getenv("ENVIRONMENT", "development")

SESSION_SECRET = os.getenv("SESSION_SECRET")

if not SESSION_SECRET:
    if ENVIRONMENT == "production":
        raise RuntimeError(
            "SESSION_SECRET must be configured in production."
        )

    SESSION_SECRET = "local-development-secret-change-before-deployment"


# =====================================================
# FASTAPI APPLICATION
# =====================================================

app = FastAPI(
    title="AI-Powered Resume Shortlisting System",
    description="AI Resume Screening and Candidate Management",
    version="6.0.0"
)


# =====================================================
# SESSION MIDDLEWARE
# =====================================================

app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    same_site="lax",
    https_only=(ENVIRONMENT == "production"),
    max_age=60 * 60
)


# =====================================================
# CORS
# =====================================================

allowed_origins = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]

if allowed_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"]
    )


# =====================================================
# ROUTERS AND STATIC FILES
# =====================================================

app.include_router(auth.router)

app.mount(
    "/static",
    StaticFiles(directory=STATIC_DIR),
    name="static"
)


# =====================================================
# SECURITY HEADERS
# =====================================================

@app.middleware("http")
async def security_headers(request: Request, call_next):

    response = await call_next(request)

    protected_paths = (
        "/",
        "/login",
        "/hr-dashboard",
        "/screening",
        "/candidates",
        "/screening-history",
        "/export-candidates",
        "/analyze-resume",
        "/rank-resumes",
        "/profile",
        "/change-password"
    )

    is_protected = any(
        request.url.path == path
        or request.url.path.startswith(path + "/")
        for path in protected_paths
    )

    if is_protected or request.url.path == "/logout":

        response.headers["Cache-Control"] = (
            "no-store, no-cache, must-revalidate, private"
        )

        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    return response


# =====================================================
# SKILL DATABASE
# =====================================================

SKILLS = [
    # IT AND PROGRAMMING
    "python", "java", "c++", "c", "javascript",
    "typescript", "react", "node.js", "html", "css",
    "sql", "mongodb", "mysql", "postgresql",
    "fastapi", "flask", "django", "api",
    "machine learning", "deep learning",
    "data science", "data analysis",
    "artificial intelligence", "pandas", "numpy",
    "scikit-learn", "tensorflow", "pytorch",
    "power bi", "tableau", "excel",
    "git", "github", "docker", "aws",
    "azure", "linux", "rest api",

    # BUSINESS AND MANAGEMENT
    "business administration", "business development",
    "business analysis", "management",
    "project management", "team management",
    "strategic planning", "operations management",
    "market research", "business strategy",
    "client relationship", "customer relationship",
    "crm", "sales", "marketing",
    "digital marketing", "seo", "social media marketing",
    "financial analysis", "financial reporting",
    "accounting", "bookkeeping", "tally",
    "gst", "taxation", "auditing",
    "budgeting", "payroll", "invoicing",

    # BANKING AND FINANCE
    "banking", "retail banking", "investment banking",
    "loan processing", "credit analysis",
    "risk management", "compliance",
    "kyc", "aml", "bank reconciliation",
    "financial modelling", "portfolio management",

    # HOTEL AND HOSPITALITY
    "hotel management", "hospitality",
    "front office", "housekeeping",
    "food and beverage", "food service",
    "guest relations", "reservation management",
    "event management", "customer service",
    "hotel operations", "restaurant management",

    # GENERAL PROFESSIONAL SKILLS
    "communication", "leadership", "teamwork",
    "problem solving", "time management",
    "critical thinking", "adaptability",
    "presentation", "negotiation",
    "decision making", "interpersonal skills"
]


# =====================================================
# DATABASE INITIALIZATION
# =====================================================

def init_db():

    with sqlite3.connect(DB_PATH) as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS candidates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                filename TEXT NOT NULL,
                match_score REAL,
                text_similarity_score REAL,
                matched_skills TEXT,
                missing_skills TEXT,
                resume_skills TEXT,
                recommendation TEXT,
                status TEXT DEFAULT 'Pending',
                resume_path TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS screening_batches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(candidates)"
            ).fetchall()
        }

        migrations = {
            "user_id": "INTEGER",
            "status": "TEXT DEFAULT 'Pending'",
            "resume_path": "TEXT",
            "batch_id": "INTEGER",
            "ai_summary": "TEXT",
            "candidate_profile": "TEXT"
        }

        for column, definition in migrations.items():

            if column not in columns:

                conn.execute(
                    f"ALTER TABLE candidates ADD COLUMN {column} {definition}"
                )

        conn.execute("""
            INSERT INTO screening_batches (user_id, created_at)
            SELECT user_id, MIN(created_at)
            FROM candidates
            WHERE batch_id IS NULL
              AND user_id IS NOT NULL
            GROUP BY user_id, DATE(created_at)
        """)

        conn.execute("""
            UPDATE candidates
            SET batch_id = (
                SELECT sb.id
                FROM screening_batches sb
                WHERE sb.user_id = candidates.user_id
                  AND DATE(sb.created_at) = DATE(candidates.created_at)
                ORDER BY sb.id DESC
                LIMIT 1
            )
            WHERE batch_id IS NULL
              AND user_id IS NOT NULL
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_candidates_batch_id
            ON candidates(batch_id)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_candidates_user_id
            ON candidates(user_id)
        """)


init_db()


# =====================================================
# INTERVIEW QUESTION REQUEST MODEL
# =====================================================

class InterviewQuestionRequest(BaseModel):
    candidate_id: int = Field(gt=0)
    job_description: str = Field(default="", max_length=20000)


# =====================================================
# AUTHENTICATION
# =====================================================

def require_login(request: Request):

    user = request.session.get("user")

    if not isinstance(user, dict):
        raise HTTPException(
            status_code=401,
            detail="Please login first."
        )

    user_id = user.get("id")

    if not isinstance(user_id, int) or user_id <= 0:

        request.session.clear()

        raise HTTPException(
            status_code=401,
            detail="Invalid session. Please login again."
        )

    with sqlite3.connect(DB_PATH) as conn:

        account = conn.execute(
            "SELECT id FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()

    if account is None:

        request.session.clear()

        raise HTTPException(
            status_code=401,
            detail="Account not found. Please login again."
        )

    return user


# =====================================================
# HOME PAGE
# =====================================================

@app.get("/")
def home(request: Request):

    user = request.session.get("user")

    if isinstance(user, dict) and user.get("id"):
        return RedirectResponse("/hr-dashboard", status_code=303)

    return RedirectResponse("/login", status_code=303)


# =====================================================
# LOGIN PAGE
# =====================================================

@app.get("/login")
def login_page(request: Request):

    user = request.session.get("user")

    if isinstance(user, dict) and user.get("id"):
        return RedirectResponse("/hr-dashboard", status_code=303)

    return FileResponse(TEMPLATES_DIR / "auth.html")


# =====================================================
# HR DASHBOARD
# =====================================================

@app.get("/hr-dashboard")
def hr_dashboard(request: Request):

    try:
        require_login(request)

    except HTTPException:
        return RedirectResponse("/login", status_code=303)

    return FileResponse(TEMPLATES_DIR / "hr_dashboard.html")


# =====================================================
# SCREENING PAGE
# =====================================================

@app.get("/screening")
def screening_page(request: Request):

    try:
        require_login(request)

    except HTTPException:
        return RedirectResponse("/login", status_code=303)

    return FileResponse(TEMPLATES_DIR / "index.html")


# =====================================================
# LOGOUT
# =====================================================

@app.get("/logout")
def logout(request: Request):

    request.session.clear()

    return RedirectResponse("/login", status_code=303)


# =====================================================
# HEALTH CHECK
# =====================================================

@app.get("/health")
def health():

    return {
        "status": "healthy",
        "application": app.title,
        "version": app.version
    }


# =====================================================
# SKILL DETECTION
# =====================================================

def find_skills(text: str):

    text = (text or "").lower()

    found = []

    for skill in SKILLS:

        pattern = r"(?<!\w)" + re.escape(skill) + r"(?!\w)"

        if re.search(pattern, text):
            found.append(skill)

    return found


# =====================================================
# RESUME EXTRACTION
# =====================================================

def extract_resume_text(content: bytes, filename: str):

    return extract_resume_file_text(content, filename)


# =====================================================
# AI RESUME ANALYSIS
# =====================================================

def analyze_text(resume_text: str, job_description: str):

    resume_skills = find_skills(resume_text)
    required_skills = find_skills(job_description)

    matched_skills = [
        skill for skill in required_skills
        if skill in resume_skills
    ]

    missing_skills = [
        skill for skill in required_skills
        if skill not in resume_skills
    ]

    match_score = (
        round(
            len(matched_skills) / len(required_skills) * 100,
            2
        )
        if required_skills else 0.0
    )

    try:

        vectorizer = TfidfVectorizer(stop_words="english")

        matrix = vectorizer.fit_transform([
            job_description,
            resume_text
        ])

        similarity = cosine_similarity(
            matrix[0:1],
            matrix[1:2]
        )[0][0]

        text_similarity_score = round(
            float(similarity) * 100,
            2
        )

    except ValueError:
        text_similarity_score = 0.0

    if not required_skills:

        recommendation = (
            "No supported skills detected. Manual review required."
        )

    elif match_score >= 70:

        recommendation = (
            "High skill match - Review recommended."
        )

    elif match_score >= 40:

        recommendation = (
            "Moderate skill match - Manual review recommended."
        )

    else:

        recommendation = (
            "Low skill match - Manual review recommended."
        )

    return {
        "match_score": match_score,
        "text_similarity_score": text_similarity_score,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "resume_skills": resume_skills,
        "required_skills": required_skills,
        "recommendation": recommendation
    }


# =====================================================
# AI CANDIDATE SUMMARY
# =====================================================

def generate_candidate_summary(resume_text: str, result: dict):

    matched = result.get("matched_skills", [])
    missing = result.get("missing_skills", [])
    score = result.get("match_score", 0)

    if matched:
        strengths = ", ".join(matched[:6])
        strength_line = f"Relevant skills found: {strengths}."
    else:
        strength_line = (
            "No supported job-related skills were detected."
        )

    if missing:
        gaps = ", ".join(missing[:6])
        gap_line = f"Job-description skills not found: {gaps}."
    else:
        gap_line = (
            "All supported skills detected in the job description were found."
        )

    text = " ".join((resume_text or "").split())

    if len(text) > 420:
        text = text[:420].rsplit(" ", 1)[0] + "..."

    if score >= 70:
        assessment = "Strong skills overlap; HR review is recommended."
    elif score >= 40:
        assessment = "Partial skills overlap; manual review is recommended."
    else:
        assessment = "Limited detected skills overlap; manual review is recommended."

    overview = (
        f"Resume text overview: {text}"
        if text else "No readable resume overview is available."
    )

    return (
        f"{assessment} {strength_line} "
        f"{gap_line} {overview}"
    )


# =====================================================
# CREATE SCREENING BATCH
# =====================================================

def create_screening_batch(user_id: int):

    with sqlite3.connect(DB_PATH) as conn:

        cursor = conn.execute(
            "INSERT INTO screening_batches (user_id) VALUES (?)",
            (user_id,)
        )

        return cursor.lastrowid


# =====================================================
# SAVE CANDIDATE
# =====================================================

def save_candidate(
    result: dict,
    user_id: int,
    resume_content: bytes,
    batch_id: int
):

    original_filename = Path(
        result.get("filename", "resume.pdf")
    ).name

    extension = Path(original_filename).suffix.lower()

    if extension not in [".pdf", ".docx"]:
        raise ValueError("Only PDF and DOCX files are supported.")

    user_folder = UPLOAD_DIR / str(user_id)
    user_folder.mkdir(parents=True, exist_ok=True)

    saved_filename = uuid.uuid4().hex + extension
    resume_path = user_folder / saved_filename

    resume_path.write_bytes(resume_content)

    candidate_profile = result.get("profile", {})

    try:

        with sqlite3.connect(DB_PATH) as conn:

            cursor = conn.execute("""
                INSERT INTO candidates (
                    user_id,
                    batch_id,
                    filename,
                    match_score,
                    text_similarity_score,
                    matched_skills,
                    missing_skills,
                    resume_skills,
                    recommendation,
                    status,
                    resume_path,
                    ai_summary,
                    candidate_profile
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?, ?, ?)
            """, (
                user_id,
                batch_id,
                original_filename,
                result["match_score"],
                result["text_similarity_score"],
                ", ".join(result["matched_skills"]),
                ", ".join(result["missing_skills"]),
                ", ".join(result["resume_skills"]),
                result["recommendation"],
                str(resume_path),
                result.get("ai_summary", ""),
                json.dumps(candidate_profile, ensure_ascii=False)
            ))

            return cursor.lastrowid

    except Exception:
        resume_path.unlink(missing_ok=True)
        raise


# =====================================================
# PROCESS RESUME
# =====================================================

async def process_resume(file: UploadFile):

    filename = Path(
        file.filename or "unknown.pdf"
    ).name

    extension = Path(filename).suffix.lower()

    if extension not in [".pdf", ".docx"]:
        raise ValueError(
            "Only PDF and DOCX files are supported."
        )

    content = await file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise ValueError("Uploaded file is empty.")

    if len(content) > MAX_FILE_SIZE:
        raise ValueError("Resume size must be less than 5 MB.")

    extracted = extract_resume_text(content, filename)

    return {
        "filename": filename,
        "resume_text": extracted["text"],
        "profile": extracted["profile"],
        "file_type": extracted["file_type"],
        "resume_content": content
    }


# =====================================================
# ANALYZE SINGLE RESUME
# =====================================================

@app.post("/analyze-resume")
async def analyze_resume(
    request: Request,
    file: Annotated[UploadFile, File(...)],
    job_description: Annotated[str, Form(...)]
):

    require_login(request)

    try:

        if not job_description.strip():
            raise HTTPException(
                status_code=400,
                detail="Job description is required."
            )

        if len(job_description) > 20000:
            raise HTTPException(
                status_code=400,
                detail="Job description is too long."
            )

        processed = await process_resume(file)

        result = analyze_text(
            processed["resume_text"],
            job_description
        )

        result["ai_summary"] = generate_candidate_summary(
            processed["resume_text"],
            result
        )

        result["profile"] = processed["profile"]

        return {
            "filename": processed["filename"],
            **result
        }

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    finally:
        await file.close()


# =====================================================
# RANK MULTIPLE RESUMES
# =====================================================

@app.post("/rank-resumes")
async def rank_resumes(
    request: Request,
    files: Annotated[list[UploadFile], File(...)],
    job_description: Annotated[str, Form(...)]
):

    user = require_login(request)

    if not job_description.strip():
        raise HTTPException(
            status_code=400,
            detail="Job description is required."
        )

    if len(job_description) > 20000:
        raise HTTPException(
            status_code=400,
            detail="Job description is too long."
        )

    if not files:
        raise HTTPException(
            status_code=400,
            detail="Upload at least one resume."
        )

    if len(files) > MAX_RESUMES:
        raise HTTPException(
            status_code=400,
            detail=f"Maximum {MAX_RESUMES} resumes allowed."
        )

    results = []
    batch_id = None

    try:

        for file in files:

            try:

                processed = await process_resume(file)

                result = analyze_text(
                    processed["resume_text"],
                    job_description
                )

                result["ai_summary"] = generate_candidate_summary(
                    processed["resume_text"],
                    result
                )

                result["profile"] = processed["profile"]

                if batch_id is None:
                    batch_id = create_screening_batch(user["id"])

                candidate_id = save_candidate(
                    {
                        "filename": processed["filename"],
                        **result
                    },
                    user["id"],
                    processed["resume_content"],
                    batch_id
                )

                results.append({
                    "id": candidate_id,
                    "filename": processed["filename"],
                    "status": "success",
                    **result
                })

            except ValueError as error:

                results.append({
                    "filename": file.filename,
                    "status": "error",
                    "error": str(error)
                })

            except Exception as error:

                print(
                    "Resume processing error:",
                    repr(error)
                )

                results.append({
                    "filename": file.filename,
                    "status": "error",
                    "error": "Resume processing failed."
                })

            finally:
                await file.close()

        successful = [
            item for item in results
            if item["status"] == "success"
        ]

        successful.sort(
            key=lambda item: item["match_score"],
            reverse=True
        )

        for rank, item in enumerate(successful, start=1):
            item["rank"] = rank

        return {
            "batch_id": batch_id,
            "total_uploaded": len(files),
            "successfully_analyzed": len(successful),
            "failed": len(results) - len(successful),
            "ranking": successful,
            "errors": [
                item for item in results
                if item["status"] == "error"
            ],
            "note": (
                "AI scores are screening indicators, "
                "not final hiring decisions."
            )
        }

    finally:

        for file in files:

            if not file.file.closed:
                await file.close()


# =====================================================
# GET ALL CANDIDATES
# =====================================================

@app.get("/candidates")
def get_candidates(request: Request):

    user = require_login(request)

    with sqlite3.connect(DB_PATH) as conn:

        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT
                id,
                filename,
                match_score,
                text_similarity_score,
                matched_skills,
                missing_skills,
                resume_skills,
                recommendation,
                ai_summary,
                status,
                created_at,
                batch_id,
                candidate_profile
            FROM candidates
            WHERE user_id = ?
            ORDER BY id DESC
        """, (user["id"],)).fetchall()

    candidates = []

    for row in rows:

        candidate = dict(row)

        try:
            candidate["candidate_profile"] = json.loads(
                candidate.get("candidate_profile") or "{}"
            )
        except (json.JSONDecodeError, TypeError):
            candidate["candidate_profile"] = {}

        candidates.append(candidate)

    return {
        "total_candidates": len(candidates),
        "candidates": candidates
    }


# =====================================================
# GET CANDIDATE DETAILS
# =====================================================

@app.get("/candidates/{candidate_id}")
def get_candidate_details(
    candidate_id: int,
    request: Request
):

    user = require_login(request)

    with sqlite3.connect(DB_PATH) as conn:

        conn.row_factory = sqlite3.Row

        row = conn.execute("""
            SELECT *
            FROM candidates
            WHERE id = ? AND user_id = ?
        """, (
            candidate_id,
            user["id"]
        )).fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Candidate not found."
        )

    candidate = dict(row)

    for field in [
        "matched_skills",
        "missing_skills",
        "resume_skills"
    ]:

        candidate[field] = [
            item.strip()
            for item in (candidate[field] or "").split(",")
            if item.strip()
        ]

    try:
        candidate["candidate_profile"] = json.loads(
            candidate.get("candidate_profile") or "{}"
        )
    except (json.JSONDecodeError, TypeError):
        candidate["candidate_profile"] = {}

    candidate.pop("resume_path", None)

    return candidate


# =====================================================
# VIEW / DOWNLOAD RESUME
# =====================================================

@app.get("/candidates/{candidate_id}/resume")
def get_candidate_resume(
    candidate_id: int,
    request: Request,
    download: bool = False
):

    user = require_login(request)

    with sqlite3.connect(DB_PATH) as conn:

        row = conn.execute("""
            SELECT filename, resume_path
            FROM candidates
            WHERE id = ? AND user_id = ?
        """, (
            candidate_id,
            user["id"]
        )).fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Candidate not found."
        )

    filename, saved_path = row

    if not saved_path:
        raise HTTPException(
            status_code=404,
            detail="Resume is not available."
        )

    resume_path = Path(saved_path).resolve()
    user_folder = (UPLOAD_DIR / str(user["id"])).resolve()

    if (
        not resume_path.is_relative_to(user_folder)
        or not resume_path.is_file()
    ):
        raise HTTPException(
            status_code=404,
            detail="Resume file not found."
        )

    extension = resume_path.suffix.lower()

    mime_types = {
        ".pdf": "application/pdf",
        ".docx": (
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        )
    }

    media_type = mime_types.get(extension)

    if not media_type:
        raise HTTPException(
            status_code=400,
            detail="Unsupported resume format."
        )

    return FileResponse(
        path=resume_path,
        media_type=media_type,
        filename=Path(filename).name,
        content_disposition_type=(
            "attachment" if download else "inline"
        ),
        headers={"Cache-Control": "no-store, private"}
    )


# =====================================================
# UPDATE CANDIDATE STATUS
# =====================================================

@app.patch("/candidates/{candidate_id}/status")
def update_candidate_status(
    candidate_id: int,
    status: str,
    request: Request
):

    user = require_login(request)

    allowed_statuses = [
        "Pending",
        "Shortlisted",
        "Rejected"
    ]

    if status not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail="Invalid status."
        )

    with sqlite3.connect(DB_PATH) as conn:

        cursor = conn.execute("""
            UPDATE candidates
            SET status = ?
            WHERE id = ? AND user_id = ?
        """, (
            status,
            candidate_id,
            user["id"]
        ))

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Candidate not found."
            )

    return {
        "success": True,
        "candidate_id": candidate_id,
        "status": status
    }


# =====================================================
# SCREENING HISTORY
# =====================================================

@app.get("/screening-history")
def screening_history(request: Request):

    user = require_login(request)

    with sqlite3.connect(DB_PATH) as conn:

        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT
                sb.id AS batch_id,
                sb.created_at AS screening_date,
                COUNT(c.id) AS total_candidates,
                SUM(
                    CASE WHEN c.status = 'Shortlisted'
                    THEN 1 ELSE 0 END
                ) AS shortlisted,
                SUM(
                    CASE WHEN c.status = 'Pending'
                    THEN 1 ELSE 0 END
                ) AS pending,
                SUM(
                    CASE WHEN c.status = 'Rejected'
                    THEN 1 ELSE 0 END
                ) AS rejected,
                ROUND(AVG(c.match_score), 2) AS average_score
            FROM screening_batches sb
            LEFT JOIN candidates c
                ON c.batch_id = sb.id
                AND c.user_id = sb.user_id
            WHERE sb.user_id = ?
            GROUP BY sb.id
            ORDER BY sb.created_at DESC, sb.id DESC
        """, (user["id"],)).fetchall()

    history = []

    for row in rows:

        item = dict(row)

        for field in [
            "shortlisted",
            "pending",
            "rejected",
            "total_candidates"
        ]:
            item[field] = item[field] or 0

        history.append(item)

    return {
        "total_screenings": len(history),
        "history": history
    }


# =====================================================
# SCREENING HISTORY DETAILS
# =====================================================

@app.get("/screening-history/{batch_id}")
def screening_batch_details(
    batch_id: int,
    request: Request
):

    user = require_login(request)

    with sqlite3.connect(DB_PATH) as conn:

        conn.row_factory = sqlite3.Row

        batch = conn.execute("""
            SELECT
                id AS batch_id,
                created_at AS screening_date
            FROM screening_batches
            WHERE id = ? AND user_id = ?
        """, (
            batch_id,
            user["id"]
        )).fetchone()

        if batch is None:
            raise HTTPException(
                status_code=404,
                detail="Screening record not found."
            )

        candidates = conn.execute("""
            SELECT
                id,
                filename,
                match_score,
                text_similarity_score,
                matched_skills,
                missing_skills,
                resume_skills,
                recommendation,
                ai_summary,
                status,
                created_at
            FROM candidates
            WHERE batch_id = ? AND user_id = ?
            ORDER BY match_score DESC, id DESC
        """, (
            batch_id,
            user["id"]
        )).fetchall()

    candidate_list = [
        dict(row) for row in candidates
    ]

    return {
        **dict(batch),
        "total_candidates": len(candidate_list),
        "candidates": candidate_list
    }


# =====================================================
# EXPORT CANDIDATE REPORT
# =====================================================

@app.get("/export-candidates")
def export_candidates(request: Request):

    user = require_login(request)

    with sqlite3.connect(DB_PATH) as conn:

        rows = conn.execute("""
            SELECT
                id,
                filename,
                match_score,
                text_similarity_score,
                matched_skills,
                missing_skills,
                resume_skills,
                recommendation,
                ai_summary,
                status,
                created_at
            FROM candidates
            WHERE user_id = ?
            ORDER BY id DESC
        """, (user["id"],)).fetchall()

    output = StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Candidate ID",
        "Resume Filename",
        "Match Score",
        "Text Similarity Score",
        "Matched Skills",
        "Missing Skills",
        "Resume Skills",
        "AI Recommendation",
        "AI Candidate Summary",
        "Status",
        "Screening Date"
    ])

    writer.writerows(rows)
    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue().encode("utf-8-sig")]),
        media_type="text/csv",
        headers={
            "Content-Disposition": (
                'attachment; filename="candidate_report.csv"'
            ),
            "Cache-Control": "no-store, private"
        }
    )


# =====================================================
# INTERVIEW QUESTION GENERATOR
# =====================================================

def generate_interview_questions(
    matched_skills: list,
    missing_skills: list
):

    questions = []

    technical_templates = {
        "python": [
            "What are the differences between lists and tuples in Python?",
            "How do exception handling and file handling work in Python?"
        ],
        "java": [
            "Explain the main principles of object-oriented programming in Java.",
            "What is the difference between an interface and an abstract class?"
        ],
        "c++": [
            "Explain pointers and references in C++.",
            "What is the difference between compile-time and runtime polymorphism?"
        ],
        "javascript": [
            "Explain the difference between var, let and const.",
            "What are promises and async/await in JavaScript?"
        ],
        "react": [
            "What are React components and props?",
            "Explain the purpose of React hooks."
        ],
        "html": [
            "What is semantic HTML and why is it important?"
        ],
        "css": [
            "Explain the CSS box model.",
            "What is the difference between Flexbox and CSS Grid?"
        ],
        "sql": [
            "Explain the difference between INNER JOIN and LEFT JOIN.",
            "What is database normalization?"
        ],
        "mongodb": [
            "How is MongoDB different from a relational database?",
            "What are collections and documents in MongoDB?"
        ],
        "fastapi": [
            "What are the main advantages of FastAPI?",
            "How does request validation work in FastAPI?"
        ],
        "machine learning": [
            "Explain the difference between supervised and unsupervised learning.",
            "What is overfitting in machine learning?"
        ],
        "deep learning": [
            "What is the role of neural networks in deep learning?",
            "What is the difference between deep learning and machine learning?"
        ],
        "data science": [
            "Explain the main steps involved in a data science project.",
            "How do you handle missing values in a dataset?"
        ],
        "excel": [
            "What is the difference between VLOOKUP and XLOOKUP?",
            "How can pivot tables help in data analysis?"
        ],
        "power bi": [
            "What is the difference between Power Query and DAX?",
            "What is the purpose of a Power BI dashboard?"
        ]
    }

    for skill in matched_skills:

        skill = skill.lower().strip()

        if skill in technical_templates:

            for question in technical_templates[skill]:

                questions.append({
                    "category": "Technical",
                    "skill": skill,
                    "question": question
                })

    for skill in missing_skills:

        skill = skill.lower().strip()

        questions.append({
            "category": "Skill Verification",
            "skill": skill,
            "question": (
                f"The job requires {skill}. "
                f"Can you explain your knowledge of {skill} "
                "and describe how you would learn or apply it?"
            )
        })

    general_questions = [
        "Describe a problem you solved and explain your approach.",
        "How do you debug an issue when the cause is not immediately clear?",
        "How do you approach learning a new skill?",
        "How would you explain a complex concept to a non-technical person?"
    ]

    for question in general_questions:

        questions.append({
            "category": "Problem Solving",
            "skill": "General",
            "question": question
        })

    hr_questions = [
        "Tell me about a project or assignment you have worked on.",
        "What was your role and contribution to that work?",
        "How do you manage deadlines and multiple tasks?",
        "What would you like to learn in this role?"
    ]

    for question in hr_questions:

        questions.append({
            "category": "HR",
            "skill": "General",
            "question": question
        })

    return questions[:25]


@app.post("/generate-interview-questions")
def generate_candidate_interview_questions(
    data: InterviewQuestionRequest,
    request: Request
):

    user = require_login(request)

    with sqlite3.connect(DB_PATH) as conn:

        conn.row_factory = sqlite3.Row

        candidate = conn.execute("""
            SELECT
                id,
                filename,
                match_score,
                matched_skills,
                missing_skills,
                resume_skills
            FROM candidates
            WHERE id = ? AND user_id = ?
        """, (
            data.candidate_id,
            user["id"]
        )).fetchone()

    if candidate is None:
        raise HTTPException(
            status_code=404,
            detail="Candidate not found."
        )

    candidate = dict(candidate)

    matched_skills = [
        skill.strip()
        for skill in (candidate["matched_skills"] or "").split(",")
        if skill.strip()
    ]

    missing_skills = [
        skill.strip()
        for skill in (candidate["missing_skills"] or "").split(",")
        if skill.strip()
    ]

    if data.job_description.strip():

        required_skills = find_skills(
            data.job_description
        )

        resume_skills = [
            skill.strip()
            for skill in (candidate["resume_skills"] or "").split(",")
            if skill.strip()
        ]

        matched_skills = [
            skill for skill in required_skills
            if skill in resume_skills
        ]

        missing_skills = [
            skill for skill in required_skills
            if skill not in resume_skills
        ]

    questions = generate_interview_questions(
        matched_skills,
        missing_skills
    )

    return {
        "success": True,
        "candidate": {
            "id": candidate["id"],
            "filename": candidate["filename"],
            "match_score": candidate["match_score"]
        },
        "total_questions": len(questions),
        "questions": questions,
        "note": (
            "Questions are generated using predefined rules and "
            "detected skills. They should be reviewed by the interviewer."
        )
    }


# =====================================================
# CUSTOM OPENAPI
# =====================================================

def custom_openapi():

    if app.openapi_schema:
        return app.openapi_schema

    schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes
    )

    app.openapi_schema = schema

    return schema


app.openapi = custom_openapi
