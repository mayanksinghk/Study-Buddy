---
status: living
tags:
  - architecture
  - fastapi
  - modular-monolith
  - edtech
last_updated: 2026-12-30
---

# System Architecture — Study, Revision & Tuition Platform

> **Style:** Modular monolith in Python (**FastAPI + Pydantic v2 + SQLModel/SQLAlchemy + Alembic**) with a transactional outbox seam and role-shaped `/api/v1` composition routers.  
> **Deployment Modes:** One codebase running as **Self-Hosted** (`DEPLOYMENT_MODE=self_hosted`, Docker Compose) or **Hosted SaaS** (`DEPLOYMENT_MODE=hosted`, multi-tenant scale-to-zero cloud).  
> **Related Docs:** `docs/invariants.md`, `docs/adr/0001-modular-monolith-and-outbox.md`, `docs/adr/0002-open-core-and-licensing.md`.

---

##  High-Level Request & Event Flow

```text
  [Web PWA / Future Capacitor Mobile Shells]
                       │
                       ▼  (HTTPS / REST /api/v1 + Idempotency-Key)
        ┌──────────────────────────────────────┐
        │   Thin Role-Prefixed BFF Routers     │
        │  /teacher/*  /student/*  /parent/*   │
        └──────────────────┬───────────────────┘
                           │
                           ▼  (resolve_actor(cohort_id))
        ┌──────────────────────────────────────┐
        │        Domain Module Facades         │
        │  identity │ cohorts │ attendance     │
        │  mastery  │ bank    │ assessments    │
        │  comms    │ billing │ kernel         │
        └────────┬────────────────────┬────────┘
                 │ (same DB tx)       │ (same DB tx)
                 ▼                    ▼
          [Domain Tables]      [outbox_events]
                                      │
                                      ▼  (polling / FOR UPDATE SKIP LOCKED)
                              [Outbox Worker]
                         (mastery fan-out, comms alerts,
                          digests, bank recalibration)
                          
```

- **Synchronous calls** stay strictly scoped to module facades (e.g., auth/pseudonym resolution via `identity.facade`, candidate question retrieval via `bank.facade`).
- **Asynchronous reactions** flow through `outbox_events` committed in the **same transaction** as domain state changes, keeping core writes fast and making future service extraction straightforward.

# Repository Structure 
> [!info]+ Repository Structure (Boundaries Only — Source of Truth: Repo)
>```text 
 >backend/ 
> ├── alembic/ 
> ├── pyproject.toml 
> ├── Dockerfile 
> └── app/ 
> 	├── main.py # create_app(), lifespan, router registration 
> 	├── worker.py # Outbox poller + async notification/export runner 
> 	├── config.py # Typed Settings (DEPLOYMENT_MODE, DB, flags) 
> 	├── kernel/ # Shared deep primitives (zero domain policy) 
> 	│ ├── db.py # AsyncEngine / AsyncSession dependency 
> 	│ ├── errors.py # Uniform error envelope & exception handlers 
> 	│ ├── idempotency.py # Idempotency-Key ledger + 409 conflict guard 
> 	│ ├── outbox.py # Transactional outbox writer & publisher port 
> 	│ ├── pagination.py # Opaque cursor encode/decode 
> 	│ └── entitlements.py # self_hosted vs. hosted feature/quota checks 
> 	├── identity/ # Auth, memberships, PII vault, pseudonyms 
> 	├── cohorts/ # Batches, 6-char join codes, syllabus, mark-taught 
> 	├── attendance/ # Per-session Present/Absent logs & absence deltas 
> 	├── mastery/ # FSRS queues, Class Pulse, stopwatch, exam tracker 
> 	├── bank/ # Taxonomy, moderation, dual difficulty calibration 
> 	├── assessments/ # Blueprint builder, anti-repeat, grading, exports 
> 	├── comms/ # Student/parent rooms, moderation, digests, push/email 
> 	└── billing/ # Hosted subscriptions & webhooks (self-hosted no-op)
> ``` 
See also: [[invariants]], [[0001-modular-monolith-and-outbox]], [[0002-open-core-and-licensing]].

## Module Responsibilities

| **Module**        | **Public Responsibilities**                                                                                                                               | **Hidden Complexity (internal/)**                                                                                               |
| ----------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| **`kernel`**      | DB session lifecycle, uniform errors, cursor pagination, `Idempotency-Key`, transactional outbox, entitlements.                                           | Payload hashing/replay, retry backoff metadata, deployment-mode evaluation.                                                     |
| **`identity`**    | Google SSO / magic-link auth, token verification, `resolve_actor(cohort_id)`, parent–student link checks.                                                 | Raw `email`/`phone` PII vault; deterministic pseudonymous handles (`Student #14`, `Parent of #14`).                             |
| **`cohorts`**     | Create batches, separate 6-char student/parent join codes, syllabus checklist, `mark_taught()`.                                                           | Per-cohort syllabus isolation (one teacher can run multiple batches at different chapters); emits `TopicMarkedTaught`.          |
| **`attendance`**  | Create class sessions, bulk Present/Absent logging, attendance history queries.                                                                           | Per-session deduplication, absence delta calculation; emits `AttendanceRecorded`.                                               |
| **`mastery`**     | Seed revision queues, student **Today** check-ins (`Done`/`Needs Help`/`Snooze`), **Class Pulse**, study stopwatch logs, exam countdowns, reminder prefs. | `py-fsrs` interval scheduling, offline `client_ts` reconciliation, cohort-level weak-topic aggregation.                         |
| **`bank`**        | `Board → Class → Subject → Chapter → Topic` taxonomy, question search, submit, rate, flag, `select_calibrated_items()`.                                   | Trust-tier moderation (`draft` → `verified` → `flagged`), `Uncalibrated` thresholds, weighted vote + empirical pass-rate blend. |
| **`assessments`** | Blueprint test generator, timed online attempts, auto-grading (MCQ/numerical), printable paper + answer key exports.                                      | Constraint solver, `cohort_question_history` anti-repeat windowing, deterministic shuffling.                                    |
| **`comms`**       | Text-only `students` room and moderated/teacher-post `parents` room, mute/delete/report flags, digests, outbound alerts.                                  | Room gating, rate limits, Web Push/FCM/email adapters (no calling, no WhatsApp integration).                                    |
| **`billing`**     | Hosted-mode subscription sync, webhook verification, quota checks.                                                                                        | Payment signature checks and idempotent ledger; returns permissive defaults in `self_hosted` mode.                              |

## Core Cross-Module Event Flows
1. **Mark Topic Taught**
    - `cohorts` updates `(cohort_id, topic_id)` taught timestamp → writes `TopicMarkedTaught` to `outbox_events` → `worker.py` invokes `mastery` → seeds FSRS queues for all active students in that cohort.
2. **Record Attendance**
    - `attendance` saves session marks → writes `AttendanceRecorded` (with absent student IDs) to `outbox_events` → `worker.py` invokes `comms` → posts summary card to parent room and dispatches missed-class alerts.
3. **Generate & Publish Test**
    - `assessments` checks entitlements (`kernel/entitlements.py`) → calls `bank.facade.select_calibrated_items()` excluding recent `cohort_question_history` IDs → locks test snapshot → emits `TestPublished` for `comms`.
4. **Grade Test Attempt**
    - `assessments` grades submission → emits `AttemptGraded` → `comms` sends result alerts to linked parents/students and `bank` updates empirical accuracy/solve-time statistics.


## 5. Planned Extraction Seams (When Metrics Justify Splitting)

1. **`worker.py` (First split):** Run as a separate container/process if PDF exports or push/email retries affect API p95 latency.
2. **`comms` notifications:** Move to a dedicated queue consumer if fan-out volume outgrows Postgres polling.
3. **`bank` read/search layer:** Add a read replica or dedicated search index only if taxonomy + rating queries saturate primary DB I/O.