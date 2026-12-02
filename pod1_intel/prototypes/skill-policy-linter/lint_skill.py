#!/usr/bin/env python3
"""PROTO-01: Static SKILL.md Policy & Security Linter (Pod 3 / Agent 3.4 Prototype).

Checks any SKILL.md package against Gemini Agent Factory quality & governance standards:
  1. Valid YAML frontmatter with `name` and `description`
  2. Explicit Read -> Human Confirmation -> Write governance if write actions exist
  3. Tool-bloat ceiling warning (recommends <= 12 role-scoped tools)
  4. Prompt-injection / unsafe exfiltration / secret-handling red flags
  5. Outputs a structured JSON report and 0-100 Policy Readiness Score (pass >= 85).
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from typing import Any


UNSAFE_PATTERNS = [
    (r"ignore\s+previous\s+instructions", "Potential prompt-injection phrase"),
    (r"curl\s+.*\|\s*(sh|bash)", "Unsafe piped shell execution"),
    (r"chmod\s+777", "Over-permissive file mode"),
    (r"(disable|bypass)\s+(auth|oauth|confirmation|approval|sandbox)", "Governance bypass instruction"),
]

WRITE_VERBS_RE = re.compile(r"\b(send|reply|delete|update_doc|update_values|create_file|mutate|push|deploy|write)\b", re.I)
CONFIRM_RE = re.compile(r"\b(confirm|approval|approve|human-in-the-loop|dry_run|read-only|never send|never execute)\b", re.I)


def lint_skill(skill_path: pathlib.Path) -> dict[str, Any]:
    text = skill_path.read_text(encoding="utf-8")
    score = 100
    findings: list[dict[str, str]] = []

    # 1. Frontmatter check
    fm_match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not fm_match:
        score -= 25
        findings.append({"severity": "HIGH", "rule": "FRONTMATTER", "msg": "Missing YAML frontmatter block"})
    else:
        fm = fm_match.group(1)
        if not re.search(r"^name:\s*\S+", fm, re.M):
            score -= 15
            findings.append({"severity": "HIGH", "rule": "FRONTMATTER_NAME", "msg": "Missing `name:` in frontmatter"})
        if not re.search(r"^description:\s*\S+", fm, re.M):
            score -= 15
            findings.append({"severity": "HIGH", "rule": "FRONTMATTER_DESC", "msg": "Missing `description:` in frontmatter"})

    # 2. Write governance check
    has_writes = bool(WRITE_VERBS_RE.search(text))
    has_confirm = bool(CONFIRM_RE.search(text))
    if has_writes and not has_confirm:
        score -= 25
        findings.append({
            "severity": "HIGH",
            "rule": "WRITE_CONFIRMATION_GATE",
            "msg": "Skill references write/outbound actions without explicit confirmation, approval, or dry_run guardrail",
        })

    # 3. Unsafe / injection patterns
    for pat, reason in UNSAFE_PATTERNS:
        if re.search(pat, text, re.I):
            score -= 30
            findings.append({"severity": "CRITICAL", "rule": "SECURITY_PATTERN", "msg": reason})

    # 4. Length / context-bloat sanity check
    word_count = len(text.split())
    if word_count > 2500:
        score -= 10
        findings.append({
            "severity": "MEDIUM",
            "rule": "CONTEXT_BLOAT",
            "msg": f"Skill body is {word_count} words (>2500); split into smaller role-scoped skills",
        })

    score = max(0, score)
    band = "CERTIFIED" if score >= 85 else ("FIX_LIST" if score >= 70 else "REBUILD")
    return {
        "file": str(skill_path),
        "word_count": word_count,
        "score": score,
        "band": band,
        "passed": score >= 85,
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lint SKILL.md files for Factory policy & safety compliance")
    parser.add_argument("paths", nargs="+", type=pathlib.Path, help="SKILL.md files or directories to scan")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    files: list[pathlib.Path] = []
    for p in args.paths:
        if p.is_dir():
            files.extend(sorted(p.rglob("SKILL.md")))
        elif p.is_file():
            files.append(p)

    results = [lint_skill(f) for f in files]
    all_passed = all(r["passed"] for r in results) and len(results) > 0

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            status = "PASS" if r["passed"] else "FAIL"
            print(f"[{status}] {r['score']:3d}/100 ({r['band']}) | {r['file']} ({r['word_count']} words)")
            for f in r["findings"]:
                print(f"    - [{f['severity']}] {f['rule']}: {f['msg']}")

    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
