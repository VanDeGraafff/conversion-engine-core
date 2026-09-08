#!/usr/bin/env python3
"""config_schema_diff.py — Config Generator, precursor component.

Given two or more candidate configuration drafts (TOML), flattens each into
dotted key paths and reports where the drafts disagree. Motivating case: three
independently written drafts of the same recompiler config existed in the
reference project and none had been reconciled against the real tool.

Arrays of tables ([[section]]) are reported as `section[]`, so structural
differences (a list of stubs vs. a table of stubs) show up as key differences.

Exit code: 0 if all drafts expose the same key set, 1 otherwise.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import tomllib


def flatten(obj, prefix: str = "") -> set[str]:
    keys: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            path = f"{prefix}.{k}" if prefix else k
            keys.add(path)
            keys |= flatten(v, path)
    elif isinstance(obj, list) and obj and all(isinstance(i, dict) for i in obj):
        path = f"{prefix}[]"
        keys.add(path)
        for item in obj:
            keys |= flatten(item, path)
    return keys


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("drafts", nargs="+", type=Path)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if len(args.drafts) < 2:
        ap.error("need at least two drafts to compare")

    keysets: dict[str, set[str]] = {}
    for p in args.drafts:
        try:
            keysets[p.name] = flatten(tomllib.loads(p.read_text(encoding="utf-8")))
        except tomllib.TOMLDecodeError as exc:
            print(f"error: {p} is not valid TOML: {exc}", file=sys.stderr)
            return 1

    common = set.intersection(*keysets.values())
    union = set.union(*keysets.values())
    disputed = sorted(union - common)
    presence = {k: sorted(n for n, ks in keysets.items() if k in ks) for k in disputed}

    if args.json:
        print(json.dumps({"common": sorted(common), "disputed": presence}, indent=2))
    else:
        print(f"Compared {len(keysets)} drafts: {len(common)} common key(s), {len(disputed)} disputed")
        for k in sorted(common):
            print(f"  ALL   {k}")
        for k in disputed:
            print(f"  SOME  {k:40s} <- {', '.join(presence[k])}")
        if disputed:
            print("VERDICT: drafts disagree — reconcile against the real tool's schema before use")
        else:
            print("VERDICT: drafts agree on structure")
    return 0 if not disputed else 1


if __name__ == "__main__":
    raise SystemExit(main())
