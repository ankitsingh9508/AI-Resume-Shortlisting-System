# AI Resume Shortlisting System (ResumeAI)

An AI-powered Resume Shortlisting System that helps HR professionals automate resume screening and identify suitable candidates based on job requirements.

## 🚀 Project Overview

ResumeAI is an intelligent recruitment platform that analyzes resumes, compares candidate skills with job descriptions, and generates AI-based matching scores to support the hiring process.

## ✨ Key Features

- User Authentication (Login & Signup)
- HR Dashboard
- Multiple Resume Upload
- PDF and DOCX Resume Support
- Job Management
- AI-Based Resume Analysis
- Semantic Similarity Matching
- Candidate Match Scores
- Matched and Missing Skills
- Candidate Shortlisting
- AI-Generated Analysis Explanation

## 🧠 AI & Machine Learning

- Sentence Transformers
- all-MiniLM-L6-v2
- FLAN-T5-small
- PyTorch
- Natural Language Processing (NLP)
- Semantic Similarity

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend |
| FastAPI | Web Framework |
| SQLite | Database |
| HTML | Frontend |
| CSS | Styling |
| JavaScript | Frontend Logic |
| PyTorch | Deep Learning |
| Transformers | NLP |
| Sentence Transformers | Semantic Matching |

## 📸 Project Screenshots

### 1. HR Dashboard
![HR Dashboard](screenshots/dashboard.png)

### 2. Login Page
![Login Page](screenshots/loginpage.png)

### 3. Candidate Management
![Candidate Management](screenshots/candidate.png)

### 4. Job Management
![Job Management](screenshots/new.png)

### 5. AI Resume Screening
![AI Resume Screening](screenshots/screening.png)

### 6. Profile Page
![Profile Page](screenshots/profilepage.png)

## 📂 Project Structure

```text
AI-Resume-Shortlisting/
├── main.py
├── auth.py
├── main_backup.py
├── Templates/
│   ├── auth.html
│   ├── hr_dashboard.html
│   └── index.html
├── static/
│   ├── auth.css
│   ├── auth.js
│   ├── script.js
│   └── style.css
├── screenshots/
├── uploads/
├── .gitignore
└── README.md
```

## ⚙️ Installation & Setup

### 1. Clone Repository

```bash
git clone https://github.com/ankitsingh9508/AI-Resume-Shortlisting-System.git
```

### 2. Open Project Folder

```bash
cd AI-Resume-Shortlisting-System
```

### 3. Create Virtual Environment

```bash
python -m venv venv
```

### 4. Activate Virtual Environment (Windows)

```bash
venv\Scripts\activate
```

### 5. Install Dependencies

```bash
pip install fastapi uvicorn python-multipart jinja2 python-dotenv
```

Install any additional AI model and document-processing dependencies required by the project.

### 6. Run Application

```bash
uvicorn main:app --reload
```

Open in browser:

```text
http://127.0.0.1:8000
```

## 🎯 Project Objective

The main objective of ResumeAI is to reduce manual resume screening effort, improve recruitment efficiency, and help HR teams identify relevant candidates through AI-based resume analysis.

## 🔮 Future Improvements

- Advanced AI Resume Ranking
- More Resume Formats
- Improved Skill Extraction
- Cloud Deployment
- Advanced Recruitment Analytics

## 👨‍💻 Developer

**Ankit Kumar**

GitHub: https://github.com/ankitsingh9508

---

⭐ If you find this project useful, consider giving it a star!
