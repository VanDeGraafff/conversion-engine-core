#!/usr/bin/env python3
"""run_suite.py — the repeatable fixture suite (10 cases).

Rebuilds, in a temp directory, a synthetic repository reproducing the five
defect classes found in the reference-case audit; runs all four tools against
the broken state, the remediated state, and the shipped fixtures; asserts the
exact exit code of every run. This is the executable definition of "the tools
work".

Usage:  python3 tests/run_suite.py [--quiet]
Exit:   0 all cases pass · 1 any case fails
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
EX = ROOT / "examples"
QUIET = "--quiet" in sys.argv


def sh(*args: str, cwd: Path | None = None) -> None:
    subprocess.run(args, cwd=cwd, check=True, capture_output=True)


def run_tool(script: str, *args: str, cwd: Path | None = None) -> tuple[int, str]:
    proc = subprocess.run(
        [sys.executable, str(TOOLS / script), *args],
        cwd=cwd, capture_output=True, text=True, timeout=180, check=False,
    )
    return proc.returncode, proc.stdout + proc.stderr


def build_bad_repo(base: Path) -> Path:
    """Synthetic repo reproducing the audit findings. Name is fixed so the
    nested-copy check (dir repeating the repo name) triggers deterministically."""
    repo = base / "testrepo"
    repo.mkdir()
    sh("git", "init", "-q", str(repo))
    sh("git", "-C", str(repo), "config", "user.email", "suite@local")
    sh("git", "-C", str(repo), "config", "user.name", "suite")
    for d in ("_context", "tools", "runtime", "docs"):
        (repo / d).mkdir()
    (repo / "_context/PROJECT.md").touch()            # 0 bytes
    (repo / "_context/CURRENT_PHASE.md").touch()      # 0 bytes
    (repo / "_context/DECISIONS.md").write_text("# decisions\n")
    (repo / ".gitignore").write_text("input/\ngenerated/\nbuild/\n")  # *.bin missing
    nested = repo / "testrepo" / "nested"             # recursive copy
    nested.mkdir(parents=True)
    (nested / "stray.txt").write_text("x")
    sh("git", "-C", str(repo), "add", ".gitignore", "_context")       # staged, 0 commits
    return repo


def remediate(repo: Path) -> None:
    shutil.rmtree(repo / "testrepo")
    (repo / "patches").mkdir()
    (repo / "_context/PROJECT.md").write_text("# project context\n")
    (repo / "_context/CURRENT_PHASE.md").write_text("# phase\n")
    with (repo / ".gitignore").open("a") as f:
        f.write("*.bin\n")
    sh("git", "-C", str(repo), "add", "-A")
    sh("git", "-C", str(repo), "commit", "-qm", "feat: initial project structure")


def main() -> int:
    results: list[tuple[str, bool, str]] = []

    def case(name: str, got: int, want: int, extra_ok: bool = True) -> None:
        ok = (got == want) and extra_ok
        results.append((name, ok, f"exit {got}, expected {want}"))
        if not QUIET:
            print(f"  {'PASS' if ok else 'FAIL'}  {name:52s} exit={got} want={want}")

    td = tempfile.mkdtemp()          # manual cleanup: Windows needs chmod on .git objects
    try:
        base = Path(td)
        repo = build_bad_repo(base)
        audit_cfg = str(EX / "audit.example.toml")
        wf = str(EX / "workflow.example.toml")

        rc, _ = run_tool("audit_repo_state.py", str(repo), "--config", audit_cfg)
        case("audit on broken repo detects all defect classes", rc, 1)

        rc, out = run_tool("gate_runner.py", wf, "--cwd", str(repo))
        case("gate_runner stops at failing P0 exit gate", rc, 1, "STOP: P0" in out)

        remediate(repo)

        rc, _ = run_tool("audit_repo_state.py", str(repo), "--config", audit_cfg)
        case("audit on remediated repo is clean", rc, 0)

        rc, out = run_tool("gate_runner.py", wf, "--cwd", str(repo), "--status")
        case("gate_runner --status: P0 complete, P1 open", rc, 1,
             "[COMPLETE] P0" in out and "P1" in out)

        drafts = sorted((EX / "schema_drafts").glob("draft_*.toml"))
        rc, out = run_tool("config_schema_diff.py", *map(str, drafts))
        case("schema diff flags disputed keys across 3 drafts", rc, 1, "disputed" in out)

        art = base / "artifact.bin"
        art.write_bytes(b"conversion-engine-fixture" * 4096)
        docs = sorted((EX / "manifests").glob("*.md"))
        rc, _ = run_tool("verify_source_integrity.py", str(art), "--scan-docs", *map(str, docs))
        case("integrity: conflicting docs -> distinct exit 3", rc, 3)

        good = hashlib.sha1(art.read_bytes()).hexdigest()
        rc, _ = run_tool("verify_source_integrity.py", str(art), "--expected", good)
        case("integrity: unanimous correct expectation", rc, 0)

        rc, _ = run_tool("verify_source_integrity.py", str(art), "--expected", "0" * 40)
        case("integrity: wrong expectation -> mismatch exit 2", rc, 2)

        rc, out = run_tool("verify_source_integrity.py", str(art), "--expected", "not-a-hash")
        case("integrity: invalid explicit digest -> exit 5", rc, 5,
             "INVALID-EXPECTATION" in out)

        rc, out = run_tool("verify_source_integrity.py", str(art),
                           "--algo", "sha256", "--expected", good)
        case("integrity: digest algorithm mismatch -> exit 5", rc, 5,
             "INVALID-EXPECTATION" in out)

    finally:
        def _onerr(func, path, _exc):
            os.chmod(path, 0o700)
            func(path)
        shutil.rmtree(td, onerror=_onerr)

    failed = [n for n, ok, _ in results if not ok]
    print(f"SUITE: {len(results) - len(failed)}/{len(results)} cases passed"
          + ("" if not failed else f" — FAILED: {', '.join(failed)}"))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
