#!/usr/bin/env python3
"""verify_source_integrity.py — Validation Layer, component 1.

Verifies a local input artifact against expected hashes AND detects the failure
mode that motivated this tool: planning documents that disagree with each other
about what the expected hash is.

Two sources of expectation are supported and can be combined:
  --expected <hex>        one or more explicit expected digests
  --scan-docs <path>...   documents (md/txt/html) that are grep-scanned for
                          hex tokens of the digest length; every distinct value
                          found counts as a claimed expectation

Exit codes:
  0  artifact matches a single, unanimous expectation
  1  artifact not found
  2  artifact digest does not match the (unanimous) expectation
  3  expectations conflict with each other (documents disagree) — resolve the
     documents before trusting any build that depends on this artifact
  4  no expectation supplied at all
  5  invalid explicit digest (wrong length or non-hex characters)

The artifact is only read to compute a digest. It is never copied, moved,
uploaded, or written anywhere.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

DIGEST_LEN = {"sha1": 40, "sha256": 64, "md5": 32}


def digest_file(path: Path, algo: str) -> str:
    h = hashlib.new(algo)
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def scan_documents(paths: list[Path], hex_len: int) -> dict[str, list[str]]:
    """Return {hex_value: [document, ...]} for every token of the right length."""
    pattern = re.compile(rf"(?<![0-9a-fA-F])[0-9a-fA-F]{{{hex_len}}}(?![0-9a-fA-F])")
    found: dict[str, list[str]] = {}
    for p in paths:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            print(f"warn: cannot read {p}: {exc}", file=sys.stderr)
            continue
        for tok in set(pattern.findall(text)):
            found.setdefault(tok.lower(), []).append(str(p))
    return found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("artifact", type=Path, help="local input artifact (never copied)")
    ap.add_argument("--algo", choices=sorted(DIGEST_LEN), default="sha1")
    ap.add_argument("--expected", action="append", default=[], metavar="HEX")
    ap.add_argument("--scan-docs", nargs="*", type=Path, default=[], metavar="DOC")
    ap.add_argument("--json", action="store_true", help="machine-readable report on stdout")
    args = ap.parse_args(argv)

    report: dict = {"artifact": str(args.artifact), "algo": args.algo}

    # A malformed explicit expectation must not silently become a mismatch or
    # a conflicting "claimed hash". Preserve the existing exit codes 0..4 and
    # reserve exit 5 for invalid operator input.
    expected_format = re.compile(rf"[0-9a-fA-F]{{{DIGEST_LEN[args.algo]}}}")
    if any(expected_format.fullmatch(value) is None for value in args.expected):
        report["verdict"] = "invalid-expectation"
        report["detail"] = "explicit digest must be hexadecimal and match the selected algorithm"
        return _emit(report, args.json, 5)

    claims: dict[str, list[str]] = {}
    for e in args.expected:
        claims.setdefault(e.lower(), []).append("--expected")
    for val, docs in scan_documents(args.scan_docs, DIGEST_LEN[args.algo]).items():
        claims.setdefault(val, []).extend(docs)
    report["claims"] = claims

    if not claims:
        report["verdict"] = "no-expectation"
        return _emit(report, args.json, 4)

    if len(claims) > 1:
        report["verdict"] = "conflict"
        report["detail"] = (
            f"{len(claims)} distinct expected values found across sources — "
            "documents disagree; resolve before building"
        )
        return _emit(report, args.json, 3)

    if not args.artifact.is_file():
        report["verdict"] = "artifact-missing"
        return _emit(report, args.json, 1)

    actual = digest_file(args.artifact, args.algo)
    (expected,) = claims
    report["actual"] = actual
    report["expected"] = expected
    if actual == expected:
        report["verdict"] = "ok"
        return _emit(report, args.json, 0)
    report["verdict"] = "mismatch"
    return _emit(report, args.json, 2)


def _emit(report: dict, as_json: bool, code: int) -> int:
    if as_json:
        print(json.dumps(report, indent=2))
    else:
        print(f"[{report['verdict'].upper()}] {report['artifact']} ({report['algo']})")
        for val, srcs in report.get("claims", {}).items():
            print(f"  claimed {val}  <- {', '.join(srcs)}")
        if "actual" in report:
            print(f"  actual  {report['actual']}")
        if "detail" in report:
            print(f"  {report['detail']}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
