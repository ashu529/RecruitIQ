# RecruitIQ – System & Agentic Workflow Architecture

> **Document Scope & Implementation Status**
>
> This document defines the architecture for **RecruitIQ – AI-Powered Agentic Recruitment System** and maps components to the current repository state.
> - **Implemented:** Frontend React + Vite + Tailwind CSS v4 starter (`frontend/`), and the **FastAPI backend foundation** (`backend/app/main.py`, `app/core/config.py`, `app/api/router.py`, `app/api/routes/health.py`, providing `GET /`, `GET /health`, CORS middleware, lifespan logging, and Swagger UI at `/docs`, verified via Uvicorn startup), alongside `backend/requirements.txt` and `backend/.env.example`.
> - **Not Yet Implemented (Planned):** PostgreSQL database models and Alembic migrations, PyMuPDF resume processing, CrewAI six-agent orchestration, Groq/Gemini LLM integration, the deterministic Python scoring engine, recruitment business endpoints, automated tests, and RecruitIQ frontend pages.

---

## Table of Contents

- [1. High-Level System Architecture](#1-high-level-system-architecture)
- [2. Component Responsibilities](#2-component-responsibilities)
  - [2.1 Frontend (React + Vite)](#21-frontend-react--vite)
  - [2.2 Backend (FastAPI + Python Services)](#22-backend-fastapi--python-services)
  - [2.3 Database (PostgreSQL)](#23-database-postgresql)
  - [2.4 LLM Provider Layer (Groq & Gemini)](#24-llm-provider-layer-groq--gemini)
- [3. Six-Agent Execution Workflow](#3-six-agent-execution-workflow)
  - [3.1 Independent Execution of Job Analyzer and Resume Parser](#31-independent-execution-of-job-analyzer-and-resume-parser)
  - [3.2 Detailed Stage-by-Stage Responsibilities](#32-detailed-stage-by-stage-responsibilities)
- [4. Data Flow Between Components](#4-data-flow-between-components)
- [5. Technology and Deployment Architecture](#5-technology-and-deployment-architecture)
- [6. Security and Privacy Considerations](#6-security-and-privacy-considerations)

---

## 1. High-Level System Architecture

RecruitIQ follows a layered client-server architecture that cleanly separates the presentation layer, REST API and persistence layer, deterministic scoring logic, and multi-agent LLM orchestration.

```mermaid
flowchart TB
    User["Recruiter / Hiring Manager (Human Reviewer)"]
    FE["Frontend SPA (React + Vite + Axios)"]
    API["Backend REST API (FastAPI + Pydantic)"]
    PDF["PDF Text Extractor (PyMuPDF)"]
    Crew["CrewAI Orchestration Layer (6 AI Agents)"]
    Score["Deterministic Python Scoring Engine (Non-AI)"]
    LLM["LLM Provider Router (Primary: Groq | Fallback: Gemini)"]
    DB[("PostgreSQL Database (SQLAlchemy + Alembic)")]

    User <-->|"Reviews briefs, scores & interview guides"| FE
    FE <-->|"HTTPS / JSON + Multipart Upload"| API
    API --> PDF
    API <--> DB
    API --> Crew
    Crew <-->|"Structured prompts & JSON outputs"| LLM
    Crew <-->|"Structured match data -> deterministic score"| Score
```

### Architectural Principles
- **Separation of Concerns:** UI rendering, HTTP validation, database access, LLM inference, and numerical scoring reside in distinct modules (`frontend/`, `api/`, `repositories/`, `llm/`, `agents/`, `crews/`, `services/`).
- **Deterministic vs. Probabilistic Boundary:** LLMs handle unstructured language understanding, semantic matching, narrative synthesis, and question generation. All numerical scoring is isolated in a deterministic Python engine for reproducibility and auditability.
- **Human-in-the-Loop Control:** All outputs terminate in structured decision-support artifacts reviewed by human recruiters; no component executes automated hiring or rejection actions.

---

## 2. Component Responsibilities

### 2.1 Frontend (`frontend/`)
- **Technology:** React 19, Vite, Tailwind CSS v4 (`@tailwindcss/vite`), React Router, Axios, Lucide React.
- **Current State:** Initialized Vite + React starter template (`frontend/src/App.jsx`) with Tailwind CSS v4 configured in `frontend/vite.config.js` and `frontend/src/index.css` (`npm run build` verified). RecruitIQ UI pages and API client integration are **not yet implemented**.
- **Planned Responsibilities:**
  - Provide recruiter workflows to create/manage job descriptions and upload candidate resumes (PDF/text).
  - Trigger evaluation runs and display progress/status from the FastAPI backend.
  - Render structured candidate briefs: deterministic score breakdowns, matched vs. missing skills, qualitative evaluation notes, and tailored interview questions.
  - Enforce human review actions (e.g., reviewer notes, interview stage tracking) without automated pass/fail decisions.
  - Handle client-side routing and HTTP error states when communicating with the backend via Axios.

### 2.2 Backend (`backend/app/`)
- **Technology:** FastAPI, Uvicorn, Pydantic / Pydantic Settings, PyMuPDF *(planned)*, SQLAlchemy *(planned)*, CrewAI *(planned)*.
- **Current State:** **FastAPI foundation implemented and verified** (Uvicorn startup and Swagger UI at `/docs`). Placeholder `__init__.py` skeletons remain for unimplemented domain modules.
- **Implemented Modules:**
  - `app/core/config.py`: `Settings` (`pydantic_settings.BaseSettings`) loading environment variables from `backend/.env` via `ENV_FILE_PATH`, providing `get_settings()` (`@lru_cache`) and `settings`. Includes `parse_cors_origins` with `NoDecode` to safely parse comma-separated strings, JSON arrays, or lists into `CORS_ORIGINS`.
  - `app/api/routes/health.py`: Defines `GET /health` returning a typed `HealthResponse` (`status`, `app_name`, `version`) using `Depends(get_settings)` without exposing secrets or environment variables.
  - `app/api/router.py`: Central `api_router` registering the health router.
  - `app/main.py`: `create_application()` and `app` initializing `FastAPI` with `APP_NAME`, `APP_VERSION`, and `DEBUG`, configuring standard Python logging (`configure_logging`), async `lifespan` startup/shutdown logs, `CORSMiddleware` (`allow_origins=settings.CORS_ORIGINS`, `allow_credentials="*" not in settings.CORS_ORIGINS`, `allow_methods=["*"]`, `allow_headers=["*"]`), `api_router`, and `GET /` returning `RootResponse` (`name`, `version`, `status`, `docs_url`).
- **Planned / Not Yet Implemented Modules:**
  - `app/api/routes/` (recruitment routes): Job description, resume upload, and evaluation endpoints.
  - `app/schemas/`: Pydantic domain contracts for job profiles, candidate profiles, scoring, and evaluations.
  - `app/models/` & `app/repositories/`: SQLAlchemy ORM entities and repository classes encapsulating PostgreSQL queries.
  - `app/services/`: PyMuPDF PDF-to-text extraction and the **Deterministic Python Scoring Engine**.
  - `app/llm/`: Provider abstraction handling primary (Groq) and fallback (Gemini) LLM calls, retries, and timeout management.
  - `app/agents/` & `app/crews/`: Definitions of the six CrewAI agents, their tasks, and crew execution pipelines.

### 2.3 Database (PostgreSQL) — *Not Yet Implemented*
- **Technology:** PostgreSQL accessed via SQLAlchemy ORM, `psycopg[binary]`, and Alembic migrations.
- **Current State:** Dependencies declared in `backend/requirements.txt` and `DATABASE_URL` supported in `Settings` (`backend/app/core/config.py`); database connections, ORM models, and Alembic migrations are **not yet implemented**.
- **Planned Responsibilities:**
  - Persist raw and structured job descriptions (reusable across many candidates).
  - Persist candidate metadata, extracted resume text, and structured resume profiles.
  - Store evaluation runs, skill-matching results, deterministic score breakdowns (including scoring rule/weight versions), qualitative evaluations, and generated interview guides.
  - Maintain auditability so recruiters can trace how a score and summary were derived for a specific job-candidate pair.

### 2.4 LLM Provider Layer (`backend/app/llm/`) — *Not Yet Implemented*
- **Configured Providers (from `backend/.env.example` / `Settings`):**
  - **Primary:** Groq (`LLM_PRIMARY=groq`, `GROQ_API_KEY`)
  - **Fallback:** Google Gemini (`LLM_FALLBACK=gemini`, `GEMINI_API_KEY`)
- **Current State:** Configuration fields are loaded in `app/core/config.py`; LLM client wrappers and provider calls are **not yet implemented**.
- **Planned Responsibilities:**
  - Centralize model selection, temperature settings, and structured output formatting across all six CrewAI agents.
  - Route inference requests to Groq by default for low-latency processing, falling back to Gemini if Groq encounters rate limits, timeouts, or transient service errors.
  - Isolate provider-specific configuration from agent business logic.

---

## 3. Six-Agent Execution Workflow

RecruitIQ's evaluation pipeline consists of **seven sequential/modular stages**: **six CrewAI AI agents** plus **one Deterministic Python Scoring Engine (not an AI agent)** positioned between skill matching and qualitative evaluation.

```mermaid
flowchart LR
    JD["Raw Job Description"] --> JA["1. Job Analyzer Agent (AI Agent 1)"]
    Resume["Resume PDF / Text -> PyMuPDF"] --> RP["2. Resume Parser Agent (AI Agent 2)"]
    JA -->|"Structured Job Profile"| SM["3. Skill Matcher Agent (AI Agent 3)"]
    RP -->|"Structured Candidate Profile"| SM
    SM -->|"Matched & Missing Skills"| DSE["4. Deterministic Python Scoring Engine (Not an AI Agent)"]
    SM --> CE["5. Candidate Evaluator Agent (AI Agent 4)"]
    DSE -->|"Reproducible Score Breakdown"| CE
    CE -->|"Strengths & Gap Analysis"| IG["6. Interview Generator Agent (AI Agent 5)"]
    DSE --> IG
    JA --> IG
    RP --> IG
    CE --> RM["7. Recruitment Manager Agent (AI Agent 6)"]
    IG --> RM
    DSE --> RM
    RM --> Brief["Consolidated Human-Review Brief"]
```

### 3.1 Independent Execution of Job Analyzer and Resume Parser

The **Job Analyzer Agent** (Step 1) and the **Resume Parser Agent** (Step 2) operate on completely disjoint inputs and **have no dependency on each other**:
- **Job Analyzer Agent** only requires the raw job description text.
- **Resume Parser Agent** only requires the extracted candidate resume text.

Because of this independence, the architecture supports:
1. **Asynchronous / Decoupled Ingestion:** A recruiter can create and analyze a job description once, persist the structured job profile, and reuse it across dozens of candidates without re-running Step 1. Similarly, resumes can be parsed upon upload before being matched to specific roles.
2. **Parallel Execution:** When both a job description and a resume are submitted together for an ad-hoc analysis, Steps 1 and 2 can run concurrently before converging at the **Skill Matcher Agent** (Step 3).

### 3.2 Detailed Stage-by-Stage Responsibilities

| Step | Component | Type | Inputs | Outputs | Core Responsibility |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | **Job Analyzer Agent** | AI Agent 1 | Raw job description | Structured Job Profile (required skills, preferred skills, minimum experience, role responsibilities, domain keywords) | Normalizes ambiguous job postings into explicit, weighted-ready criteria. Runs independently of resume parsing. |
| **2** | **Resume Parser Agent** | AI Agent 2 | Extracted resume text (via PyMuPDF or plain text) | Structured Candidate Profile (technical/soft skills, roles, durations, education, projects, certifications) | Extracts factual candidate history into a consistent schema without inferring unstated qualifications. Runs independently of job analysis. |
| **3** | **Skill Matcher Agent** | AI Agent 3 | Structured Job Profile + Structured Candidate Profile | Structured Match Report (exact matches, semantic/adjacent matches, missing requirements, supporting resume evidence) | Performs semantic comparison (e.g., recognizing related frameworks or transferable experience) while citing resume evidence. |
| **4** | **Deterministic Python Scoring Engine** | **Pure Python Module (Not an AI Agent)** | Structured Match Report + Job Requirement Weights | Numerical sub-scores, overall fit score (0–100), penalty/bonus breakdown, scoring version metadata | Applies transparent, deterministic mathematical formulas in Python to compute reproducible scores free from LLM arithmetic errors or stochastic drift. |
| **5** | **Candidate Evaluator Agent** | AI Agent 4 | Structured Match Report + Deterministic Score Breakdown | Qualitative Evaluation (key strengths, skill/experience gaps, clarifying notes, alignment summary) | Translates structured matches and deterministic scores into clear, balanced prose for human reviewers—without making hire/reject recommendations. |
| **6** | **Interview Generator Agent** | AI Agent 5 | Job Profile + Candidate Profile + Evaluation Gaps + Score Breakdown | Tailored Interview Guide (role-specific technical questions, gap-probing questions, behavioral prompts, expected signal/rubrics) | Designs targeted questions to help interviewers validate claimed skills and investigate gaps efficiently. |
| **7** | **Recruitment Manager Agent** | AI Agent 6 | Score Breakdown + Qualitative Evaluation + Interview Guide | Consolidated Recruitment Brief | Synthesizes all prior outputs into a single executive-ready summary formatted for the RecruitIQ UI and human decision-makers. |

---

## 4. Data Flow Between Components

The end-to-end data flow for evaluating a candidate against a job description follows these steps:

```mermaid
sequenceDiagram
    actor Recruiter
    participant UI as Frontend (React)
    participant API as Backend (FastAPI)
    participant PDF as PyMuPDF Service
    participant DB as PostgreSQL
    participant Agents as CrewAI Agents (1-3, 5-7)
    participant Score as Python Scoring Engine (4)
    participant LLM as Groq / Gemini

    Recruiter->>UI: Submit Job Description & Upload Resume PDF
    UI->>API: POST job / resume / evaluation request
    API->>PDF: Extract text from uploaded PDF
    PDF-->>API: Normalized plain text
    API->>DB: Store raw job & candidate records

    par Independent Extraction
        API->>Agents: Run Job Analyzer Agent (Step 1)
        Agents->>LLM: Prompt for structured JD JSON
        LLM-->>Agents: Structured Job Profile
    and
        API->>Agents: Run Resume Parser Agent (Step 2)
        Agents->>LLM: Prompt for structured Resume JSON
        LLM-->>Agents: Structured Candidate Profile
    end

    API->>DB: Persist structured Job & Candidate profiles
    Agents->>LLM: Run Skill Matcher Agent (Step 3)
    LLM-->>Agents: Structured Match Report

    API->>Score: Pass Match Report to Deterministic Engine (Step 4)
    Score-->>API: Reproducible scores & breakdown

    Agents->>LLM: Run Candidate Evaluator Agent (Step 5)
    LLM-->>Agents: Strengths, gaps & rationale

    Agents->>LLM: Run Interview Generator Agent (Step 6)
    LLM-->>Agents: Tailored interview questions & rubrics

    Agents->>LLM: Run Recruitment Manager Agent (Step 7)
    LLM-->>Agents: Consolidated human-review brief

    API->>DB: Persist scores, evaluation, interview guide & brief
    API-->>UI: Return structured evaluation payload
    UI-->>Recruiter: Display transparent brief for human decision
```

---

## 5. Technology and Deployment Architecture

### Runtime Configuration *(Implemented)*
Configuration is centralized via environment variables (`backend/.env` / `backend/.env.example`) and loaded through `Settings` (`pydantic-settings`) in [backend/app/core/config.py](../backend/app/core/config.py):
- **Application & Server:** `APP_NAME`, `APP_VERSION`, `APP_ENV`, `DEBUG`, `HOST`, `PORT`
- **Database *(connection not yet implemented)*:** `DATABASE_URL`
- **LLM Routing *(integration not yet implemented)*:** `LLM_PRIMARY` (`groq`), `LLM_FALLBACK` (`gemini`), `GROQ_API_KEY`, `GEMINI_API_KEY`
- **Web Security / CORS *(implemented in `app/main.py`)*:** `CORS_ORIGINS` (default `http://localhost:5173`, parsed into a list of allowed origins by `parse_cors_origins` and applied via FastAPI `CORSMiddleware`)

### Current Verified API Surface
- `GET /`: Basic application metadata (`name`, `version`, `status`, `docs_url`).
- `GET /health`: Non-sensitive health check (`status`, `app_name`, `version`).
- `GET /docs`: FastAPI Swagger UI (verified with Uvicorn startup).

### Target Deployment Topology *(Planned)*
1. **Frontend Tier:** Vite builds the React application into static HTML/CSS/JS bundles (`frontend/dist/`), suitable for static hosting or CDN distribution.
2. **Backend API Tier:** FastAPI served by Uvicorn workers behind a TLS-terminating reverse proxy. Long-running agent evaluations can be decoupled with asynchronous task execution as load grows.
3. **Data Tier:** Managed PostgreSQL instance with connection pooling and schema migrations tracked in Alembic.
4. **External Inference Tier:** Outbound TLS connections from the backend to Groq (primary) and Google Gemini (fallback) APIs. The frontend never communicates directly with LLM providers or holds API keys.
5. **Automation Tier:** `.github/workflows/` is reserved for future CI checks (`pytest`, `eslint`, `vite build`).

---

## 6. Security and Privacy Considerations

Recruitment systems process sensitive personal data and inform high-stakes human decisions. The RecruitIQ architecture incorporates the following safeguards:

- **Secrets Management:** API keys (`GROQ_API_KEY`, `GEMINI_API_KEY`) and database credentials (`DATABASE_URL`) are injected strictly via environment variables on the backend. `.env` files are excluded from Git via `.gitignore`, and only `backend/.env.example` is tracked.
- **PII Protection & Data Minimization:** Resumes contain personally identifiable information (names, emails, phone numbers, addresses, employment history). The architecture supports minimizing PII passed to external LLM prompts where not required for skill/experience evaluation, enforcing TLS in transit, and applying encryption at rest and retention controls in PostgreSQL.
- **Upload & Input Validation:** Uploaded files must be validated for allowed MIME types (e.g., PDF), maximum file size, and structural integrity before PyMuPDF extraction. All API payloads are strictly validated with Pydantic schemas.
- **Prompt Injection Mitigation:** Raw resume and job description texts are untrusted user inputs. Agent prompts must isolate candidate/job text as structured data blocks and validate all LLM outputs against strict Pydantic schemas before passing data to the deterministic scoring engine or persisting to PostgreSQL.
- **CORS & Access Boundaries:** `CORS_ORIGINS` restricts browser access to trusted frontend origins. Production deployments should enforce authentication, role-based access control (RBAC) for recruiter/hiring-manager access, and rate limiting on evaluation endpoints.
- **Responsible AI & Auditability:**
  - **No Automated Decisions:** RecruitIQ never issues automated hire or reject decisions; it generates decision-support briefs for human reviewers.
  - **Traceable Scoring:** Storing the deterministic scoring formula version alongside match evidence ensures every numerical score can be explained, reproduced, and audited.
