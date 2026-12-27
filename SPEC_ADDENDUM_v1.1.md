# AI Interview Coach — Spec Addendum v1.1 (Portfolio Extensions)

> **Applies to:** `AI_Interview_Coach_Build_Spec.md` (the "base spec").
> **Status:** Accepted. Written 2026-12-22.
> **Audience:** the coding agent (Claude Code) and the owner.

---

## 0. How this addendum relates to the base spec (read first)

1. The **base spec stays authoritative** for everything it already defines: architecture, schema, prompts, state machine, evaluation harness, testing, phases 1–10, and the hard rules **R1–R10** (§0.2). Nothing here relaxes any hard rule.
2. This addendum adds **seven extensions (E1–E7)** and updates the **phase plan** (§9 below). It overrides the base spec **only** where a section below explicitly says "Overrides base §X".
3. The base spec's **non-goals (§1.4) still apply in full**. In particular: no RAG, vector databases, LangChain/LlamaIndex, or agent frameworks. Section 8 below adds more non-goals.
4. Every extension follows the base spec's working rules:
   - Alembic migrations only (ADR-016).
   - Prompts only in versioned YAML (R3).
   - `FakeLLMProvider` in all tests (R2).
   - Untrusted text wrapped in delimiter tags (R7).
   - No content logging (R8).
   - No made-up metrics (R9).
5. New decisions go in `docs/DECISIONS.md` as **ADR-021 onwards**. Progress goes in `docs/PROGRESS.md` per phase.

### 0.1 Why these extensions exist

The owner is a final-year CSE student. This project is her **flagship portfolio project** for *Applied AI and Backend Engineering* roles. The base spec already proves:
- LLM workflow design
- Prompt engineering (zero-shot vs few-shot, persona, versioning)
- Automated evaluation
- Voice as an I/O layer
- Async backend
- Testing

The extensions close the remaining gaps that a recruiter checks:

| Gap | Extension |
|---|---|
| "Is it personalised to me, or generic?" | **E1** Resume-aware interviews |
| "Is the evaluator actually reliable?" | **E2** Human calibration study (inter-rater agreement) |
| "Has anyone real used it?" | **E3** Pilot with real users + in-app feedback |
| "What does it cost and how fast is it?" | **E4** Cost and latency analytics |
| "Is it deployed properly in the cloud?" | **E5** AWS deployment with Terraform + CD |
| "Does it hold up under load?" | **E6** Load test with Locust |
| "Was the UI designed, or just thrown together?" | **E7** Design-first frontend (owner designs in Figma) |

### 0.2 Current repository state (verify before continuing)

Phase 0 is **done**. These files already exist and were written against the base spec, but have **not** been verified by tests:
- `app/core/*`: config, enums, errors, `llm_gateway.py`, logging, sanitize, security
- `app/db/*`: base, database, models, repositories
- `alembic/versions/0001_initial.py`
- `app/prompts/registry.py` and all v1 prompt YAMLs

**Phase 1 MUST begin by auditing these files against the base spec:** schema vs §8.3 DDL, gateway vs §11.2, registry vs §11.3, enums vs §4.2. Fix any differences, add the missing tests, and only then continue. Do not rewrite working code for style alone. Record the audit result in `docs/PROGRESS.md`.

---

## 1. E1 — Resume-aware interviews (CandidateProfile)

**Goal:** the interview asks about *the candidate's own projects and experience*, not only generic role questions.

**Not RAG:** this is a single structured-extraction LLM call over one short document. There are no embeddings, no vector store and no retrieval step. Do not describe it as RAG anywhere, including the README.

### 1.1 User flow

1. On **New Session** setup, the candidate may optionally upload a resume (PDF or DOCX, ≤ 2 MB) or paste resume text (≤ `MAX_RESUME_CHARS`, default 20,000).
2. The backend extracts text, then calls the LLM once to produce a validated `CandidateProfile`.
3. The candidate sees the extracted profile on a review screen. They can remove any project or skill before continuing. This step is the human-in-the-loop correction.
4. The Blueprint Generator receives the confirmed profile. Up to `MAX_PROFILE_ANCHORED_QUESTIONS` questions (default 2) are **anchored** to specific items in the profile, e.g. *"You built Retrievo with a refusal guardrail — how did you choose the threshold?"*
5. Profiles are reusable: the candidate can pick a saved profile for future sessions.

### 1.2 Text extraction

- PDF: `pypdf`. DOCX: `python-docx`. Plain text: as-is.
- Run extraction in a worker thread (`asyncio.to_thread`) so it doesn't block the event loop.
- Reject scanned or image-only PDFs that yield fewer than 200 characters with error code `RESUME_UNREADABLE` (422). There is no OCR in v1.
- Normalise whitespace and truncate to `MAX_RESUME_CHARS`.
- **Never store raw resume text or the uploaded file.** Store only `source_sha256` (hash of the normalised text) and the extracted profile. This follows R8.

### 1.3 Schemas (`app/schemas/profile.py`)

```python
class ProfileProject(StrictModel):
    name: str                    # <= 120 chars
    summary: str                 # <= 400 chars, from the resume, no invention
    technologies: list[str]      # <= 15 items
    claimed_metrics: list[str]   # verbatim numeric claims from the resume, e.g. "4,200+ RPS"; may be empty

class ProfileExperience(StrictModel):
    organisation: str
    title: str
    start: str | None            # free text as written ("Dec'26")
    end: str | None
    highlights: list[str]        # <= 5, verbatim or near-verbatim

class CandidateProfile(StrictModel):
    headline: str | None
    skills: list[str]            # <= 40
    projects: list[ProfileProject]        # <= 8
    experience: list[ProfileExperience]   # <= 6
    education: list[str]         # <= 3
    certifications: list[str]    # <= 20
```

**Grounding check (reuse `evaluation/grounding.py`, D7):**
- Every `claimed_metrics` item and every `ProfileProject.name` MUST appear in the normalised resume text: exact substring first, then RapidFuzz ≥ 85.
- Drop ungrounded items, record the count as `ungrounded_item_count`, and show the count on the review screen.
- This stops the profile from inventing projects.

### 1.4 Database (new Alembic migration `0002_candidate_profiles.py`)

```sql
CREATE TABLE candidate_profiles (
    id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id                uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label                  text NOT NULL,                      -- user-visible name, e.g. "SWE resume Dec 2026"
    source_sha256          char(64) NOT NULL,
    profile                jsonb NOT NULL,                     -- CandidateProfile after user edits
    ungrounded_item_count  int NOT NULL DEFAULT 0,
    prompt_version_id      bigint REFERENCES prompt_versions(id),
    created_at             timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, source_sha256)
);
```

Other schema changes:
- **`llm_calls.purpose`:** extend the CHECK constraint to include `'candidate_profile'`. Update the `LLMPurpose` enum and the frontend `types.ts` to match.
- **`sessions.config`:** add optional `candidate_profile_id`. Validate that the profile belongs to the session's user (otherwise 404).
- **Blueprint question schema:** add optional `anchor` = `{ "kind": "project"|"experience", "name": str }`. Overrides base §9 (additive field only).

### 1.5 Planner changes

- **New prompt `app/prompts/planner/candidate_profile.v1.yaml`:**
  - Role: résumé parser.
  - Output: `CandidateProfile` JSON only.
  - Rules: never infer skills that aren't written; copy numbers verbatim; resume text wrapped in `<resume>` tags as untrusted data (R7).
- **`planner/blueprint` → new version `blueprint.v2.yaml`:**
  - Receives the profile in a delimited `<candidate_profile>` block.
  - Anchors at most `MAX_PROFILE_ANCHORED_QUESTIONS` questions.
  - Anchored questions MUST still map to a RoleProfile competency.
  - Anchored questions MUST sit in `core` or `scenario` stages only.
  - Register the new version, keep v1, and update `active.yaml` and `CHANGELOG.md`.
- **Stage mix (§14.2) is unchanged.** Anchoring changes *which* questions are asked, not how many per stage. The D12 validator gets one extra check: the anchored count is ≤ the limit and only in allowed stages.
- **Information barrier (R4):**
  - The interviewer MAY see the anchor `name`, because it needs it to ask the question.
  - The interviewer MUST NOT see `claimed_metrics` as "facts to verify". It is told only the question text and the anchor name.
  - The evaluator receives the anchor so it can judge whether the answer actually explains the claimed project.

### 1.6 API

| Method | Path | Notes |
|---|---|---|
| POST | `/profiles` | multipart (`file`) **or** JSON (`text`); returns `ProfileDraftOut` (profile + `ungrounded_item_count`); rate-limited 5/min |
| PUT | `/profiles/{id}` | save the user-edited profile (removals only; adding new items is not allowed — 422) |
| GET | `/profiles` | list own profiles |
| DELETE | `/profiles/{id}` | hard delete |

### 1.7 Tests

- **Unit:**
  - PDF/DOCX/text extraction, using fixture files in `tests/fixtures/resumes/` (synthetic resumes only — never real people's).
  - Rejection of image-only PDFs.
  - Grounding drops invented projects.
  - Profile edit rejects additions.
  - Blueprint v2 anchoring respects the limit and the allowed stages.
- **Benchmark:** add **4 cases** to `planner_cases` (a strong resume, a sparse resume, a resume containing a prompt injection, a resume that doesn't match the role). Metrics: profile schema validity, ungrounded-item rate, anchored-question relevance (judge).
- **API:** a user cannot attach another user's profile (404).

**DoD:** upload a synthetic resume → review screen → session whose blueprint contains ≤ 2 anchored questions → full interview → report. All tests green.

---

## 2. E2 — Human calibration study (inter-rater agreement)

**Goal:** turn "the evaluator agrees with my labels" into "the evaluator agrees with humans about as well as humans agree with each other". That is a much stronger claim.

### 2.1 Dataset change (overrides base §17 label format; additive)

`evaluation/datasets/evaluator_cases.v2.jsonl` copies v1 and replaces the single `reference.score_min/score_max` + `labeled_by` with:

```json
"labels": [
  {"labeler": "L1", "score": 4},
  {"labeler": "L2", "score": 3},
  {"labeler": "L3", "score": 4}
],
"reference": { "score_min": 3, "score_max": 4, ... }   // still used for in-range accuracy
```

- Labelers are **pseudonymous IDs** (L1 = owner). No names or emails in the repo.
- At least **2 labelers on every case**; target 3 on ≥ 20 cases.
- Labelers score **independently**, using only the rubric (§13) and the answer. They never see LLM output or each other's scores. The owner collects labels through a Google Form or spreadsheet and enters them; the agent only writes the import script.

### 2.2 Script and metrics (`evaluation/agreement.py`, `make agreement`)

Compute and write `results/agreement/<date>.json` and a Markdown table:
- Human–human agreement: **quadratic-weighted Cohen's kappa** for each labeler pair, plus mean pairwise kappa.
- LLM–human: weighted kappa of the evaluator's final score against each labeler, and against the **human consensus** (median score).
- Mean absolute error against consensus; exact-match and within-±1 rates.
- Report every metric separately for `zero_shot` and `few_shot`.
- Always print **N cases and N labelers** next to every number.

### 2.3 Honesty rules

- If human–human kappa is below 0.4, the README must say the rubric is ambiguous for those cases and list them. Do not hide this.
- Never drop a case because the LLM disagreed with it.

**DoD:** `make agreement` runs on v2 with real labels and the README results table shows both comparisons with N.

---

## 3. E3 — Pilot with real users + in-app feedback

**Goal:** real usage numbers, e.g. *"piloted with N students, X completed interviews, average rating Y/5"*.

### 3.1 Feedback (new migration `0003_session_feedback.py`)

```sql
CREATE TABLE session_feedback (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id       uuid NOT NULL UNIQUE REFERENCES sessions(id) ON DELETE CASCADE,
    rating           smallint NOT NULL CHECK (rating BETWEEN 1 AND 5),
    feedback_useful  smallint NOT NULL CHECK (feedback_useful BETWEEN 1 AND 5),  -- "How useful was the report?"
    would_recommend  boolean NOT NULL,
    comment          text CHECK (char_length(comment) <= 1000),
    created_at       timestamptz NOT NULL DEFAULT now()
);
```

- `POST /sessions/{id}/feedback`: allowed only when the session status is `completed`; once only (409 on repeat).
- UI: a small, optional card at the bottom of the Report page. It is never blocking and never a pop-up.

### 3.2 Pilot analytics (adds to base §8.6 — queries **H**)

**Query H** (pilot summary): distinct users; sessions created vs completed (completion rate); median session duration; median turns per session; mean `rating` and `feedback_useful`; % `would_recommend`. Filter by date range. Expose it at `GET /analytics/pilot`, restricted to users whose email is in the `ADMIN_EMAILS` env list. This is an admin check, not a full role system.

### 3.3 Consent and privacy

- At registration, add a required checkbox: *"I understand this is a practice tool; anonymised usage statistics may be reported."* Store `consented_at` on `users` (part of migration 0003).
- Pilot users must not paste real employer confidential information. Show this warning on the session setup screen.
- The data deletion endpoints from the base spec must also delete feedback (they cascade).

**DoD:** the feedback card works; query H returns correct numbers against seeded data (hand-computed expectations in `test_sql_analytics`).

---

## 4. E4 — Cost and latency analytics

**Goal:** credible engineering numbers, e.g. *"median cost per interview ₹X, p95 interviewer latency Y s"*.

- **Config:** `LLM_PRICE_TABLE` (JSON env var) mapping `model → {input_per_1m, output_per_1m, currency}`. **The owner fills real prices** from provider pricing pages. Never hard-code prices; unknown models give `cost = NULL`, not 0.
- **`llm_calls`:** add nullable `cost_estimate numeric(12,6)`, computed when the row is written. Part of migration 0003.
- **Query I:** cost per **completed** session (sum per session → p50/p95/mean), split by purpose.
- **Query J:** latency p50/p95 per `purpose` and per `provider/model`, plus the schema-valid-first-try rate per purpose.
- Show both on the Dashboard in an "Engineering metrics" panel. It is visible to admins only (same `ADMIN_EMAILS` rule).

**DoD:** queries I and J are tested with hand-computed fixtures; the panel renders; NULL costs are shown as "unknown", never as 0.

---

## 5. E5 — AWS deployment with Terraform + continuous deployment

**Overrides base §21.6** for the production target. Keep Docker Compose for local development exactly as the base spec describes.

### 5.1 Target architecture

```text
Browser ──HTTPS──▶ CloudFront ──/*────▶ S3 (React build, private, OAC)
                         └────/api/*──▶ ALB ──▶ ECS Fargate service "api" (FastAPI)
                                                    │
                                                    ├──▶ RDS PostgreSQL 16 (private subnets)
                                                    ├──▶ Secrets Manager (JWT_SECRET, API keys, DATABASE_URL)
                                                    └──▶ CloudWatch Logs (+ alarms)
```

### 5.2 Terraform (`infra/terraform/`)

Layout:
- `modules/network`
- `modules/database`
- `modules/app`
- `modules/frontend`
- `envs/prod/` (main.tf, variables.tf, outputs.tf, backend.tf)

Each component:
- **State:** S3 backend with DynamoDB locking. Create the state bucket once with a small bootstrap script, documented in the README.
- **Network:** VPC with 2 public + 2 private subnets across 2 AZs. **No NAT gateway** (cost). Fargate tasks run in public subnets with `assign_public_ip=true`; their security group allows inbound **only from the ALB security group**. RDS sits in private subnets; its security group allows 5432 only from the app security group. Record this choice as an ADR with its trade-off.
- **RDS:** PostgreSQL 16, `db.t4g.micro`, 20 GB gp3, encrypted, 7-day automated backups, deletion protection on, not publicly accessible.
- **ECR:** one repo `ai-interview-coach-api`, scan on push, lifecycle policy keeping the last 10 images.
- **ECS:** Fargate cluster; `api` service with 1 task (0.5 vCPU / 1 GB), health check `GET /health`, deployment circuit breaker with rollback enabled. A separate **one-off task definition `migrate`** runs `alembic upgrade head`.
- **ALB:** HTTPS listener (ACM certificate if the owner has a domain; otherwise CloudFront's default certificate in front and an HTTP-only ALB restricted to CloudFront via managed prefix list). Idle timeout 90 s, matching base §19.4.
- **Frontend:** private S3 bucket + CloudFront with Origin Access Control; SPA fallback (403/404 → `/index.html`); second origin for `/api/*` → ALB with caching disabled.
- **Secrets:** all secrets in Secrets Manager and injected as ECS `secrets`. **Nothing secret in Terraform variables or state outputs.**
- **Observability:** CloudWatch log group with 30-day retention (JSON logs from structlog). Alarms: ALB 5xx > 5 in 5 min, unhealthy targets ≥ 1, RDS CPU > 80%, RDS free storage < 2 GB. An SNS topic emails the owner (email is a Terraform variable).
- **Cost guard:** an AWS Budgets monthly budget (amount is an owner variable) with 80% and 100% email alerts. The app's own `GLOBAL_DAILY_LLM_CALL_BUDGET` stays as the LLM spending guard.
- Tag every resource `project=ai-interview-coach`, `env=prod`.

### 5.3 GitHub Actions

- **`ci.yml`** (base §21.5) adds a job **`terraform`**: `fmt -check`, `validate`, `tflint`. No `plan` or `apply` on PRs.
- **New `deploy.yml`:** triggered on tag `v*` and `workflow_dispatch`.
  1. Authenticate with **GitHub OIDC → IAM role** (no long-lived AWS keys in secrets). The role's trust policy is limited to this repo plus tags/main.
  2. Build and push the API image to ECR (tag = git SHA).
  3. Run the `migrate` one-off ECS task and wait for it to succeed. Abort the deploy on failure.
  4. Update the ECS service to the new image and wait for stability; the circuit breaker rolls back on failure.
  5. `npm ci && npm run build`, sync `dist/` to S3, create a CloudFront invalidation.
  6. Run `scripts/smoke_e2e.py` against the public URL with **FakeLLM disabled but a tiny budget**: register → create session → analyse → blueprint → start → 1 answer. Fail the workflow if the smoke test fails.
- Terraform `apply` stays **manual** (owner runs it locally or through a protected manual workflow with environment approval).

### 5.4 Owner actions (the agent cannot do these)

Create the AWS account with MFA on root; set the budget; set the alarm email; buy a domain if wanted; put API keys into Secrets Manager; run the bootstrap and the first `terraform apply`. **The agent never runs `terraform apply` and never handles real credentials.**

**DoD:**
- `terraform validate` passes in CI.
- After the owner applies, a tag deploy completes end-to-end and the smoke test passes.
- The README has an architecture diagram, a cost estimate table (owner fills real numbers from the AWS bill after 1 month), and a teardown guide (`terraform destroy`, plus notes on RDS final snapshot).

---

## 6. E6 — Load test (Locust)

**Goal:** a defensible scalability number for the async backend.

- **`loadtest/locustfile.py`:** a user journey of register/login → create session → analyse → blueprint → start → 6 answers → end → report, with realistic think time between answers (5–20 s, random).
- **Always run with `LLM_DEFAULT_PROVIDER=fake`** and `FAKE_LLM_LATENCY_MS` (new config, default 800 ms, adds simulated latency per call). This measures **our** backend (orchestration, DB, async I/O), not the provider.
- **Never run the load test against production with real LLM keys.** Add a guard: the script refuses to start if the target `/health` reports a non-fake provider.
- **`make loadtest`:** runs headless against the local compose stack. Ramp to 25, 50, 100 and 200 concurrent simulated candidates, 5 minutes each. Write `results/loadtest/<date>.json` with RPS, p50/p95/p99 per endpoint, error rate and the highest concurrency level where p95 of `POST /turns` stays below 2× the simulated LLM latency.
- Document the machine spec next to the results (the owner's machine is a MacBook Air M4 with 16 GB, or a CI runner if run there).

**DoD:** `make loadtest` produces the results file; the README shows the table with hardware and date; no unverified "scales to X users" claims.

---

## 7. E7 — Design-first frontend (owner + agent)

**Owner (before Phase 4 starts):**
- Design these screens in Figma: Login/Register, Dashboard, New Session (incl. resume upload + profile review), Interview (text + voice states), Report, History/Compare.
- Define tokens: colours, type scale, spacing, radius.
- Export PNGs to `docs/design/` and the tokens to `docs/design/tokens.json`.

**Agent:**
- Map `tokens.json` into `tailwind.config.ts` (theme extend).
- Build components to match the screenshots. Where a design is missing, follow base spec §16 and note it in `docs/DECISIONS.md`.
- Accessibility rules from the base spec still apply: keyboard navigation, focus states, labels, contrast ≥ 4.5:1, and the voice UI always has a text fallback.

**DoD:** each screen visually matches its Figma export (owner sign-off); a Lighthouse accessibility score ≥ 90 on the Interview and Report pages.

---

## 8. Additional non-goals (do NOT add — on top of base §1.4)

| Do not add | Why |
|---|---|
| Redis, RabbitMQ, Celery, Kafka or any queue | Async FastAPI + resumable `process_answer` (D13) already covers this. The owner's MLForge project already demonstrates message queues; repeating it adds complexity, not evidence. |
| Kubernetes / EKS | ECS Fargate is the right size for this; EKS costs much more and adds nothing a reviewer will check. |
| Prometheus/Grafana | Base spec decision: `llm_calls` + SQL analytics + CloudWatch are enough. |
| Embeddings / vector DB for résumés | One short document fits in context; retrieval would be invented complexity. The owner's Retrievo project already covers RAG. |
| Fine-tuning, agent frameworks, multi-agent loops | Base spec §1.4. |
| Paid email services, payments, org accounts | Base spec §1.4. |

If something looks like it needs one of these, **stop and record an ADR proposing it** instead of adding it.

---

## 9. Updated phase plan (overrides base §22 ordering only)

Base phases keep their own Definition of Done; the extension DoDs above are added to them.

| Order | Phase | Includes |
|---|---|---|
| 1 | **Phase 1 — Foundation** | **starts with the §0.2 audit** of existing code |
| 2 | Phase 2 — Role Analysis | base |
| 3 | Phase 3 — Interview Blueprint | base |
| 4 | **Phase 3.5 — Candidate Profile (E1)** | migration 0002, extraction, profile prompt, blueprint v2, API, review UI |
| 5 | Phase 4 — Text Interview | base + **E7** (owner provides designs before this phase starts) |
| 6 | Phase 5 — Evaluation | base (evaluator sees the anchor, §1.5) |
| 7 | Phase 6 — Prompt Engineering | base |
| 8 | Phase 7 — Automated Benchmark | base + **E2** (dataset v2, `make agreement`) + E1 planner cases |
| 9 | Phase 8 — Voice | base |
| 10 | Phase 9 — Analytics | base + **E3** (feedback, query H) + **E4** (cost, queries I/J) |
| 11 | Phase 10A — Local polish | base Phase 10 (compose, CI, README, a11y) + **E6** load test |
| 12 | **Phase 10B — AWS (E5)** | Terraform, `deploy.yml`, smoke test against the cloud |
| 13 | **Phase 10C — Pilot (owner-led)** | ~3–4 weeks of real users; agent fixes bugs only, no new features |
| 14 | Phase 11 — Final verification | base §24 checklist + this addendum's DoDs |

**Feature freeze:** after Phase 10B, only bug fixes go in until the pilot ends. This keeps the pilot numbers comparable.

---

## 10. Resume claim → evidence (adds to base §1.2 table)

| Claim (only once measured) | Evidence |
|---|---|
| Personalised interviews from the candidate's résumé | E1: profile extraction + grounding + anchored blueprint |
| LLM evaluator validated against human raters (weighted kappa) | E2: `results/agreement/*.json` |
| Piloted with N real users, X completed interviews, rating Y/5 | E3: query H on production data |
| Median cost per interview / p95 latency per stage | E4: queries I/J |
| Deployed on AWS (ECS Fargate, RDS, CloudFront) with Terraform + OIDC-based CD | E5: `infra/terraform`, `deploy.yml`, live URL |
| Sustained N concurrent simulated interviews at p95 < T | E6: `results/loadtest/*.json` |

**R9 applies to every row:** nothing goes on the resume or README until the result file exists.

---

## 11. New configuration (append to base §7 and `.env.example`)

```bash
# ---------- E1 Candidate profile ----------
MAX_RESUME_BYTES=2097152
MAX_RESUME_CHARS=20000
MAX_PROFILE_ANCHORED_QUESTIONS=2
LLM_MODEL_CANDIDATE_PROFILE=          # verify current model IDs in the provider docs
LLM_PROVIDER_CANDIDATE_PROFILE=
LLM_TEMPERATURE_CANDIDATE_PROFILE=0

# ---------- E3 Pilot ----------
ADMIN_EMAILS=                         # comma-separated

# ---------- E4 Cost ----------
LLM_PRICE_TABLE={}                    # JSON: {"<model>": {"input_per_1m": 0.0, "output_per_1m": 0.0, "currency": "USD"}} — owner fills from provider pricing pages

# ---------- E6 Load test ----------
FAKE_LLM_LATENCY_MS=800
```
