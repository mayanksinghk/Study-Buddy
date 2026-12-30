# ADR-0001: Modular Monolith with Transactional Outbox for Self-Hosted & Hosted Modes

- Status: Accepted
- Date: 2026-12-30
- Deciders: Mayank Singh Kushwaha

## Context
Solo-developed EdTech/tuition platform targeting India (PWA + future mobile shells,
FastAPI /api/v1 backend). Year-1 infrastructure budget must stay near $0 on
scale-to-zero tiers, while supporting both AGPL-3.0 self-hosting and a future
hosted SaaS tier with a Zammad-style split.

## Decision
1. Build one FastAPI modular monolith (`identity`, `cohorts`, `mastery`, `bank`,
   `assessments`, `comms`, `billing`) with strict module facades and zero
   cross-module ORM imports.
2. Persist domain state changes and `outbox_events` inside the same DB
   transaction; dispatch asynchronously via an `EventPublisher` adapter
   (in-process/polling worker first).
3. Gate hosted-only capabilities via `kernel/entitlements.py` and
   `DEPLOYMENT_MODE=self_hosted|hosted`.

## Consequences
- Pros: Fast iteration, one Docker Compose self-host path, clean extraction
  seams later.
- Cons: Shared failure domain in v1; requires discipline/linting to prevent
  module boundary rot.

## Revisit / Extraction Triggers
- Extract `worker.py` when PDF/export or notification latency impacts API p95.
- Extract `bank` read/search layer when taxonomy/rating queries saturate primary DB.
- Supersede this ADR when adopting a dedicated broker (SQS/Redis Streams/Kafka)
  as the primary cross-service contract.
