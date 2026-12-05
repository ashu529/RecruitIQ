# RecruitIQ – AI-Powered Agentic Recruitment System

RecruitIQ is an agentic, human-in-the-loop recruitment decision-support platform designed to help hiring teams structure job requirements, analyze candidate resumes, evaluate skill alignment transparently, and prepare tailored interviews.

> **Project Status: Phase 2 – Backend & Frontend Foundations Implemented**
>
> This repository currently contains the **implemented project foundations**: the React + Vite + Tailwind CSS v4 frontend starter (`frontend/`), the **FastAPI backend application foundation** (`backend/app/main.py`, `core/config.py`, `api/router.py`, `api/routes/health.py`, verified with Uvicorn startup and Swagger UI at `/docs`), the backend package skeleton, dependency manifests, and environment template. **PostgreSQL models/migrations, CrewAI six-agent orchestration, LLM provider routing, PDF resume processing, the deterministic scoring engine, automated tests, and RecruitIQ frontend views are planned and not yet implemented.** Throughout this documentation, implemented components are explicitly distinguished from planned functionality.

---

## Table of Contents

- [Problem Statement](#problem-statement)
- [Project Objectives](#project-objectives)
- [Implemented Foundation vs. Planned MVP](#implemented-foundation-vs-planned-mvp)
- [Key MVP Features (Planned)](#key-mvp-features-planned)
- [Technology Stack](#technology-stack)
- [Six-Agent CrewAI Architecture](#six-agent-crewai-architecture)
- [Repository Structure](#repository-structure)
- [Installation and Local Setup](#installation-and-local-setup)
- [Environment Variable Configuration](#environment-variable-configuration)
- [Running the Application](#running-the-application)
- [Testing Instructions](#testing-instructions)
- [Deployment Overview](#deployment-overview)
- [Project Limitations](#project-limitations)
- [Human-in-the-Loop and Responsible AI Principles](#human-in-the-loop-and-responsible-ai-principles)

---

## Problem Statement

Technical and structured hiring teams regularly review large volumes of unstructured resumes against complex, inconsistently formatted job descriptions. Traditional keyword-based Applicant Tracking System (ATS) filters often miss transferable skills, while purely manual screening is time-consuming and prone to inconsistency across reviewers. At the same time, delegating hiring decisions to opaque, end-to-end "black-box" AI scoring introduces reproducibility, explainability, and fairness risks.

RecruitIQ addresses this gap by combining **structured LLM-based extraction and synthesis** with a **deterministic Python scoring engine**, surfacing transparent evidence and tailored interview preparation while keeping **all hiring and rejection decisions strictly in human hands**.

---

## Project Objectives

- **Standardize Inputs:** Convert unstructured job descriptions and PDF/text resumes into structured, comparable schemas independently.
- **Separate Reasoning from Scoring:** Use AI agents for semantic extraction, skill matching, qualitative evaluation, and interview design, while computing numerical fit scores exclusively through a deterministic, auditable Python engine.
- **Increase Transparency:** Ground every evaluation in explicit matched skills, missing criteria, and verifiable evidence rather than opaque numerical outputs.
- **Accelerate Interview Preparation:** Generate role- and candidate-specific interview questions aimed at validating strengths and probing identified gaps.
- **Enforce Human-in-the-Loop Governance:** Support recruiter and hiring manager judgment without ever automating hiring, shortlisting, or rejection decisions.

---

## Implemented Foundation vs. Planned MVP

| Layer | Current Status | Details |
| :--- | :--- | :--- |
| **Repository & Docs** | Implemented | Root `.gitignore`, `.github/workflows/` placeholder, `README.md`, and `docs/architecture.md`. |
| **Frontend (`frontend/`)** | Foundation Implemented | React + Vite starter project with `react-router-dom`, `axios`, `lucide-react`, ESLint, and **Tailwind CSS v4** (`@tailwindcss/vite` in `vite.config.js` and `@import "tailwindcss";` in `src/index.css`; `src/App.jsx` still holds the Vite starter template). RecruitIQ UI pages and API integration are **planned**. |
| **Backend Foundation (`backend/`)** | Foundation Implemented | FastAPI application (`app/main.py`), `pydantic-settings` configuration (`app/core/config.py`), CORS middleware, logging, API router (`app/api/router.py`), `GET /`, and `GET /health` (`app/api/routes/health.py`), verified via Uvicorn startup and Swagger UI (`/docs`). Remaining packages (`agents`, `crews`, `llm`, `models`, `repositories`, `schemas`, `services`) are placeholder skeletons. |
| **Resume Processing & Scoring** | Planned | PyMuPDF text extraction, recruitment business logic, and the deterministic Python scoring engine are **not yet implemented**. |
| **Agent Pipeline & LLM Routing** | Planned | Six-agent CrewAI workflow and Groq/Gemini LLM integration are specified in [docs/architecture.md](docs/architecture.md) and **not yet implemented**. |
| **Database & Migrations** | Planned | PostgreSQL persistence via SQLAlchemy, `psycopg`, and Alembic is specified in dependencies and configuration, **not yet implemented**. |
| **Automated Tests & CI** | Planned | `backend/tests/` and `.github/workflows/` placeholders exist; test cases and CI workflows are **not yet implemented**. |

---

## Key MVP Features (Planned)

Once implemented, the RecruitIQ MVP is designed to deliver:

1. **Independent Job & Resume Ingestion:** Parse job descriptions into structured requirements and extract text from uploaded PDF resumes (via PyMuPDF) into normalized candidate profiles.
2. **Semantic Skill & Competency Matching:** Identify direct skill matches, adjacent or transferable competencies, experience alignment, and requirement gaps.
3. **Deterministic Candidate Scoring:** Calculate reproducible, weighted fit scores in pure Python using transparent criteria rather than LLM-generated numbers.
4. **Qualitative Evaluation Briefs:** Produce structured summaries highlighting candidate strengths, areas needing clarification, and evidence-backed rationale.
5. **Tailored Interview Question Generation:** Create customized technical and behavioral interview guides targeting specific skill gaps and project claims.
6. **Consolidated Recruiter Review Dashboard:** Present scores, evidence, and interview guides in a React web interface for human review and decision-making.
7. **Resilient Multi-Provider LLM Routing:** Configure primary inference via Groq with automatic fallback support to Gemini.

---

## Technology Stack

### Frontend
- **Implemented in `frontend/`:**
  - React (`^19.3.1`) & React DOM (`^19.3.1`)
  - Vite (`^8.4.0`)
  - Tailwind CSS v4 (`@tailwindcss/vite` plugin configured in `vite.config.js`, `@import "tailwindcss";` in `src/index.css`)
  - React Router (`^7.18.7`)
  - Axios (`^1.22.0`)
  - Lucide React (`^1.88.0`)
  - ESLint (`^10.15.0`)

### Backend & Data
- **Implemented Foundation:**
  - Python 3.11+
  - FastAPI & Uvicorn (`uvicorn[standard]`) — active application entrypoint, routing, CORS middleware, and logging
  - Pydantic & Pydantic Settings (`pydantic`, `pydantic-settings`) — typed config loader and response schemas
  - Python-dotenv (`python-dotenv`)
- **Declared in `backend/requirements.txt` (Integration Not Yet Implemented):**
  - SQLAlchemy, `psycopg[binary]`, & Alembic (PostgreSQL ORM & migrations)
  - PyMuPDF (`pymupdf`) for PDF text extraction
  - `python-multipart`, `email-validator`, `httpx`
  - `pytest` & `pytest-asyncio`
- **Planned Additions:**
  - `crewai` (and supporting LLM provider SDKs/adapters) to be added to `backend/requirements.txt` when the multi-agent orchestration layer is implemented.

### LLM Providers (Not Yet Implemented, Configured in `.env.example` / `Settings`)
- **Primary LLM Provider:** Groq (`LLM_PRIMARY=groq`, `GROQ_API_KEY`)
- **Fallback LLM Provider:** Google Gemini (`LLM_FALLBACK=gemini`, `GEMINI_API_KEY`)

---

## Six-Agent CrewAI Architecture

RecruitIQ's planned analysis pipeline combines **six specialized CrewAI AI agents** with **one deterministic Python scoring engine** (a non-AI computational step):

1. **Job Analyzer Agent (AI Agent 1):** Extracts required skills, preferred skills, seniority expectations, domain context, and evaluation criteria from raw job descriptions. *Can run independently of resume processing.*
2. **Resume Parser Agent (AI Agent 2):** Converts extracted resume text into a structured candidate profile (skills, work history, education, projects, and experience timeline). *Can run independently of job analysis.*
3. **Skill Matcher Agent (AI Agent 3):** Maps the structured candidate profile against structured job requirements to identify exact matches, transferable skills, and missing criteria.
4. **Deterministic Python Scoring Engine *(Not an AI Agent)*:** Computes reproducible numerical sub-scores and an overall weighted score from structured match data using explicit, auditable Python rules.
5. **Candidate Evaluator Agent (AI Agent 4):** Synthesizes the skill match evidence and deterministic score breakdown into qualitative strengths, potential risks, and structured review notes.
6. **Interview Generator Agent (AI Agent 5):** Produces tailored interview questions and follow-up probes grounded in the candidate's background and identified requirement gaps.
7. **Recruitment Manager Agent (AI Agent 6):** Compiles all upstream outputs into a cohesive, human-readable recruitment brief for the hiring team.

For detailed component diagrams, data flow, and execution semantics, see [docs/architecture.md](docs/architecture.md).

---

## Repository Structure

```text
ReqruitIQ/
├── .github/
│   └── workflows/           # CI/CD workflows (placeholder, empty)
├── backend/
│   ├── app/
│   │   ├── main.py          # Implemented: FastAPI app, lifespan logging, CORS, GET /
│   │   ├── agents/          # Planned: CrewAI agent definitions (placeholder __init__.py)
│   │   ├── api/
│   │   │   ├── router.py    # Implemented: Central API router registering health routes
│   │   │   └── routes/
│   │   │       └── health.py # Implemented: GET /health endpoint
│   │   ├── core/
│   │   │   └── config.py    # Implemented: pydantic-settings config & CORS parser
│   │   ├── crews/           # Planned: CrewAI crew orchestration (placeholder __init__.py)
│   │   ├── llm/             # Planned: Groq/Gemini provider routing (placeholder __init__.py)
│   │   ├── models/          # Planned: SQLAlchemy ORM models (placeholder __init__.py)
│   │   ├── repositories/    # Planned: Database access layer (placeholder __init__.py)
│   │   ├── schemas/         # Planned: Pydantic domain/API schemas (placeholder __init__.py)
│   │   └── services/        # Planned: PDF parsing & scoring engine (placeholder __init__.py)
│   ├── tests/               # Planned pytest test suite (currently empty)
│   ├── .env.example         # Environment variable template
│   └── requirements.txt     # Python dependencies
├── docs/
│   └── architecture.md      # System and agentic workflow architecture
├── frontend/
│   ├── public/              # Static assets
│   ├── src/                 # React + Vite starter source (App.jsx, main.jsx, index.css w/ Tailwind v4)
│   ├── eslint.config.js     # ESLint configuration
│   ├── package.json         # Frontend dependencies and scripts
│   └── vite.config.js       # Vite configuration with @tailwindcss/vite plugin
├── .gitignore
└── README.md
```

---

## Installation and Local Setup

### Prerequisites
- **Python:** 3.11 or higher
- **Node.js:** 18+ (or 20+ recommended) and `npm`
- **PostgreSQL:** Local or managed PostgreSQL instance (required once database models and migrations are implemented)

### 1. Clone the Repository
```bash
git clone <repository-url>
cd ReqruitIQ
```

### 2. Backend Setup
Create and activate a virtual environment inside `backend/`, then install the foundation dependencies:

**Windows (PowerShell):**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

> **Note:** `crewai` is part of the planned stack and will be added to `backend/requirements.txt` during agent pipeline implementation.

### 3. Frontend Setup
```bash
cd frontend
npm install
```

---

## Environment Variable Configuration

Copy the environment template in `backend/` to create your local `.env` file (do not commit `.env` to version control; it is excluded by `.gitignore`):

**Windows (PowerShell):**
```powershell
Copy-Item backend\.env.example backend\.env
```

**macOS / Linux:**
```bash
cp backend/.env.example backend/.env
```

### Variables Defined in `backend/.env.example`

| Variable | Default / Example | Description |
| :--- | :--- | :--- |
| `APP_NAME` | `RecruitIQ` | Application display name. |
| `APP_VERSION` | `1.0.0` | Application version identifier. |
| `APP_ENV` | `development` | Runtime environment (`development`, `staging`, `production`). |
| `DEBUG` | `True` | Enables debug-level diagnostics in local development. |
| `HOST` | `127.0.0.1` | Host interface for the backend server. |
| `PORT` | `8000` | Port for the backend server. |
| `DATABASE_URL` | *(empty)* | PostgreSQL connection string (e.g., `postgresql+psycopg://user:password@localhost:5432/recruitiq`). |
| `GROQ_API_KEY` | *(empty)* | API key for Groq (primary LLM provider). |
| `GEMINI_API_KEY` | *(empty)* | API key for Google Gemini (fallback LLM provider). |
| `LLM_PRIMARY` | `groq` | Primary LLM provider identifier. |
| `LLM_FALLBACK` | `gemini` | Fallback LLM provider identifier. |
| `CORS_ORIGINS` | `http://localhost:5173` | Allowed frontend origin(s) for CORS. |

### Backend Configuration & CORS Setup (`app/core/config.py` & `app/main.py`)
- Configuration is managed by the `Settings` class (`pydantic_settings.BaseSettings`) in [backend/app/core/config.py](backend/app/core/config.py), which loads `backend/.env` directly via a path anchored to `backend/` (independent of working directory) and exposes a cached `get_settings()` helper and `settings` singleton.
- `CORS_ORIGINS` is annotated with `NoDecode` and parsed by `parse_cors_origins`, safely accepting comma-separated strings (such as `http://localhost:5173`), JSON arrays, lists, or empty values without exposing secrets.
- `CORSMiddleware` is configured in [backend/app/main.py](backend/app/main.py) using `settings.CORS_ORIGINS`, with `allow_credentials` enabled when `"*"` is not present in `CORS_ORIGINS`, alongside `allow_methods=["*"]` and `allow_headers=["*"]`.

---

## Running the Application

### Frontend (Available Now – Starter Scaffold with Tailwind CSS v4)
```bash
cd frontend
npm run dev
```
This starts the Vite development server (typically at `http://localhost:5173`). At the current stage, it serves the React + Vite starter template with Tailwind CSS v4 configured until RecruitIQ pages and API integrations are implemented.

### Backend (Implemented Foundation – Verified via Uvicorn & Swagger UI)
The FastAPI backend foundation (`app/main.py`, `app/core/config.py`, `app/api/router.py`, and `app/api/routes/health.py`) is implemented and verified with Uvicorn startup and Swagger UI (`/docs`). Start it from `backend/` with the virtual environment activated:
```bash
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

#### Implemented Endpoints & Verified Surfaces
- **`GET /`**: Returns application metadata (`name`, `version`, `status`, `docs_url`).
- **`GET /health`**: Returns non-sensitive service health (`status`, `app_name`, `version`) without exposing environment variables or secrets.
- **`GET /docs`**: Interactive Swagger UI OpenAPI documentation served by FastAPI.

> **Note:** Database connections, CrewAI agents, LLM API calls, resume parsing, and recruitment endpoints are **not yet implemented**.

---

## Testing Instructions

### Backend *(Pending Test Suite Implementation)*
`pytest` and `pytest-asyncio` are included in `backend/requirements.txt`, and `backend/tests/` is prepared for unit, scoring-engine, and API integration tests. No test files have been written yet. Once tests are added, run:
```bash
cd backend
pytest
```

### Frontend
Linting and production build verification are available immediately via `frontend/package.json`:
```bash
cd frontend
npm run lint
npm run build
```
Frontend unit and end-to-end tests are not yet configured.

---

## Deployment Overview

> **Status: Planned / Target Architecture.** No Dockerfiles, infrastructure-as-code, or CI/CD workflows are currently implemented in this repository.

In the target production architecture:
- **Frontend:** Built into static assets via `npm run build` (`frontend/dist/`) and served via a static host or CDN.
- **Backend API:** FastAPI + Uvicorn ASGI service deployed behind a TLS-terminating reverse proxy, configured via environment variables (`APP_ENV=production`, `DEBUG=False`, restricted `CORS_ORIGINS`).
- **Database:** Managed PostgreSQL instance connected via `DATABASE_URL`, with schema changes managed through Alembic migrations.
- **LLM Access:** Outbound HTTPS requests to Groq and Gemini APIs authenticated with environment-injected secrets.
- **CI/CD:** Automated linting, testing, and build checks planned under `.github/workflows/`.

---

## Project Limitations

- **Foundation Stage Only:** While the React + Vite + Tailwind CSS v4 frontend starter and the FastAPI backend foundation (`GET /`, `GET /health`, settings, logging, CORS, and Swagger UI) are implemented, core recruitment features—including PostgreSQL models/migrations, CrewAI agents, Groq/Gemini LLM integration, PyMuPDF resume processing, the deterministic scoring engine, and RecruitIQ UI views—are **not yet implemented**.
- **PDF Extraction Constraints:** PyMuPDF relies on embedded text layers; scanned or image-only PDFs without OCR, or heavily stylized multi-column layouts, may degrade extraction quality.
- **LLM Non-Determinism & Quotas:** Qualitative agent outputs can vary across runs and depend on external provider availability, latency, and rate limits (mitigated in design by Groq-to-Gemini fallback and deterministic Python scoring).
- **No External ATS Integrations in MVP:** The MVP focuses on standalone job description and resume analysis rather than live synchronization with external ATS, HRIS, email, or calendar systems.
- **Language & Domain Scope:** Initial design targets English-language job descriptions and resumes.

---

## Human-in-the-Loop and Responsible AI Principles

RecruitIQ is designed strictly as a **recruitment decision-support tool**, not an autonomous decision-maker:

- **No Automated Hiring or Rejection:** The system never automatically hires, rejects, advances, or disqualifies candidates. Every evaluation brief and score serves solely as structured input for human reviewers.
- **Deterministic, Auditable Scoring:** Numerical fit scores are calculated exclusively by deterministic Python rules over structured skill matches—never hallucinated or arbitrarily assigned by an LLM.
- **Evidence-Grounded Outputs:** Qualitative evaluations and interview questions are anchored to explicit job criteria and resume evidence so recruiters can verify every claim.
- **Bias Awareness & Oversight:** Separating extraction from scoring and encouraging structured interview rubrics helps reduce ad-hoc screening variance, while requiring human judgment to account for non-standard career paths and contextual factors.
- **Data Minimization & Privacy:** Candidate resumes contain sensitive personally identifiable information (PII) and must be handled with strict access controls, secure transport, and minimal external exposure.
