---
name: gf-outbox-preview
description: Owner-only review skill to inspect every dry-run action staged by the Gemini Factory Swarm ("what would have been updated or sent"), verify safety compliance, and selectively promote channels from dry_run to live.
---

# Dry-Run Staging Outbox Review & Rollout Skill

## Purpose
Gives the Factory Owner a single test location showing **every proposed update to Hub cards, partner proposals, field DMs, FDE kits, and roadmap items** before any communication goes live.

## Lab Repo Path
Set `GF_LAB_REPO="${GF_LAB_REPO:-$HOME/Projects/gemini-factory-lab}"`.

## Steps
1. Regenerate the owner preview dashboard:
   ```bash
   python3 "$GF_LAB_REPO/outbox/outbox_manager.py" preview \
     --outbox-dir "$GF_LAB_REPO/local_private/staging_outbox"
   ```
2. Verify current channel rollout modes (`dry_run` vs. `approval_required` vs. `live`):
   ```bash
   python3 "$GF_LAB_REPO/outbox/outbox_manager.py" channels \
     --config "$GF_LAB_REPO/config/channels.yaml"
   ```
3. Read `$GF_LAB_REPO/local_private/staging_outbox/OUTBOX_PREVIEW.md` and present a concise summary table of staged items grouped by channel and intended recipients.
4. **Never execute or send any staged item** unless the owner explicitly names the `item_id` or channel to promote.
5. Before committing any repo changes to GitHub, run `python3 "$GF_LAB_REPO/scripts/check_public_safety.py"` to guarantee zero private outbox data leaks into git.
