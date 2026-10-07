# 🎙️ AI Interview Coach

### AI-Powered Conversational Interview Platform

> **Practice smarter. Interview better. Improve with evidence.**

AI Interview Coach is an AI-powered conversational interview simulation platform that transforms a target role or job description into a structured, role-specific interview, conducts adaptive multi-turn conversations, evaluates candidate responses using evidence-grounded LLM workflows, and generates actionable performance insights.

Unlike a conventional chatbot, the system is designed as a **structured conversational workflow** with explicit state management, separate interviewer and evaluator pipelines, deterministic workflow control, versioned prompts, structured outputs, automated evaluation, and persistent performance analytics.

---

## ✨ Overview

Preparing for interviews often means practicing with generic questions and receiving subjective feedback.

AI Interview Coach approaches the problem differently.

A candidate provides a target role and optionally a job description. The system analyzes the requirements, creates an interview blueprint, conducts a multi-turn interview, evaluates responses against structured rubrics, and produces an evidence-based performance report.

### Core Pipeline

```text
Job Role / Job Description
            │
            ▼
    ┌─────────────────┐
    │   Role Analyzer │
    └────────┬────────┘
             │
             ▼
       RoleProfile
             │
             ▼
 ┌──────────────────────┐
 │ Interview Blueprint  │
 │      Generator       │
 └──────────┬───────────┘
            │
            ▼
    Interview Blueprint
            │
            ▼
 ┌──────────────────────┐
 │ Conversation          │
 │ Orchestrator          │
 └──────────┬───────────┘
            │
            ▼
 ┌──────────────────────┐
 │   LLM Interviewer    │
 └──────────┬───────────┘
            │
            ▼
       Candidate Answer
            │
            ▼
 ┌──────────────────────┐
 │   Evaluation Engine  │
 └──────────┬───────────┘
            │
            ▼
  Evidence + Scores + Gaps
            │
            ▼
 ┌──────────────────────┐
 │ Feedback / Report     │
 │       Engine          │
 └──────────┬───────────┘
            │
            ▼
      Final Report
            │
            ▼
       PostgreSQL
            │
            ▼
      Analytics / History

**🎯 Key Features**

- 🧠 Role and Job Description analysis
- 📋 Structured interview blueprint generation
- 💬 Multi-turn conversational interviews
- 🎭 Role-based interviewer persona
- 🔍 Adaptive follow-up questions
- 🧪 Separate LLM evaluation workflow
- 📊 Rubric-based response evaluation
- 🧾 Evidence-grounded scoring
- 💡 Personalized improvement recommendations
- 🔄 Zero-shot and few-shot evaluation strategies
- 📝 Version-controlled prompt registry
- 🎙️ Text and voice interview modes
- 🗣️ Browser Web Speech API integration
- 📈 Performance analytics and historical comparison
- 🧪 Automated benchmark and regression evaluation
- 🔐 JWT authentication
- 🛡️ Prompt-injection and untrusted-input boundaries
- 🐘 PostgreSQL persistence
- 🐳 Dockerized development environment
- ⚙️ CI with automated linting, type checking and tests

**🏗️ System Architecture**

flowchart TB

    User["👤 Candidate"]

    subgraph Frontend["Frontend — React + TypeScript"]
        UI["Interview UI"]
        Voice["Voice Layer"]
        Dashboard["Dashboard"]
        Report["Report & Analytics"]
    end

    subgraph API["Backend — FastAPI"]
        Auth["Authentication"]
        Session["Session Manager"]
        Orchestrator["Conversation Orchestrator"]
        RoleAnalyzer["Role Analyzer"]
        Blueprint["Interview Blueprint Generator"]
        Interviewer["Interviewer Engine"]
        Evaluator["Evaluation Engine"]
        ReportEngine["Report Engine"]
        LLMGateway["LLM Gateway"]
    end

    subgraph AI["LLM Providers"]
        OpenAI["OpenAI"]
        Anthropic["Anthropic"]
        Fake["FakeLLMProvider"]
    end

    subgraph Data["Persistence"]
        PostgreSQL[("PostgreSQL")]
    end

    subgraph Eval["Evaluation Infrastructure"]
        Benchmark["Benchmark Harness"]
        Metrics["Metrics & Regression"]
        PromptRegistry["Prompt Registry"]
    end

    User --> Frontend

    UI --> API
    Voice --> UI
    Dashboard --> API
    Report --> API

    Auth --> PostgreSQL
    Session --> PostgreSQL

    RoleAnalyzer --> LLMGateway
    Blueprint --> LLMGateway
    Interviewer --> LLMGateway
    Evaluator --> LLMGateway
    ReportEngine --> LLMGateway

    LLMGateway --> OpenAI
    LLMGateway --> Anthropic
    LLMGateway --> Fake

    Orchestrator --> Interviewer
    Orchestrator --> Evaluator
    Orchestrator --> PostgreSQL

    RoleAnalyzer --> Blueprint
    Blueprint --> Orchestrator

    Evaluator --> ReportEngine
    ReportEngine --> PostgreSQL

    PromptRegistry --> Interviewer
    PromptRegistry --> Evaluator

    Benchmark --> LLMGateway
    Benchmark --> Metrics
    Metrics --> PromptRegistry

**🧠 Architectural Principles**
The system is built around several core principles.
1. Interviewer ≠ Evaluator
The interviewer is optimized for:
- natural conversation
- probing
- role-specific questioning
- maintaining candidate engagement
The evaluator is optimized for:
- consistent scoring
- rubric adherence
- evidence extraction
- identifying gaps
They use separate prompts, schemas and code paths.

                    ┌─────────────────────┐
                    │    Interviewer      │
                    │                     │
Candidate ◄────────►│ Natural Conversation│
                    └─────────────────────┘


                    ┌─────────────────────┐
Candidate Answer ──►│     Evaluator       │
                    │                     │
                    │ Rubric + Evidence   │
                    │ + Score + Gaps      │
                    └─────────────────────┘

2. LLM generates content; Python controls workflow
The LLM does not decide the application's state transitions.

              LLM
               │
       ┌───────┴────────┐
       │ Generates      │
       │ structured     │
       │ content        │
       └───────┬────────┘
               │
               ▼
       Pydantic Validation
               │
               ▼
       Python Orchestrator
               │
       ┌───────┼───────────┐
       ▼       ▼           ▼
    FOLLOWUP  ADVANCE     CLOSE

3. Evidence over generic encouragement
Every evaluation is designed to be grounded in the candidate's actual response.

Candidate Answer
       │
       ▼
   Evaluation
       │
       ├──── Score
       ├──── Strengths
       ├──── Gaps
       └──── Evidence
                │
                ▼
       Grounding Validation
                │
                ▼
         Final Evaluation

**🔄 Interview Workflow**
stateDiagram-v2

    [*] --> SESSION_CREATED

    SESSION_CREATED --> ROLE_ANALYSIS

    ROLE_ANALYSIS --> BLUEPRINT_GENERATION

    BLUEPRINT_GENERATION --> INTERVIEW_READY

    INTERVIEW_READY --> ASK_PRIMARY

    ASK_PRIMARY --> WAITING_FOR_ANSWER

    WAITING_FOR_ANSWER --> EVALUATE

    EVALUATE --> FOLLOW_UP
    EVALUATE --> NEXT_PRIMARY
    EVALUATE --> CLOSE

    FOLLOW_UP --> WAITING_FOR_ANSWER

    NEXT_PRIMARY --> WAITING_FOR_ANSWER

    CLOSE --> REPORT_GENERATION

    REPORT_GENERATION --> COMPLETED

    COMPLETED --> [*]

**🧩 Role → Interview Pipeline**

flowchart LR

    JD["Job Description"]

    JD --> RA["Role Analyzer"]

    RA --> RP["RoleProfile"]

    RP --> BG["Interview Blueprint Generator"]

    BG --> IB["InterviewBlueprint"]

    IB --> OR["Conversation Orchestrator"]

    OR --> IQ["Primary Question"]

    IQ --> CA["Candidate Answer"]

    CA --> EV["Evaluation Engine"]

    EV --> DEC{"Decision"}

    DEC -->|"Evidence incomplete"| FU["Follow-up"]
    DEC -->|"Evidence sufficient"| NEXT["Next Question"]
    DEC -->|"Interview complete"| CLOSE["Close"]

    FU --> CA
    NEXT --> CA
    CLOSE --> REPORT["Final Report"]

**🧠 Prompt Engineering Architecture**

Prompt engineering is treated as an auditable engineering component rather than scattered prompt strings inside application code.

                    Prompt Registry
                          │
             ┌────────────┼────────────┐
             │            │            │
             ▼            ▼            ▼
        Interviewer   Evaluator     Report
          Prompts       Prompts      Prompts
             │            │            │
             ▼            ▼            ▼
          Persona      Rubric       Summary
          Role         Evidence      Context
          Context      Scoring       Scores

Prompt Strategies
Zero-Shot
The evaluator receives:
- role
- competency
- rubric
- constraints
- candidate answer
without demonstrations.
Few-Shot
The evaluator additionally receives curated examples showing how candidate evidence maps to evaluation scores.
The project is designed to make zero-shot vs few-shot behavior measurable rather than treating prompt changes as subjective improvements. AI_Interview_Coach_Complete_Pro…

**🧪 Evaluation Architecture**

The project includes a repeatable evaluation harness for measuring prompt and model behavior.

flowchart TB

    Dataset["Versioned Benchmark Dataset"]

    Dataset --> Runner["Benchmark Runner"]

    Runner --> ZeroShot["Zero-Shot"]
    Runner --> FewShot["Few-Shot"]

    ZeroShot --> Metrics["Metrics Engine"]
    FewShot --> Metrics

    Metrics --> Results["Evaluation Results"]

    Results --> Thresholds["Regression Thresholds"]

    Thresholds --> Gate{"Pass?"}

    Gate -->|Yes| Approved["Approved"]
    Gate -->|No| Regression["Regression Detected"]

    Planned evaluation dimensions include:
- schema validity
- evaluator agreement
- follow-up relevance
- question-to-competency mapping
- evidence grounding
- unsupported evidence rate
- prompt consistency
- latency
- regression detection

**🗄️ Data Architecture**

erDiagram

    USERS ||--o{ SESSIONS : creates
    SESSIONS ||--o{ TURNS : contains
    TURNS ||--o{ EVALUATIONS : produces
    SESSIONS ||--o{ LLM_CALLS : records
    SESSIONS ||--o{ EVALUATION_RUN_CASES : evaluates
    PROMPT_VERSIONS ||--o{ LLM_CALLS : used_by

    USERS {
        uuid id PK
        string email
        string password_hash
        datetime created_at
    }

    SESSIONS {
        uuid id PK
        uuid user_id FK
        string role
        string status
        jsonb config
        datetime started_at
        datetime completed_at
    }

    TURNS {
        uuid id PK
        uuid session_id FK
        int turn_no
        text interviewer_text
        text candidate_text
        string input_mode
        datetime created_at
    }

    EVALUATIONS {
        uuid id PK
        uuid turn_id FK
        int score
        jsonb evidence
        jsonb strengths
        jsonb gaps
        jsonb flags
        string evaluator_variant
    }

    LLM_CALLS {
        uuid id PK
        uuid session_id FK
        string provider
        string model
        int latency_ms
        int input_tokens
        int output_tokens
        boolean schema_valid
    }

    PROMPT_VERSIONS {
        uuid id PK
        string name
        string version
        string content_hash
        string model
    }

    EVALUATION_RUN_CASES {
        uuid id PK
        string dataset_version
        string case_id
        jsonb result
        boolean passed
    }

**🎙️ Voice Architecture**

flowchart LR

    Candidate["🎤 Candidate"]

    Browser["Browser"]

    SpeechRecognition["Web Speech API\nSpeechRecognition"]

    MediaRecorder["MediaRecorder\nFallback"]

    STT["Server STT\nFallback"]

    API["FastAPI"]

    Engine["Conversation Engine"]

    TTS["Web Speech API\nspeechSynthesis"]

    Candidate --> Browser

    Browser --> SpeechRecognition
    Browser --> MediaRecorder

    SpeechRecognition --> API
    MediaRecorder --> STT
    STT --> API

    API --> Engine

    Engine --> API

    API --> Browser

    Browser --> TTS
    TTS --> Candidate

Primary voice path
- Browser SpeechRecognition
- Browser speechSynthesis
Fallback
- MediaRecorder
- POST /voice/transcribe
- configured speech-to-text provider
Audio is not persisted by the application.

**🛠️ Technology Stack**
**Backend**
| Technology | Purpose |
|---|---|
| **Python ≥ 3.12** | Core application language |
| **FastAPI** | REST API |
| **Uvicorn** | ASGI server |
| **Pydantic v2** | Validation and structured outputs |
| **SQLAlchemy 2.0 Async** | Database access |
| **asyncpg** | PostgreSQL driver |
| **Alembic** | Database migrations |
| **PostgreSQL 16** | Persistence and analytics |
| **OpenAI SDK** | LLM provider |
| **Anthropic SDK** | Alternative LLM provider |
| **httpx** | HTTP communication |
| **tenacity** | Retry handling |
| **PyYAML** | Prompt configuration |
| **Jinja2** | Prompt templating |
| **PyJWT** | JWT authentication |
| **bcrypt** | Password hashing |
| **rapidfuzz** | Evidence grounding |
| **structlog** | Structured logging |
| **pandas / NumPy** | Evaluation analysis |
| **scikit-learn** | Evaluation metrics |
| **pytest** | Testing |
| **ruff** | Linting/formatting |
| **mypy** | Static type checking |

**Frontend**
| Technology | Purpose |
|---|---|
| **React 18** | UI framework |
| **TypeScript** | Type-safe frontend development |
| **Vite** | Frontend tooling |
| **Tailwind CSS** | Styling |
| **React Router** | Routing |
| **TanStack Query** | Server state |
| **React Context + Hooks** | Client state |
| **Recharts** | Analytics visualizations |
| **React Hook Form** | Form handling |
| **Zod** | Client-side validation |
| **Web Speech API** | Browser STT/TTS |
| **MediaRecorder** | Voice fallback |
| **Vitest** | Frontend testing |
| **React Testing Library** | Component testing |

Infrastructure
| Technology | Purpose |
|---|---|
| **Docker** | Containerization |
| **Docker Compose** | Local multi-service environment |
| **GitHub Actions** | CI |
| **Git/GitHub** | Source control |
| **Makefile** | Development commands |


**🧠 Technical Highlights**

Structured LLM workflows
LLM outputs are validated through structured schemas before being consumed by downstream components.

Deterministic orchestration
The LLM generates content, while application logic controls state and workflow.

Evidence-grounded evaluation
Scores are tied to candidate evidence rather than generic model-generated encouragement.

Prompt experimentation
Zero-shot and few-shot evaluator strategies provide a measurable framework for prompt experimentation.

Provider abstraction
The application is designed around an internal LLM gateway rather than coupling business logic directly to a provider SDK.

Reproducibility
Prompt versions, model IDs, rubric versions and dataset versions can be recorded alongside evaluation results.