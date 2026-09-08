#!/usr/bin/env python3
"""audit_repo_state.py — Validation Layer, component 2.

Compares what a project's planning documents *claim* about repository state
with what the repository *actually* contains. Every check here corresponds to a
real discrepancy found by hand on the reference case; this script makes that
audit repeatable.

Checks (all configurable via a TOML file, see examples/audit.example.toml):
  commits          repo has at least N commits (catches "setup complete" claims
                   on repos with zero history)
  required_files   listed files exist AND are non-empty (catches 0-byte
                   placeholder context files)
  required_dirs    listed directories exist
  gitignore        .gitignore contains every listed pattern
  nested_copy      no sub-directory below the repo root contains its own .git
                   or repeats the repo's own name (catches accidental recursive
                   backup copies dropped into the working tree)
  untracked        no untracked top-level entries outside an allow-list

Output: a plan-vs-reality table and, with --json, a machine-readable report.
Exit code: 0 if every check passes, 1 otherwise.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import tomllib

DEFAULT_CONFIG = {
    "min_commits": 1,
    "required_files": [],
    "required_dirs": [],
    "gitignore_patterns": [],
    "allowed_untracked": [],
}


def git(repo: Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False)
    return proc.returncode, (proc.stdout or proc.stderr).strip()


def check_commits(repo: Path, cfg: dict) -> tuple[bool, str]:
    code, out = git(repo, "rev-list", "--count", "HEAD")
    count = int(out) if code == 0 and out.isdigit() else 0
    return count >= cfg["min_commits"], f"{count} commit(s), need >= {cfg['min_commits']}"


def check_required_files(repo: Path, cfg: dict) -> tuple[bool, str]:
    bad = []
    for rel in cfg["required_files"]:
        p = repo / rel
        if not p.is_file():
            bad.append(f"{rel} (missing)")
        elif p.stat().st_size == 0:
            bad.append(f"{rel} (0 bytes)")
    return not bad, "all present and non-empty" if not bad else "; ".join(bad)


def check_required_dirs(repo: Path, cfg: dict) -> tuple[bool, str]:
    bad = [d for d in cfg["required_dirs"] if not (repo / d).is_dir()]
    return not bad, "all present" if not bad else "missing: " + ", ".join(bad)


def check_gitignore(repo: Path, cfg: dict) -> tuple[bool, str]:
    gi = repo / ".gitignore"
    if not gi.is_file():
        return not cfg["gitignore_patterns"], ".gitignore missing"
    lines = {l.strip() for l in gi.read_text(encoding="utf-8", errors="replace").splitlines()}
    bad = [pat for pat in cfg["gitignore_patterns"] if pat not in lines]
    return not bad, "all patterns present" if not bad else "missing: " + ", ".join(bad)


def check_nested_copy(repo: Path, cfg: dict) -> tuple[bool, str]:
    name = repo.resolve().name
    hits = []
    for p in repo.rglob("*"):
        if not p.is_dir() or ".git" in p.parts[:-1]:
            continue
        rel = p.relative_to(repo)
        if p.name == ".git" and len(rel.parts) > 1:
            hits.append(str(rel.parent) + " (contains nested .git)")
        elif p.name == name and len(rel.parts) >= 1:
            hits.append(str(rel) + " (repeats repo name)")
    return not hits, "no nested copies" if not hits else "; ".join(hits[:5])


def check_untracked(repo: Path, cfg: dict) -> tuple[bool, str]:
    code, out = git(repo, "status", "--porcelain", "--untracked-files=normal")
    if code != 0:
        return False, out
    untracked = sorted({l[3:].split("/")[0] for l in out.splitlines() if l.startswith("??")})
    bad = [u for u in untracked if u not in cfg["allowed_untracked"]]
    return not bad, "clean" if not bad else "untracked: " + ", ".join(bad)


CHECKS = {
    "commits": check_commits,
    "required_files": check_required_files,
    "required_dirs": check_required_dirs,
    "gitignore": check_gitignore,
    "nested_copy": check_nested_copy,
    "untracked": check_untracked,
}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", type=Path)
    ap.add_argument("--config", type=Path, help="TOML config (defaults are permissive)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    cfg = dict(DEFAULT_CONFIG)
    if args.config:
        cfg.update(tomllib.loads(args.config.read_text(encoding="utf-8")))

    if not (args.repo / ".git").exists():
        print(f"error: {args.repo} is not a git repository", file=sys.stderr)
        return 1

    results = {name: fn(args.repo, cfg) for name, fn in CHECKS.items()}
    ok = all(passed for passed, _ in results.values())

    if args.json:
        print(json.dumps({k: {"pass": p, "detail": d} for k, (p, d) in results.items()}, indent=2))
    else:
        width = max(len(k) for k in results)
        print(f"Repository audit: {args.repo.resolve()}")
        for name, (passed, detail) in results.items():
            print(f"  {'PASS' if passed else 'FAIL'}  {name.ljust(width)}  {detail}")
        print("RESULT:", "clean" if ok else "planned state and real state diverge")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
