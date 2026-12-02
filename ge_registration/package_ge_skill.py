#!/usr/bin/env python3
"""Gemini Enterprise (Sobi) Agent Skill Packager.

Packages a skill directory into a Gemini Enterprise-compliant `.zip` archive
following the strict Agent Skills layout required by the GE skill packager:
  - Keeps ONLY `SKILL.md` and files under `scripts/`, `references/`, `assets/`.
  - Runs PROTO-01 `lint_skill.py` first; refuses to package skills scoring < 85.
"""

from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys
import zipfile

ALLOWED_TOP_LEVEL_FILES = {"SKILL.md"}
ALLOWED_TOP_LEVEL_DIRS = {"scripts", "references", "assets"}


def package_skill(skill_dir: pathlib.Path, out_zip: pathlib.Path, linter_path: pathlib.Path) -> pathlib.Path:
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        raise FileNotFoundError(f"Missing SKILL.md in {skill_dir}")

    # Enforce PROTO-01 policy/security gate before packaging
    res = subprocess.run([sys.executable, str(linter_path), str(skill_md)], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"PROTO-01 Skill Policy Linter rejected {skill_md}:\n{res.stdout}\n{res.stderr}")

    out_zip.parent.mkdir(parents=True, exist_ok=True)
    kept: list[str] = []
    skipped: list[str] = []

    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(skill_dir.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(skill_dir)
            top = rel.parts[0]
            if (len(rel.parts) == 1 and top in ALLOWED_TOP_LEVEL_FILES) or (
                len(rel.parts) > 1 and top in ALLOWED_TOP_LEVEL_DIRS
            ):
                zf.write(path, arcname=rel.as_posix())
                kept.append(rel.as_posix())
            else:
                skipped.append(rel.as_posix())

    print(f"[PACKAGED] {out_zip} ({len(kept)} files kept; {len(skipped)} non-spec files excluded)")
    if skipped:
        print(f"           Excluded (not in SKILL.md/scripts/references/assets): {', '.join(skipped)}")
    return out_zip


def main(argv: list[str] | None = None) -> int:
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    linter = repo_root / "pod1_intel/prototypes/skill-policy-linter/lint_skill.py"

    parser = argparse.ArgumentParser(description="Package Agent Skills into Gemini Enterprise .zip bundles")
    parser.add_argument("--skill-dir", required=True, type=pathlib.Path, help="Directory containing SKILL.md")
    parser.add_argument("--out-zip", required=True, type=pathlib.Path, help="Output .zip path")
    args = parser.parse_args(argv)

    package_skill(args.skill_dir, args.out_zip, linter)
    return 0


if __name__ == "__main__":
    sys.exit(main())
