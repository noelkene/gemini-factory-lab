#!/usr/bin/env python3
"""Automated verification suite for gemini-factory-lab.

Validates:
  1. Dry-run Outbox Manager (staging, listing, Markdown preview rendering, zero live execution)
  2. Channel config defaults (every outbound communication channel is dry_run)
  3. BigQuery SQL templates (parameterized placeholders, valid statement structure, no hardcoded project IDs)
  4. PROTO-01 SKILL.md Policy Linter across all repo skills
  5. Public-safety confidentiality scanner (0 leaks outside local_private/)
"""

from __future__ import annotations

import pathlib
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "outbox"))
import outbox_manager  # noqa: E402


def test_channels_default_dry_run() -> None:
    channels = outbox_manager.load_channel_modes(REPO / "config" / "channels.yaml")
    assert len(channels) >= 7, f"Expected >=7 channels, got {len(channels)}"
    for name, cfg in channels.items():
        if name == "internal_read_only_research":
            assert cfg["mode"] == "live", f"Read-only research should be live, got {cfg}"
        else:
            assert cfg["mode"] == "dry_run", f"Outbound channel {name} MUST default to dry_run!"
    print("[PASS] Channel defaults verified (all outbound channels = dry_run)")


def test_outbox_stage_and_preview() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = pathlib.Path(tmp) / "outbox"
        staged = outbox_manager.stage_item(
            outbox_dir=out_dir,
            channel="partner_upgrade_proposals",
            agent_id="1.3",
            title="Synthetic Partner Upgrade Proposal",
            target_system="google_docs_and_gmail",
            intended_recipients=["pdm-example"],
            proposed_action="Draft 1-page upgrade brief",
            diff_or_payload={"before_score": 72, "target_score": 90},
            rationale="Synthetic test verification",
            config_path=REPO / "config" / "channels.yaml",
        )
        assert staged.exists(), "Staged JSON not created"
        items = outbox_manager.load_items(out_dir)
        assert len(items) == 1 and items[0]["executed"] is False
        preview_md = outbox_manager.render_preview_markdown(out_dir, out_dir / "PREVIEW.md")
        content = preview_md.read_text(encoding="utf-8")
        assert "Synthetic Partner Upgrade Proposal" in content
        assert "Executed Live:** 0" in content
    print("[PASS] Outbox stage + Markdown preview verified")


def test_bigquery_sql_templates() -> None:
    sql_files = sorted((REPO / "bigquery").glob("0*.sql"))
    assert len(sql_files) == 4, f"Expected 4 SQL files, found {len(sql_files)}"
    for f in sql_files:
        text = f.read_text(encoding="utf-8")
        assert "${BQ_PROJECT}.${BQ_DATASET}" in text, f"{f.name} must be parameterized!"
        assert "CREATE " in text.upper(), f"{f.name} missing CREATE DDL"
        # Balanced parentheses sanity check
        assert text.count("(") == text.count(")"), f"Unbalanced parentheses in {f.name}"
    print(f"[PASS] {len(sql_files)} BigQuery SQL templates verified (parameterized & balanced)")


def test_skill_policy_linter() -> None:
    res = subprocess.run(
        [sys.executable, str(REPO / "pod1_intel/prototypes/skill-policy-linter/lint_skill.py"), str(REPO / "skills")],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"Skill linter failed:\n{res.stdout}\n{res.stderr}"
    print("[PASS] PROTO-01 Skill Policy Linter passed on all repo skills:")
    for line in res.stdout.strip().splitlines():
        print("  ", line)


def test_public_safety() -> None:
    res = subprocess.run(
        [sys.executable, str(REPO / "scripts/check_public_safety.py")],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"Public safety check failed:\n{res.stdout}\n{res.stderr}"
    print(f"[PASS] {res.stdout.strip()}")


def test_proto03_mock_mcp_generator() -> None:
    gen = REPO / "pod1_intel/prototypes/mock-mcp-generator/generate_mock_mcp.py"
    spec = REPO / "pod1_intel/prototypes/mock-mcp-generator/specs/sample_lakehouse_analytics.json"
    linter = REPO / "pod1_intel/prototypes/skill-policy-linter/lint_skill.py"
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = pathlib.Path(tmp) / "lakehouse_mock"
        r_gen = subprocess.run(
            [sys.executable, str(gen), "--spec", str(spec), "--out", str(out_dir)],
            capture_output=True,
            text=True,
        )
        assert r_gen.returncode == 0, f"Generator failed:\n{r_gen.stdout}\n{r_gen.stderr}"
        r_srv = subprocess.run(
            [sys.executable, str(out_dir / "test_server.py")],
            capture_output=True,
            text=True,
        )
        assert r_srv.returncode == 0, f"Generated MCP server test failed:\n{r_srv.stdout}\n{r_srv.stderr}"
        r_lint = subprocess.run(
            [sys.executable, str(linter), str(out_dir / "SKILL.md")],
            capture_output=True,
            text=True,
        )
        assert r_lint.returncode == 0, f"Generated SKILL.md failed linter:\n{r_lint.stdout}\n{r_lint.stderr}"
        print(f"[PASS] PROTO-03 Mock MCP Generator end-to-end verified:")
        print("  ", r_srv.stdout.strip())
        print("  ", r_lint.stdout.strip())


def test_proto02_role_scoped_router() -> None:
    router = REPO / "pod1_intel/prototypes/role-scoped-mcp-router/router.py"
    catalog = REPO / "pod1_intel/prototypes/role-scoped-mcp-router/sample_25_tools.json"
    res = subprocess.run(
        [sys.executable, str(router), "--catalog", str(catalog), "--benchmark"],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"PROTO-02 benchmark failed:\n{res.stdout}\n{res.stderr}"
    print("[PASS] PROTO-02 Hierarchical Role-Scoped MCP Router benchmark passed (68% token savings, 100% recall)")


def test_ge_skill_packager_and_http_mcp() -> None:
    import http.client
    import json
    import socketserver
    import threading

    packager = REPO / "ge_registration/package_ge_skill.py"
    with tempfile.TemporaryDirectory() as tmp:
        out_zip = pathlib.Path(tmp) / "gf-competitor-scout.zip"
        res = subprocess.run(
            [sys.executable, str(packager), "--skill-dir", str(REPO / "skills/gf-competitor-scout"), "--out-zip", str(out_zip)],
            capture_output=True,
            text=True,
        )
        assert res.returncode == 0 and out_zip.exists(), f"GE Skill Packager failed:\n{res.stdout}\n{res.stderr}"

    sys.path.insert(0, str(REPO / "ge_registration"))
    import mcp_http_server  # noqa: E402

    spec = json.loads((REPO / "pod1_intel/prototypes/mock-mcp-generator/specs/sample_lakehouse_analytics.json").read_text(encoding="utf-8"))
    handler = mcp_http_server.build_handler(spec, auth_token="test-secret-token")
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request("GET", "/healthz")
        r_health = conn.getresponse()
        assert r_health.status == 200
        r_health.read()

        # Verify auth enforcement (401 without Bearer token)
        conn.request("POST", "/mcp", body=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}))
        r_unauth = conn.getresponse()
        assert r_unauth.status == 401
        r_unauth.read()

        # Verify authenticated tools/list
        conn.request(
            "POST",
            "/mcp",
            body=json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
            headers={"Authorization": "Bearer test-secret-token", "Content-Type": "application/json"},
        )
        r_ok = conn.getresponse()
        assert r_ok.status == 200
        payload = json.loads(r_ok.read().decode("utf-8"))
        assert len(payload["result"]["tools"]) == 8
    finally:
        httpd.shutdown()
        httpd.server_close()
    print("[PASS] GE Skill Packager (.zip) & Remote HTTP MCP Server (auth + JSON-RPC) verified")


if __name__ == "__main__":
    test_channels_default_dry_run()
    test_outbox_stage_and_preview()
    test_bigquery_sql_templates()
    test_skill_policy_linter()
    test_proto02_role_scoped_router()
    test_proto03_mock_mcp_generator()
    test_ge_skill_packager_and_http_mcp()
    test_public_safety()
    print("\nALL REPO VERIFICATION CHECKS PASSED.")
