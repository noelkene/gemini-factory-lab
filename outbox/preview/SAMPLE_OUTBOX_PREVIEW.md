# Sample Dry-Run Staging Outbox Preview (Sanitized Synthetic Example)

**Status:** `dry_run` · **Executed Live:** `0`

> This sanitized sample illustrates how `outbox/outbox_manager.py preview` renders proposed updates inside your `.gitignore`d `local_private/staging_outbox/OUTBOX_PREVIEW.md`.

## Summary by Channel

| Channel | Staged Count | Target System | Status |
| :--- | :---: | :--- | :--- |
| `hub_card_updates` | 1 | `factory_hub_bigquery` | `dry_run` (held for owner) |
| `partner_upgrade_proposals` | 1 | `google_docs_and_gmail` | `dry_run` (held for owner) |

---

### [OUT-20261202-sample] Propose SKILL.md + Role-Scoped Refactor for ExamplePartner
- **Agent:** `1.3` (`gf-partner-gap-analyst`) · **Target:** `google_docs_and_gmail` · **Status:** `staged_dry_run`
- **Would have notified / updated:** `partner-pdm-placeholder`
- **Proposed Action:** Create 1-page Partner Upgrade Proposal Doc and draft email to PDM recommending a reduction from 25 flat API tools to 8 persona-scoped tools + `SKILL.md` + A2UI workbench.
- **Rationale:** Readiness eval scored 72/100 (Fix List); adding role-scoped tools + skill projects an uplift to ≥85 Certified.
