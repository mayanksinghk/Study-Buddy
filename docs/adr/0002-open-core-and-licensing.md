# ADR-0002: Open-Core Distribution (Zammad-Style) & Separate Content Licensing 

- **Status:** Accepted 
- **Date:** 2026-12-30 
- **Deciders:** Mayank Singh Kushwaha 
- **Related:** `docs/adr/0001-modular-monolith-and-outbox.md`, `docs/invariants.md` 

## Context 
- The platform targets Indian tuition teachers (primary paying customers), students (secondary upsell for self-study extras), and parents (monitoring role). As a solo developer, maintaining two diverging codebases (open vs. proprietary) is too costly, and pure donations rarely sustain SaaS operations. At the same time, open-sourcing the core software builds trust, supports developer/institute self-hosting, and strengthens the public engineering portfolio. 

## Decision 
1. **License the codebase under `AGPL-3.0`** so anyone can inspect, self-host, and contribute, while any party operating a modified hosted SaaS version must release their modifications under the same license. 
2. **Adopt a Zammad-style single-codebase split** controlled solely by configuration and `kernel/entitlements.py`: 
	- **Self-Hosted (`DEPLOYMENT_MODE=self_hosted`):** Free via Docker Compose. Includes core batch management, syllabus `mark-taught`, FSRS revision queues, attendance, anonymous rooms, basic test generation, stopwatch, and exam countdowns. Users own their own infra, backups, and push/email setup. 
	- **Hosted Cloud (`DEPLOYMENT_MODE=hosted`):** Managed zero-DevOps SaaS billed via web-based UPI/cards (avoiding app-store commissions for teacher plans). Unlocks hosted Pro entitlements (multi-batch anti-repeat test history, custom PDF headers, private + public question mixing, extended analytics) and managed notification delivery. 
3. **Separate Code License from Question Bank Content License:** 
	- Software code uses `AGPL-3.0`. 
	- Contributed/curated question bank items carry explicit provenance and a separate content license (e.g., `CC BY-SA` or platform terms) so the curated, empirically calibrated nationwide bank remains anchored to the hosted service. 
4. **No Feature-Branch Forking:** - Paid vs. free behavior must never live in separate Git branches; use `Entitlements` structs returned by `kernel/entitlements.py`. 
## Consequences 
- **Positive:** One repository to maintain; strong protection against copycat closed-source hosted clones; clear moat via zero-DevOps hosting + curated nationwide question bank network effects. 
- **Negative:** Requires discipline to keep entitlement checks centralized and to document licensing clearly for community contributors (CLA/DCO if external PRs grow). 
## Revisit Triggers 
- Revisit dual-licensing or a CLA if commercial enterprises request proprietary on-premise licenses.
- Revisit `billing` and tier boundaries after validating weekly retention with 3–5 real Indian tuition tutors.