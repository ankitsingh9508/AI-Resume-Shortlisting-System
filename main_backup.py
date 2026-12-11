
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from pypdf import PdfReader
from typing import Annotated
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from io import BytesIO
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import re

app = FastAPI(
    title="AI-Powered Resume Shortlisting System",
    description="Resume Analyzer and Smart Candidate Ranking Platform",
    version="1.1.0"
)
BASE_DIR = Path(__file__).resolve().parent

app.mount(
    "/static",
    StaticFiles(directory=BASE_DIR / "static"),
    name="static"
)

# Enable frontend-backend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Skills used for resume matching
SKILLS = [
    "python", "java", "c++", "javascript", "react",
    "html", "css", "sql", "mongodb", "fastapi",
    "machine learning", "deep learning", "data science",
    "communication", "leadership", "excel", "power bi"
]

MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB
MAX_RESUMES = 10


# Home page
@app.get("/")
def home():
    return FileResponse(BASE_DIR / "templates" / "index.html")

# Health check
@app.get("/health")
def health_check():
    return {"status": "healthy"}


# Extract text from PDF
def extract_resume_text(content: bytes) -> str:
    try:
        reader = PdfReader(BytesIO(content))
    except Exception as error:
        raise ValueError("Invalid or corrupted PDF file.") from error

    if reader.is_encrypted:
        raise ValueError("Please upload an unlocked PDF.")

    text = "\n".join(
        page.extract_text() or ""
        for page in reader.pages
    )

    if not text.strip():
        raise ValueError(
            "No readable text found. Please upload a text-based PDF."
        )

    return text


# Find skills in text
def find_skills(text: str) -> list[str]:
    text = text.lower()

    return [
        skill for skill in SKILLS
        if re.search(
            r"(?<!\w)" + re.escape(skill) + r"(?!\w)",
            text
        )
    ]


# Analyze resume against job description
def analyze_text(resume_text: str, job_description: str) -> dict:
    resume_skills = find_skills(resume_text)
    required_skills = find_skills(job_description)

        # NLP text similarity using TF-IDF
    try:
        vectorizer = TfidfVectorizer(stop_words="english")
        tfidf_matrix = vectorizer.fit_transform(
            [job_description, resume_text]
        )
        text_similarity_score = round(
            float(
                cosine_similarity(
                    tfidf_matrix[0:1],
                    tfidf_matrix[1:2]
                )[0][0]
            ) * 100,
            2
        )
    except ValueError:
        text_similarity_score = 0.0

    matched_skills = [
        skill for skill in required_skills
        if skill in resume_skills
    ]

    missing_skills = [
        skill for skill in required_skills
        if skill not in resume_skills
    ]

    if required_skills:
        score = round(
            len(matched_skills) / len(required_skills) * 100,
            2
        )
    else:
        score = 0.0

    if not required_skills:
        recommendation = (
            "No supported skills detected in job description - "
            "please review the requirements."
        )
    elif score >= 70:
        recommendation = "High skill match - review recommended"
    elif score >= 40:
        recommendation = "Moderate skill match - manual review"
    else:
        recommendation = "Low skill match - manual review"

    return {
        "match_score": score,
        "text_similarity_score": text_similarity_score,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "resume_skills": resume_skills,
        "required_skills": required_skills,
        "recommendation": recommendation
    }


# Validate and process a single PDF
async def process_resume(
    file: UploadFile,
    job_description: str
) -> dict:
    filename = file.filename or "unknown.pdf"

    if not filename.lower().endswith(".pdf"):
        raise ValueError("Only PDF resumes are supported.")

    if file.content_type not in (
        "application/pdf",
        "application/octet-stream",
        None
    ):
        raise ValueError("The uploaded file must be a PDF.")

    content = await file.read()

    if not content:
        raise ValueError("The uploaded file is empty.")

    if len(content) > MAX_FILE_SIZE:
        raise ValueError("PDF must be smaller than 5 MB.")

    # Basic PDF signature validation
    if not content.startswith(b"%PDF-"):
        raise ValueError("The uploaded file is not a valid PDF.")

    resume_text = extract_resume_text(content)
    result = analyze_text(resume_text, job_description)

    return {
        "filename": filename,
        **result
    }


# Analyze one resume
@app.post("/analyze-resume")
async def analyze_resume(
    file: Annotated[UploadFile, File(...)],
    job_description: Annotated[str, Form(...)]
):
    if not job_description.strip():
        raise HTTPException(
            status_code=400,
            detail="Please enter a job description."
        )

    try:
        return await process_resume(file, job_description)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred while analyzing the PDF."
        ) from error

    finally:
        await file.close()


# Analyze and rank multiple resumes
@app.post("/rank-resumes")
async def rank_resumes(
    files: Annotated[list[UploadFile], File(...)],
    job_description: Annotated[str, Form(...)]
):
    if not job_description.strip():
        for file in files:
            await file.close()

        raise HTTPException(
            status_code=400,
            detail="Please enter a job description."
        )

    if not files:
        raise HTTPException(
            status_code=400,
            detail="Please upload at least one resume."
        )

    if len(files) > MAX_RESUMES:
        for file in files:
            await file.close()

        raise HTTPException(
            status_code=400,
            detail=f"You can upload a maximum of {MAX_RESUMES} resumes."
        )

    results = []

    try:
        for file in files:
            filename = file.filename or "unknown.pdf"

            try:
                result = await process_resume(file, job_description)
                result["status"] = "success"
                results.append(result)

            except ValueError as error:
                results.append({
                    "filename": filename,
                    "status": "error",
                    "error": str(error)
                })

            except Exception:
                results.append({
                    "filename": filename,
                    "status": "error",
                    "error": "Could not analyze this PDF."
                })

            finally:
                await file.close()

        successful_results = [
            result for result in results
            if result["status"] == "success"
        ]

        ranked_results = sorted(
            successful_results,
            key=lambda result: result["match_score"],
            reverse=True
        )

        for rank, result in enumerate(ranked_results, start=1):
            result["rank"] = rank

        return {
            "total_uploaded": len(files),
            "successfully_analyzed": len(ranked_results),
            "failed": len(results) - len(ranked_results),
            "ranking": ranked_results,
            "errors": [
                result for result in results
                if result["status"] == "error"
            ],
            "note": (
                "Scores measure matching against the supported skills "
                "only. They are not validated ATS scores or final hiring "
                "decisions. Review candidates fairly before making "
                "decisions."
            )
        }

    finally:
        for file in files:
            if not file.file.closed:
                await file.close()


# Customize OpenAPI file upload documentation
def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )

    schemas = schema.get("components", {}).get("schemas", {})

    for model in schemas.values():
        for field in model.get("properties", {}).values():
            if field.get("contentMediaType") == "application/octet-stream":
                field.pop("contentMediaType", None)
                field["format"] = "binary"

            items = field.get("items", {})

            if items.get("contentMediaType") == "application/octet-stream":
                items.pop("contentMediaType", None)
                items["format"] = "binary"

    app.openapi_schema = schema
    return app.openapi_schema


app.openapi = custom_openapi
