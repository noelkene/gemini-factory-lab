# Gemini Factory Lab (`gemini-factory-lab`)

Dedicated engineering, research, and dry-run staging hub for the **Gemini Agent Factory Autonomous Swarm** (5-Pod / 22-Agent modular architecture).

> **Safety & Confidentiality Boundary:** This repository holds **public-safe code, schemas, agent/skill definitions, open-ecosystem research, and synthetic examples only**. All internal customer data, tracker bindings, and live dry-run outbox payloads live strictly inside `.gitignore`d `local_private/` directories or private corporate storage, enforced by `scripts/check_public_safety.py`.

---

## Architecture Overview

The Factory Swarm splits execution across three planes:

1. **Control Plane & Shared Memory (`bigquery/` + Hub Approvals):** Parameterized BigQuery Golden Views joining Account × Tech Stack × Renewal Risk × Eligibility (IdP/VPC-SC) × SOW Conflict Checks × Post-Workshop WAU Attribution.
2. **Build, Research & Eval Foundry (Antigravity / Jetski + GitHub):**
   - **Pod 1 (Intelligence):** Competitor & Trend Scout (`1.1`), Implementation Recommender (`1.2`), Partner Ecosystem & Proposal Analyst (`1.3`).
   - **Pod 2 (Build Foundry):** Trend Lab Auto-Builder (`2.1`), Real & Mock MCP Engineer (`2.2`), Skill & Plugin Compiler (`2.3`), A2UI & MCP App Synthesizer (`2.4`), Stateful & A2A Specialist (`2.5`).
   - **Pod 3 (Independent QA & Eval Harness):** Persona/Golden Gen (`3.1`), Automated Sandbox Runner (`3.2`), 12-Dim Judge/Gap/UX Scorer (`3.3`), Token/Latency/Security Auditor (`3.4`).
3. **Activation & GTM Runtime (Gemini Enterprise / Sobi + Workspace):**
   - **Pod 0 (Executive & Hub Sync):** Factory Operations Director (`0.1`), Hub State & Daily Sync (`0.2`), Roadmap & Gap Synthesizer (`0.3`).
   - **Pod 4 (Activation Engine):** Cohort Account Scout (`4.1`), Eligibility & Conflict Gatekeeper (`4.2`), Bundle & Two-Surface Architect (`4.3`), Workshop/Sandbox Ops (`4.4`), FDE/Field/Launch Kits (`4.5`), Partner Ops/TOS (`4.6`), Cohort WAU Telemetry (`4.7`).

---

## Dry-Run Outbox & Gradual Rollout Model

Every outbound channel (Hub card mutations, Partner proposals, Field/FDE messages, Email/Chat drafts, GitHub PRs) defaults to **`mode: dry_run`** in [`config/channels.yaml`](config/channels.yaml).

- In `dry_run` mode, agents write structured proposals to `local_private/staging_outbox/` and render a human-readable Markdown diff preview showing **exactly what would have been updated or sent**—routed solely to the Factory Owner.
- When you are ready to promote a single channel to live delivery, flip that channel's mode from `dry_run` → `approval_required` → `live` in `config/channels.yaml`.

### Quickstart

```bash
# 1. Verify outbox manager, SQL templates, and public-safety scanner
python3 scripts/test_outbox_and_sql.py

# 2. Preview all pending dry-run items in the staging outbox
python3 outbox/outbox_manager.py preview --outbox-dir local_private/staging_outbox

# 3. Run public-safety check before any git commit
python3 scripts/check_public_safety.py
```

---

## Repository Map

| Path | Purpose |
| :--- | :--- |
| `agents/` | Declarative YAML definitions for Pods 0–4 (22 micro-agents, personas, narrow tool bounds, approval gates) |
| `skills/` | Executable `SKILL.md` packages for Pod 1 Intelligence & Outbox Preview (compatible with Jetski / Antigravity / Gemini Enterprise) |
| `bigquery/` | Parameterized BigQuery DDL & Golden View SQL (`01_raw_tables.sql` → `04_cohort_attribution_view.sql`) |
| `outbox/` | Dry-run Staging Outbox CLI (`outbox_manager.py`) + sanitized sample preview |
| `pod1_intel/` | Public web trend dossiers, scored implementation recommendations, and auto-built prototype staging area |
| `workshops/` | Phase 0–4 reusable 80%-ready simulated workshop playbooks |
| `config/` | Channel rollout modes (`channels.yaml`) and 12-dimension readiness & recommender scoring rubrics (`scoring_rubric.yaml`) |
| `scripts/` | Confidentiality leak scanner (`check_public_safety.py`) and automated test suite (`test_outbox_and_sql.py`) |
