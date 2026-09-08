#!/usr/bin/env python3
"""gate_runner.py — Workflow Orchestrator, minimum viable form.

Reads an ordered workflow definition (TOML), evaluates each phase's entry
conditions and exit gates, and refuses to advance past a failing gate.
This is the executable form of the rule "never skip phases, never merge
tasks, never proceed without meeting exit gates".

Workflow file shape (see examples/workflow.example.toml):

    [[phase]]
    id = "P0"
    name = "Environment Setup"
    [[phase.entry]]   # optional
    kind = "file_exists"      # file_exists | dir_exists | command
    path = "README.md"
    [[phase.exit]]
    kind = "command"
    run  = "cmake --version"  # must exit 0
    desc = "CMake installed"

Modes:
  gate_runner.py workflow.toml            evaluate all phases in order, stop at first failed exit gate
  gate_runner.py workflow.toml --phase P1 evaluate one phase only (entry + exit)
  gate_runner.py workflow.toml --status   evaluate everything, never stop, print a matrix

Exit code: 0 if every evaluated gate passed, 1 otherwise.
"""
from __future__ import annotations

import argparse
import shlex
import subprocess
import sys
from pathlib import Path

import tomllib


def evaluate(check: dict, cwd: Path) -> tuple[bool, str]:
    kind = check.get("kind")
    if kind == "file_exists":
        p = cwd / check["path"]
        ok = p.is_file() and (p.stat().st_size > 0 or check.get("allow_empty", False))
        return ok, f"file {check['path']}" + ("" if ok else " (missing or empty)")
    if kind == "dir_exists":
        ok = (cwd / check["path"]).is_dir()
        return ok, f"dir {check['path']}" + ("" if ok else " (missing)")
    if kind == "command":
        try:
            proc = subprocess.run(
                shlex.split(check["run"]), cwd=cwd, capture_output=True, text=True,
                timeout=check.get("timeout", 120), check=False,
            )
            ok = proc.returncode == 0
            tail = (proc.stdout or proc.stderr).strip().splitlines()[-1:] or [""]
            return ok, f"{check.get('desc', check['run'])}" + ("" if ok else f" (exit {proc.returncode}: {tail[0][:80]})")
        except FileNotFoundError:
            return False, f"{check.get('desc', check['run'])} (command not found)"
        except subprocess.TimeoutExpired:
            return False, f"{check.get('desc', check['run'])} (timeout)"
    return False, f"unknown check kind: {kind!r}"


def run_phase(phase: dict, cwd: Path) -> tuple[bool, bool, list[str]]:
    lines = []
    entry_ok = True
    for c in phase.get("entry", []):
        ok, msg = evaluate(c, cwd)
        entry_ok &= ok
        lines.append(f"    entry {'PASS' if ok else 'FAIL'}  {msg}")
    exit_ok = True
    for c in phase.get("exit", []):
        ok, msg = evaluate(c, cwd)
        exit_ok &= ok
        lines.append(f"    exit  {'PASS' if ok else 'FAIL'}  {msg}")
    return entry_ok, exit_ok, lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("workflow", type=Path)
    ap.add_argument("--cwd", type=Path, default=Path.cwd(), help="project root the checks run against")
    ap.add_argument("--phase", help="evaluate only this phase id")
    ap.add_argument("--status", action="store_true", help="evaluate all phases, never stop early")
    args = ap.parse_args(argv)

    wf = tomllib.loads(args.workflow.read_text(encoding="utf-8"))
    phases = wf.get("phase", [])
    if args.phase:
        phases = [p for p in phases if p.get("id") == args.phase]
        if not phases:
            print(f"error: no phase with id {args.phase!r}", file=sys.stderr)
            return 1

    all_ok = True
    for phase in phases:
        entry_ok, exit_ok, lines = run_phase(phase, args.cwd)
        state = "COMPLETE" if (entry_ok and exit_ok) else ("BLOCKED-ENTRY" if not entry_ok else "OPEN")
        print(f"[{state}] {phase.get('id')} — {phase.get('name', '')}")
        print("\n".join(lines))
        if not (entry_ok and exit_ok):
            all_ok = False
            if not args.status and not args.phase:
                print(f"STOP: {phase.get('id')} exit gate not met — later phases not evaluated")
                break
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
