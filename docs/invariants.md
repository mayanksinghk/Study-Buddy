---
status: living
tags:
  - architecture
  - invariants
  - backend
last_updated: 2026-12-30
---

# System Invariants

Rules in this file **MUST** hold across every PR, migration, and future service split. Whenever possible, enforce each rule with an automated test or CI check.

## 1. Multi-Tenancy & Cohort Isolation
- Every cohort-scoped read and write **MUST** verify `cohort_id` / `tenant_id` authorization inside the module facade (`identity.facade.resolve_actor(cohort_id)`), never relying on router-level auth alone.
- Cross-cohort access **MUST** return `403` or `404` without leaking whether the target resource exists.
- Syllabus progress, `mark-taught` timestamps, revision queues, and `batch_question_history` **MUST** be keyed by `cohort_id` so one teacher can run multiple batches at different syllabus positions.

## 2. Privacy & Pseudonymity
- Raw `email` and `phone` fields **MUST** live strictly inside `identity` (auth/notification delivery storage).
- `cohorts`, `attendance`, `mastery`, `assessments`, and `comms` DTOs **MUST** expose only pseudonymous handles (`Student #14`, `Parent of #14`) in member lists, dashboards, and chat rooms.
- Parent-room defaults **MUST** prevent parents from seeing one another's contact details.

## 3. Module Boundaries & Dependency Direction
- Modules **MUST NOT** import another module's `internal/` package or ORM models directly.
- Cross-module SQL joins **MUST NOT** exist; communicate via opaque IDs, module facades, or `outbox_events`.
- Role-shaped API routes (`/api/v1/teacher/*`, `/api/v1/student/*`, `/api/v1/parent/*`) **MUST** stay a thin composition layer over domain facades—never duplicating business logic across roles.

## 4. Transactional Outbox & Side Effects
- Domain state changes that trigger cross-module work (`TopicMarkedTaught`, `AttendanceRecorded`, `TestPublished`, `AttemptGraded`) **MUST** write their `outbox_events` row in the **same DB transaction** as the state change.
- Outbox consumers **MUST** be idempotent (safe to replay if delivered more than once).

## 5. Idempotency & Offline Sync
- Mutation endpoints for revision check-ins (`Done` / `Needs Help` / `Snooze`), attendance logging, test submissions, and chat sends **MUST** accept and enforce `Idempotency-Key` (replay identical payloads; return `409` on conflicting reuse with the same key).
- Offline revision check-ins **MUST** reconcile deterministically using server-validated `client_ts` / conflict rules.

## 6. Persistence, Time & Contracts
- Schema changes **MUST** ship as versioned `Alembic` migrations (`alembic upgrade head` must pass cleanly in CI on an empty DB).
- All timestamps **MUST** be stored in UTC (`timestamptz`); convert to cohort/user timezone (`Asia/Kolkata`, etc.) only at the presentation edge.
- `/api/v1` error responses **MUST** use the uniform envelope (`error.code`, `error.message`, `error.field`, `request_id`).

## 7. Open-Core & Entitlements
- Feature gates between `self_hosted` and `hosted` modes **MUST** evaluate through `kernel/entitlements.py`—never scatter `if DEPLOYMENT_MODE == ...` branches across domain modules.
