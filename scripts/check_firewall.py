#!/usr/bin/env python3
"""check_firewall.py — public-surface identifier gate.

Scans the paths that ship in the public release for forbidden identifiers
(reference-case names, checksums, internal codenames). Patterns are supplied
out-of-band and are NEVER committed:

  1. --patterns FILE            (default: .firewall-patterns, git-ignored)
  2. env FIREWALL_PATTERNS      (comma-separated; used by CI via secret)

Matches are reported as file:line + pattern *index* — the pattern text itself
is never echoed, so logs stay clean.

Exit codes: 0 clean (or skipped with a warning when no patterns are supplied,
so public forks without the secret don't fail) · 1 at least one hit.
"""
from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path

PUBLIC_PATHS = ["tools", "examples", "tests", "scripts", "selfcheck",
                "README.md", "CHANGELOG.md", "LICENSE", ".github",
                ".firewall-patterns.example"]


def load_patterns(path: Path) -> list[str]:
    pats: list[str] = []
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                pats.append(line.lower())
    env = os.environ.get("FIREWALL_PATTERNS", "")
    pats += [p.strip().lower() for p in env.split(",") if p.strip()]
    return pats


def iter_files(root: Path) -> list[Path]:
    proc = subprocess.run(["git", "-C", str(root), "ls-files", "--", *PUBLIC_PATHS],
                          capture_output=True, text=True, check=False)
    if proc.returncode == 0 and proc.stdout.strip():
        return [root / l for l in proc.stdout.splitlines()]
    out: list[Path] = []
    for p in PUBLIC_PATHS:
        q = root / p
        if q.is_file():
            out.append(q)
        elif q.is_dir():
            out += [f for f in q.rglob("*") if f.is_file()]
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument("--patterns", type=Path, default=None)
    args = ap.parse_args()

    pat_file = args.patterns or (args.root / ".firewall-patterns")
    patterns = load_patterns(pat_file)
    if not patterns:
        print("firewall: no patterns supplied (file or FIREWALL_PATTERNS env) — check skipped")
        return 0

    hits = 0
    for f in iter_files(args.root):
        if f.name == ".firewall-patterns":
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="replace").lower()
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for idx, pat in enumerate(patterns):
                if pat in line:
                    print(f"HIT  {f.relative_to(args.root)}:{lineno}  pattern #{idx}")
                    hits += 1
    if hits:
        print(f"firewall: {hits} hit(s) — public surface contains forbidden identifiers")
        return 1
    print(f"firewall: clean ({len(patterns)} patterns checked)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
