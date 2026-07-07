# QueueStorm Command Center — Backend

AI / Full-Stack SupportOps platform for the SUST CSE Carnival 2026 Codex Community Hackathon (Main Round).

## Architecture

```
Frontend (SPA)  ->  FastAPI backend  ->  Database (SQLite dev / Postgres prod)
                          |
                          +--> Investigation engine (prelim brain)
```

Modular backend — each capability is its own package under `app/modules/`:

| Module          | Owner   | Responsibility                                        |
|-----------------|---------|-------------------------------------------------------|
| `investigation` | M1      | `/analyze-ticket`, `/health`, prelim-engine adapter   |
| `batch`         | M1      | `/analyze-batch` — bounded parallel analysis          |
| `safety`        | M1      | PII masking + prelim safety checks (reused everywhere)|
| `persistence`   | M2      | `/tickets` CRUD, filtering, sorting, soft-delete      |
| `analytics`     | M2      | `/analytics/summary`, `/timeline`, `/patterns`        |

Shared contract lives in `app/schemas.py` (Pydantic) and `app/enums.py`.

## Run locally

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
# health check
curl localhost:8000/health   # -> {"status":"ok"}
```

Interactive docs at `http://localhost:8000/docs`.

## Run with Docker (Submission Path B)

```bash
docker compose up --build
# backend on :8000, Postgres-backed
```

## Run tests

```bash
pytest -q
```

## MODELS

| Model | Where it runs | Why |
|-------|---------------|-----|
| _<fill in your prelim analyzer model>_ | _backend / API_ | _investigation reasoning; carried over from prelim_ |

> TODO(team): list every model used, where it runs, and why. Required section.
> Wire your real engine in `app/modules/investigation/service.py::run_prelim_engine`.

## Safety logic

- Central `safety/guards.py` runs on every generated text field and every batch
  result independently.
- `mask_counterparty` / `mask_pii_in_text` guarantee no raw phone/account
  numbers escape in analytics or pattern descriptions.
- 500 responses never expose stack traces, tokens, or secrets.
- TODO(M1): port prelim rules (PIN/OTP refusal, no unauthorized refund/reversal
  wording, no suspicious third-party redirection, injection resistance) into
  `scrub_generated_text`.

## Persistence

- File-based SQLite by default (`queuestorm.db`) so tickets **survive restart**.
- Swap `DATABASE_URL` to Postgres for deployment — no code change.
- Deletes are soft (rows flagged `is_deleted`, never removed).

## Limitations / TODO

- Investigation engine is currently a deterministic stub — wire the prelim brain.
- `case_type_spike` and `fraud_signal_cluster` detectors are stubbed;
  `counterparty_spike` is implemented as the reference.
- Enum values for `case_type` / `department` / `evidence_verdict` must be pasted
  from the prelim round into `app/enums.py`.
```
