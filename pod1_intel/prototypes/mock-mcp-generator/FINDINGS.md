# PROTO-03 Findings — 15-Minute Synthetic Mock MCP Server Generator

**Built by:** Agent 2.1 / Pod 2.2 · **Triggered by:** `DIR-01` (Agent 1.2 Score: 85.8 — `ADOPT_CORE`) · **Date:** 2026-12-02

## Problem Solved
Enterprise customer workshops frequently stall when a target partner connector is still in recruitment (`Red`), pending legal TOS, or missing sandbox credentials. Waiting weeks for live partner access kills activation momentum.

## What Was Built
`generate_mock_mcp.py` compiles any declarative JSON partner spec into a complete, zero-dependency MCP package in **<1 second**:
1. **`server.py`:** Runnable MCP JSON-RPC 2.0 stdio server (`initialize`, `tools/list`, `tools/call`) with 100% `annotations.readOnlyHint` coverage and built-in **two-phase confirmation tokens** (`CONFIRMATION_REQUIRED` → human approval → confirmed execution) on every write tool.
2. **`SKILL.md`:** Automatically generated declarative workflow skill enforcing Read → Confirm → Write and capped at ≤12 role-scoped tools (scored **100/100 CERTIFIED** by `PROTO-01` `lint_skill.py`).
3. **`test_server.py`:** Automated stdio verification harness proving protocol compliance, tool-count bounds, read execution, unconfirmed-write blocking, and confirmed-write execution.

## Usage
```bash
python3 pod1_intel/prototypes/mock-mcp-generator/generate_mock_mcp.py \
  --spec pod1_intel/prototypes/mock-mcp-generator/specs/sample_lakehouse_analytics.json \
  --out /tmp/lakehouse_mock_mcp

python3 /tmp/lakehouse_mock_mcp/test_server.py
python3 pod1_intel/prototypes/skill-policy-linter/lint_skill.py /tmp/lakehouse_mock_mcp/SKILL.md
```

## Factory Impact
- Unblocks **80%-ready simulated customer workshops** in <15 minutes whenever a real partner MCP or sandbox credential lags.
- Ensures customer workflows can be stitched, A2UI-wrapped, and validated via Pod 3 immediately—then swapped to the partner's production MCP server seamlessly once certified.
