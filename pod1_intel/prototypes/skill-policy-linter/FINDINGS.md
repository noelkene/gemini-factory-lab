# PROTO-01 Findings — Static `SKILL.md` Policy & Security Linter

**Built by:** Agent 2.1 (Trend Lab Prototype) · **Triggered by:** `DIR-02` (Agent 1.2 Score: 79.5) · **Date:** 2026-12-02

## What Was Built
A zero-dependency static CI linter (`lint_skill.py`) inspired by 2026 supply-chain skill scanners (e.g., SkillSpector) and aligned with the Gemini Agent Factory 12-dimension readiness rubric.

## Checks Implemented
- **Frontmatter Hygiene:** Enforces valid YAML `name` and `description` triggers.
- **Read → Confirm → Write Governance:** Flags any skill referencing write/outbound operations that lacks explicit confirmation, human approval, or `dry_run` language.
- **Security Red Flags:** Catches prompt-injection phrases, piped shell execution, overly permissive modes, and auth/sandbox bypass language.
- **Context-Bloat Guardrail:** Warns when a `SKILL.md` exceeds 2,500 words (encouraging modular role-scoped skills).

## Benchmark & Recommendation
- **Execution Time:** <50ms across all repo skills (0 LLM tokens consumed).
- **Recommended Next Step:** Wire `lint_skill.py` into Pod 3 (`Agent 3.4`) as a fast pre-filter before spinning up live sandbox MCP eval runs, saving sandbox minutes on malformed partner submissions.
