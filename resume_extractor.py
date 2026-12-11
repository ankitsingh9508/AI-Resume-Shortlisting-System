
import re
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from docx import Document


# =====================================================
# TEXT CLEANING
# =====================================================

def clean_text(text: str) -> str:

    if not text:
        return ""

    text = text.replace("\x00", " ")
    text = text.replace("\r", "\n")

    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


# =====================================================
# PDF EXTRACTION
# =====================================================

def extract_pdf(content: bytes) -> str:

    try:
        reader = PdfReader(BytesIO(content))

    except Exception as error:
        raise ValueError(
            "Invalid or corrupted PDF file."
        ) from error

    if reader.is_encrypted:

        try:
            result = reader.decrypt("")

            if not result:
                raise ValueError(
                    "Please upload an unlocked PDF."
                )

        except Exception as error:
            raise ValueError(
                "Please upload an unlocked PDF."
            ) from error

    if len(reader.pages) > 50:
        raise ValueError(
            "PDF contains too many pages. Maximum 50 pages allowed."
        )

    extracted_pages = []

    for page in reader.pages:

        try:
            page_text = page.extract_text() or ""
            extracted_pages.append(page_text)

        except Exception:
            continue

    text = clean_text("\n".join(extracted_pages))

    if not text:
        raise ValueError(
            "No readable text found in PDF. "
            "This may be a scanned PDF; OCR is not enabled yet."
        )

    return text


# =====================================================
# DOCX EXTRACTION
# =====================================================

def extract_docx(content: bytes) -> str:

    try:
        document = Document(BytesIO(content))

    except Exception as error:
        raise ValueError(
            "Invalid or corrupted DOCX file."
        ) from error

    parts = []

    # Extract paragraphs
    for paragraph in document.paragraphs:

        text = paragraph.text.strip()

        if text:
            parts.append(text)

    # Extract tables
    for table in document.tables:

        for row in table.rows:

            row_text = []

            for cell in row.cells:

                cell_text = cell.text.strip()

                if cell_text:
                    row_text.append(cell_text)

            if row_text:
                parts.append(" | ".join(row_text))

    # Extract headers and footers
    for section in document.sections:

        for paragraph in section.header.paragraphs:

            if paragraph.text.strip():
                parts.append(paragraph.text.strip())

        for paragraph in section.footer.paragraphs:

            if paragraph.text.strip():
                parts.append(paragraph.text.strip())

    text = clean_text("\n".join(parts))

    if not text:
        raise ValueError(
            "No readable text found in DOCX file."
        )

    return text


# =====================================================
# EMAIL EXTRACTION
# =====================================================

def extract_email(text: str):

    pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"

    match = re.search(pattern, text)

    return match.group(0) if match else "Not found"


# =====================================================
# PHONE EXTRACTION
# =====================================================

def extract_phone(text: str):

    patterns = [
        r"(?:\+91[\s-]?)?[6-9]\d{9}",
        r"\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b",
        r"\+\d{1,3}[\s-]?\d{7,12}"
    ]

    for pattern in patterns:

        match = re.search(pattern, text)

        if match:
            return match.group(0).strip()

    return "Not found"


# =====================================================
# CANDIDATE NAME EXTRACTION
# =====================================================

def extract_name(text: str):

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    ignored_words = [
        "resume",
        "curriculum vitae",
        "cv",
        "profile",
        "contact",
        "email",
        "phone",
        "mobile",
        "address",
        "objective",
        "professional summary"
    ]

    for line in lines[:12]:

        candidate = re.sub(
            r"[^A-Za-z .'-]",
            "",
            line
        ).strip()

        lower_candidate = candidate.lower()

        if any(word in lower_candidate for word in ignored_words):
            continue

        if len(candidate.split()) < 2:
            continue

        if len(candidate) > 55:
            continue

        if len(candidate.split()) > 5:
            continue

        return candidate

    return "Not found"


# =====================================================
# LOCATION EXTRACTION
# =====================================================

def extract_location(text: str):

    patterns = [
        r"(?:location|address|city|residing in)\s*[:\-]\s*([^\n]{3,100})",
        r"(?:based in)\s+([A-Za-z ,'-]{3,70})"
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if match:
            return match.group(1).strip()

    return "Not found"


# =====================================================
# SECTION EXTRACTION
# =====================================================

SECTION_ALIASES = {

    "summary": [
        "professional summary",
        "profile summary",
        "career summary",
        "summary",
        "professional profile",
        "career objective",
        "objective",
        "about me"
    ],

    "education": [
        "education",
        "academic qualification",
        "academic qualifications",
        "educational background",
        "educational qualification",
        "qualification",
        "qualifications"
    ],

    "experience": [
        "work experience",
        "professional experience",
        "employment history",
        "employment",
        "experience",
        "internship",
        "internships"
    ],

    "skills": [
        "technical skills",
        "professional skills",
        "key skills",
        "core competencies",
        "skills",
        "competencies"
    ],

    "projects": [
        "projects",
        "academic projects",
        "personal projects",
        "key projects"
    ],

    "certifications": [
        "certifications",
        "certificates",
        "licenses",
        "courses",
        "training",
        "professional certifications"
    ]
}


def normalize_heading(line: str):

    line = line.strip().lower()

    line = re.sub(
        r"[^a-z0-9 ]",
        "",
        line
    )

    return re.sub(r"\s+", " ", line).strip()


def identify_section_heading(line: str):

    normalized = normalize_heading(line)

    for section, aliases in SECTION_ALIASES.items():

        for alias in aliases:

            if normalized == alias:
                return section

    return None


def extract_sections(text: str):

    sections = {
        "summary": [],
        "education": [],
        "experience": [],
        "skills": [],
        "projects": [],
        "certifications": []
    }

    current_section = None

    for line in text.splitlines():

        line = line.strip()

        if not line:
            continue

        detected = identify_section_heading(line)

        if detected:
            current_section = detected
            continue

        if current_section:
            sections[current_section].append(line)

    return {
        key: "\n".join(value).strip() or "Not found"
        for key, value in sections.items()
    }


# =====================================================
# DEGREE EXTRACTION
# =====================================================

DEGREE_KEYWORDS = [
    "bca",
    "mca",
    "bba",
    "mba",
    "b.com",
    "bcom",
    "m.com",
    "mcom",
    "b.sc",
    "bsc",
    "m.sc",
    "msc",
    "b.tech",
    "btech",
    "m.tech",
    "mtech",
    "ba",
    "ma",
    "phd",
    "diploma",
    "bachelor",
    "master",
    "higher secondary",
    "senior secondary"
]


def extract_degrees(text: str):

    lower_text = text.lower()

    found = []

    for degree in DEGREE_KEYWORDS:

        pattern = r"(?<![a-z0-9])" + re.escape(degree) + r"(?![a-z0-9])"

        if re.search(pattern, lower_text):
            found.append(degree.upper())

    return list(dict.fromkeys(found))


# =====================================================
# YEAR EXTRACTION
# =====================================================

def extract_years(text: str):

    years = re.findall(
        r"\b(?:19|20)\d{2}\b",
        text
    )

    return list(dict.fromkeys(years))


# =====================================================
# SKILL EXTRACTION
# =====================================================

PROFILE_SKILLS = [

    # IT
    "python", "java", "c++", "javascript",
    "react", "node.js", "html", "css",
    "sql", "mysql", "mongodb", "fastapi",
    "flask", "django", "machine learning",
    "deep learning", "data science",
    "data analysis", "artificial intelligence",
    "pandas", "numpy", "power bi",
    "tableau", "excel", "tensorflow",
    "pytorch", "git", "github", "aws",
    "docker", "rest api",

    # Business
    "business administration",
    "business development",
    "business analysis",
    "management",
    "project management",
    "marketing",
    "digital marketing",
    "sales",
    "market research",
    "customer relationship",
    "crm",
    "leadership",
    "team management",
    "strategic planning",

    # Banking and Finance
    "banking",
    "accounting",
    "financial analysis",
    "financial reporting",
    "financial modelling",
    "bookkeeping",
    "tally",
    "gst",
    "taxation",
    "auditing",
    "loan processing",
    "credit analysis",
    "risk management",
    "kyc",
    "aml",
    "bank reconciliation",
    "payroll",

    # Hospitality
    "hotel management",
    "hospitality",
    "front office",
    "housekeeping",
    "food and beverage",
    "guest relations",
    "reservation management",
    "event management",
    "restaurant management",
    "hotel operations",
    "customer service",

    # General
    "communication",
    "teamwork",
    "problem solving",
    "time management",
    "critical thinking",
    "negotiation",
    "presentation",
    "adaptability"
]


def extract_skills(text: str):

    lower_text = text.lower()

    found = []

    for skill in PROFILE_SKILLS:

        pattern = (
            r"(?<![a-z0-9])"
            + re.escape(skill)
            + r"(?![a-z0-9])"
        )

        if re.search(pattern, lower_text):
            found.append(skill)

    return found


# =====================================================
# PROFILE EXTRACTION
# =====================================================

def extract_candidate_profile(text: str):

    sections = extract_sections(text)

    profile = {

        "name": extract_name(text),

        "email": extract_email(text),

        "phone": extract_phone(text),

        "location": extract_location(text),

        "professional_summary": sections["summary"],

        "education": sections["education"],

        "experience": sections["experience"],

        "skills": extract_skills(text),

        "projects": sections["projects"],

        "certifications": sections["certifications"],

        "degrees_detected": extract_degrees(text),

        "years_detected": extract_years(text)

    }

    return profile


# =====================================================
# MAIN EXTRACTION FUNCTION
# =====================================================

def extract_resume_text(content: bytes, filename: str):

    if not content:
        raise ValueError("Uploaded file is empty.")

    extension = Path(filename).suffix.lower()

    if extension == ".pdf":

        text = extract_pdf(content)

        file_type = "PDF"

    elif extension == ".docx":

        text = extract_docx(content)

        file_type = "DOCX"

    else:

        raise ValueError(
            "Unsupported file format. Upload PDF or DOCX."
        )

    text = clean_text(text)

    if len(text) < 20:
        raise ValueError(
            "Resume does not contain enough readable text."
        )

    profile = extract_candidate_profile(text)

    return {

        "text": text,

        "profile": profile,

        "file_type": file_type

    }
