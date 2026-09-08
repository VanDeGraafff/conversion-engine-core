# Changelog

Format: Keep a Changelog; versioning: SemVer.

## [1.0.0] — 2026-09-08

### Added
- Public release of the Tool Adapter + Validation layer.
- `tools/`: gate_runner, audit_repo_state, verify_source_integrity, config_schema_diff (stdlib-only, Python ≥ 3.11).
- `tests/run_suite.py`: 8-case fixture suite with expected-exit-code assertions.
- `examples/`: synthetic fixtures reproducing five real defect classes.
- `scripts/check_firewall.py`: public-surface identifier gate (patterns supplied out-of-band).
- CI: compile + fixtures on ubuntu/macos/windows × py3.11/3.12, lint, firewall.
