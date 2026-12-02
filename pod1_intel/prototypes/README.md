# Trend Lab Prototypes (`pod1_intel/prototypes/`)

This directory is the target workspace for **Agent 2.1 (Trend Lab & GitHub Auto-Builder)**.

## Promotion Contract
1. Agent 1.2 (`gf-implementation-recommender`) scores a candidate ≥65 (`AUTO_PROTOTYPE`) and stages a build directive in the owner's dry-run outbox.
2. Agent 2.1 scaffolds the prototype in a subfolder (`<prototype-slug>/`) with:
   - Runnable code + unit tests
   - `SKILL.md` (if applicable)
   - Synthetic test fixtures (zero corporate/customer data)
   - `FINDINGS.md` executive summary (latency, token count, trade-offs)
3. Pod 3 (`3.2`–`3.4`) runs automated evals and `scripts/check_public_safety.py`.
4. Only prototypes scoring **≥85** and passing `check_public_safety.py` with **0 findings** are eligible for PR / commit into `main`.
