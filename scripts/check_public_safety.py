#!/usr/bin/env python3
"""Pre-commit public-safety guardrail for gemini-factory-lab.

Scans all git-tracked / non-ignored files to ensure NO corporate-confidential
identifiers, employee emails, internal go/ links, real customer telemetry,
or raw credentials are ever committed to a public GitHub repository.
"""

from __future__ import annotations

import pathlib
import re
import subprocess
import sys

BLOCKED_PATTERNS = [
    (r"@google\.com\b", "Internal corporate email address"),
    (r"\bgo/[a-z0-9][a-z0-9_-]{2,}\b", "Internal go/ shortlink"),
    (r"partner-engg-agents|partner-engg-sobi|166797163813", "Internal GCP project ID or number"),
    (r"14ZH-iLIZ-2-Hh-yn5T6sJ6xWFaA6GoEd|1wi7TBB_uQTG-e5QB1EMfZCLn4Fxq_KX4queZ1w3pqBI", "Private Drive outbox ID"),
    (r"gf-hub-v2-\d+\.us-central1\.run\.app", "Internal Cloud Run service URL"),
    (r"1ZXZ8v85rhkZWlbYc4FfsPbsSgQoJa_YR", "Internal Google Drive folder ID"),
    (r"1L-uRJySb8m4iOfdyQ64uPY3-f6hj4MTnnjIjasHHhEU", "Internal EAP tracker ID"),
    (r"\b(NextEra|Home Depot|Robert Bosch|Infineon|SIGNAL IDUNA|Airbus|proSapient|ComplyAdvantage)\b",
     "Real customer name (belongs only in local_private/)"),
    (r"(AIza[0-9A-Za-z_-]{35}|ghp_[0-9A-Za-z]{36}|AKIA[0-9A-Z]{16})", "Potential API key or secret"),
]

SKIP_DIRS = {".git", "local_private", "__pycache__"}
SELF_PATH = pathlib.Path(__file__).resolve()


def scan_repo(repo_root: pathlib.Path) -> list[tuple[pathlib.Path, int, str, str]]:
    findings: list[tuple[pathlib.Path, int, str, str]] = []
    for path in repo_root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(repo_root).parts):
            continue
        if path.resolve() == SELF_PATH:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            for pattern, reason in BLOCKED_PATTERNS:
                if re.search(pattern, line):
                    findings.append((path.relative_to(repo_root), lineno, reason, line.strip()[:120]))
    return findings


def main() -> int:
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    findings = scan_repo(repo_root)
    if findings:
        print("PUBLIC SAFETY CHECK FAILED! Blocked patterns found:")
        for rel, lineno, reason, snippet in findings:
            print(f"  - {rel}:{lineno} [{reason}]: {snippet}")
        return 1

    # Also verify local_private is ignored if git is initialized
    if (repo_root / ".git").exists():
        res = subprocess.run(
            ["git", "-C", str(repo_root), "check-ignore", "local_private/"],
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            print("PUBLIC SAFETY CHECK FAILED! local_private/ is not ignored by .gitignore")
            return 1

    print("PUBLIC SAFETY CHECK PASSED: 0 confidential patterns found outside local_private/.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
