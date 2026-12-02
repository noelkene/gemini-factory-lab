#!/usr/bin/env python3
"""Dry-Run Staging Outbox Manager for the Gemini Factory Agent Swarm.

Enforces the Owner-Only Dry-Run Policy:
  - Agents call `stage_item()` instead of mutating external systems directly.
  - Every proposed Hub card update, partner proposal, Chat DM, Email, or GitHub PR
    is saved as structured JSON and rendered into a single human-readable Markdown
    dashboard showing *exactly* what would have been updated/sent.
  - No external side effects occur until the owner explicitly promotes a channel.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys
import uuid
from typing import Any


VALID_MODES = {"dry_run", "approval_required", "live"}
VALID_STATUSES = {"staged_dry_run", "approved_pending_send", "sent", "rejected"}


def _utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_channel_modes(config_path: pathlib.Path) -> dict[str, dict[str, Any]]:
    """Lightweight YAML parser for config/channels.yaml (stdlib-only, zero deps)."""
    channels: dict[str, dict[str, Any]] = {}
    if not config_path.exists():
        return channels
    in_channels = False
    current_ch: str | None = None
    for raw in config_path.read_text(encoding="utf-8").splitlines():
        line = raw.rstrip()
        if not line or line.lstrip().startswith("#"):
            continue
        if line == "channels:":
            in_channels = True
            continue
        if in_channels:
            if not line.startswith("  "):
                in_channels = False
                continue
            if line.startswith("  ") and not line.startswith("    ") and line.endswith(":"):
                current_ch = line.strip().rstrip(":")
                channels[current_ch] = {}
            elif current_ch and line.startswith("    ") and ":" in line:
                k, v = line.strip().split(":", 1)
                v = v.strip().strip('"').strip("'")
                if v.lower() == "true":
                    v_parsed: Any = True
                elif v.lower() == "false":
                    v_parsed = False
                else:
                    v_parsed = v
                channels[current_ch][k.strip()] = v_parsed
    return channels


def stage_item(
    outbox_dir: pathlib.Path,
    channel: str,
    agent_id: str,
    title: str,
    target_system: str,
    intended_recipients: list[str],
    proposed_action: str,
    diff_or_payload: dict[str, Any],
    rationale: str,
    evidence_links: list[str] | None = None,
    config_path: pathlib.Path | None = None,
) -> pathlib.Path:
    """Record a proposed outbound action into the dry-run staging outbox."""
    outbox_dir.mkdir(parents=True, exist_ok=True)
    items_dir = outbox_dir / "items"
    items_dir.mkdir(parents=True, exist_ok=True)

    mode = "dry_run"
    if config_path and config_path.exists():
        ch_cfg = load_channel_modes(config_path).get(channel, {})
        mode = ch_cfg.get("mode", "dry_run")

    item_id = f"OUT-{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6]}"
    record = {
        "item_id": item_id,
        "created_at": _utc_now(),
        "channel": channel,
        "channel_mode_at_staging": mode,
        "status": "staged_dry_run",
        "executed": False,
        "agent_id": agent_id,
        "title": title,
        "target_system": target_system,
        "intended_recipients": intended_recipients,
        "proposed_action": proposed_action,
        "rationale": rationale,
        "evidence_links": evidence_links or [],
        "diff_or_payload": diff_or_payload,
    }
    out_file = items_dir / f"{item_id}.json"
    out_file.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return out_file


def load_items(outbox_dir: pathlib.Path) -> list[dict[str, Any]]:
    items_dir = outbox_dir / "items"
    if not items_dir.exists():
        return []
    records = []
    for p in sorted(items_dir.glob("*.json")):
        records.append(json.loads(p.read_text(encoding="utf-8")))
    return records


def render_preview_markdown(outbox_dir: pathlib.Path, output_md: pathlib.Path) -> pathlib.Path:
    """Render all staged dry-run actions into a single readable diff/preview dashboard."""
    records = load_items(outbox_dir)
    by_channel: dict[str, list[dict[str, Any]]] = {}
    for rec in records:
        by_channel.setdefault(rec["channel"], []).append(rec)

    lines = [
        "# Gemini Factory Swarm — Dry-Run Staging Outbox Preview",
        "",
        f"**Generated:** {_utc_now()} · **Total Staged Actions:** {len(records)} · **Executed Live:** 0 (All intercepted in `dry_run` mode)",
        "",
        "> **Safety Notice:** Nothing listed below has been sent to teammates, partners, or external tools. Review each proposed mutation and explicitly approve before promoting any channel.",
        "",
        "## Summary by Channel",
        "",
        "| Channel | Staged Count | Target System | Status |",
        "| :--- | :---: | :--- | :--- |",
    ]
    for ch, items in sorted(by_channel.items()):
        target = items[0].get("target_system", "")
        lines.append(f"| `{ch}` | {len(items)} | `{target}` | `dry_run` (held for owner) |")

    lines.append("")
    lines.append("---")
    lines.append("")

    for ch, items in sorted(by_channel.items()):
        lines.append(f"## Channel: `{ch}` ({len(items)} proposed)")
        lines.append("")
        for rec in items:
            recipients = ", ".join(rec.get("intended_recipients", [])) or "(none)"
            lines.extend([
                f"### [{rec['item_id']}] {rec['title']}",
                f"- **Agent:** `{rec['agent_id']}` · **Target:** `{rec['target_system']}` · **Status:** `{rec['status']}`",
                f"- **Would have notified / updated:** {recipients}",
                f"- **Proposed Action:** {rec['proposed_action']}",
                f"- **Rationale:** {rec['rationale']}",
                "",
                "**Proposed Payload / Diff:**",
                "```json",
                json.dumps(rec.get("diff_or_payload", {}), indent=2),
                "```",
                "",
            ])

    output_md.parent.mkdir(parents=True, exist_ok=True)
    output_md.write_text("\n".join(lines), encoding="utf-8")
    return output_md


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gemini Factory Dry-Run Staging Outbox Manager")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_prev = sub.add_parser("preview", help="Render Markdown preview of all staged items")
    p_prev.add_argument("--outbox-dir", type=pathlib.Path, default=pathlib.Path("local_private/staging_outbox"))
    p_prev.add_argument("--output", type=pathlib.Path, default=None)

    p_list = sub.add_parser("list", help="List staged items as JSON summary")
    p_list.add_argument("--outbox-dir", type=pathlib.Path, default=pathlib.Path("local_private/staging_outbox"))

    p_ch = sub.add_parser("channels", help="Show current channel rollout modes")
    p_ch.add_argument("--config", type=pathlib.Path, default=pathlib.Path("config/channels.yaml"))

    p_stage = sub.add_parser("stage", help="Stage a single dry-run action from CLI flags")
    p_stage.add_argument("--outbox-dir", type=pathlib.Path, default=pathlib.Path("local_private/staging_outbox"))
    p_stage.add_argument("--config", type=pathlib.Path, default=pathlib.Path("config/channels.yaml"))
    p_stage.add_argument("--channel", required=True)
    p_stage.add_argument("--agent-id", required=True)
    p_stage.add_argument("--title", required=True)
    p_stage.add_argument("--target-system", required=True)
    p_stage.add_argument("--recipients", default="", help="Comma-separated intended recipients")
    p_stage.add_argument("--action", required=True)
    p_stage.add_argument("--rationale", required=True)
    p_stage.add_argument("--payload-json", default="{}", help="JSON string for diff_or_payload")

    args = parser.parse_args(argv)
    if args.cmd == "stage":
        recipients = [r.strip() for r in args.recipients.split(",") if r.strip()]
        out_file = stage_item(
            outbox_dir=args.outbox_dir,
            channel=args.channel,
            agent_id=args.agent_id,
            title=args.title,
            target_system=args.target_system,
            intended_recipients=recipients,
            proposed_action=args.action,
            diff_or_payload=json.loads(args.payload_json),
            rationale=args.rationale,
            config_path=args.config,
        )
        print(f"Staged dry-run item: {out_file}")
        return 0
    if args.cmd == "preview":
        out_md = args.output or (args.outbox_dir / "OUTBOX_PREVIEW.md")
        render_preview_markdown(args.outbox_dir, out_md)
        print(f"Rendered preview: {out_md} ({len(load_items(args.outbox_dir))} items)")
        return 0
    if args.cmd == "list":
        for rec in load_items(args.outbox_dir):
            print(f"{rec['item_id']} | {rec['channel']} | {rec['agent_id']} | {rec['title']}")
        return 0
    if args.cmd == "channels":
        for name, cfg in load_channel_modes(args.config).items():
            print(f"{name:30s} | mode={cfg.get('mode','dry_run'):18s} | target={cfg.get('target_system','')}")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
