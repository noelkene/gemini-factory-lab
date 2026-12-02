---
name: gf-outbox-preview
description: Owner-only review skill to inspect every dry-run action staged by the Gemini Factory Swarm ("what would have been updated or sent"), verify safety compliance, and selectively promote channels from dry_run to live.
---

# Dry-Run Staging Outbox Review & Rollout Skill

## Purpose
Gives the Factory Owner a single test location showing **every proposed update to Hub cards, partner proposals, field DMs, FDE kits, and roadmap items** before any communication goes live.

## Steps
1. Run `python3 outbox/outbox_manager.py preview --outbox-dir local_private/staging_outbox` to regenerate `OUTBOX_PREVIEW.md`.
2. Run `python3 outbox/outbox_manager.py channels --config config/channels.yaml` to verify which channels are `dry_run` vs. `approval_required` vs. `live`.
3. Present a concise summary table of staged items grouped by channel and target recipients.
4. **Never execute or send any staged item** unless the owner explicitly names the `item_id` or channel to promote.
5. Before committing any repo changes to GitHub, run `python3 scripts/check_public_safety.py` to guarantee zero private outbox data leaks into git.
