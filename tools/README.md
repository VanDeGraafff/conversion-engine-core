# tools/ — Conversion Engine reference implementations

Stdlib-only, Python >= 3.11. No installation; run directly.

| Tool | Layer | One-liner |
| --- | --- | --- |
| `verify_source_integrity.py` | Validation | Hash an input artifact; detect when planning documents disagree about the expected hash (exit 3). |
| `audit_repo_state.py` | Validation | Plan-vs-reality audit: commits, non-empty context files, required dirs, .gitignore patterns, nested copies, untracked clutter. |
| `config_schema_diff.py` | Config Generator (precursor) | Diff competing TOML config drafts by flattened key path. |
| `gate_runner.py` | Workflow Orchestrator | Ordered phases with entry/exit gates; refuses to advance past a failing gate. |

Quick start (from repo root):

```
python3 tools/audit_repo_state.py <repo> --config examples/audit.example.toml
python3 tools/gate_runner.py examples/workflow.example.toml --cwd <repo> --status
python3 tools/config_schema_diff.py examples/schema_drafts/*.toml
python3 tools/verify_source_integrity.py <artifact> --scan-docs <docs...>
```

All tools support `--json` for machine-readable output (except gate_runner, which is line-oriented by design) and use exit codes as the contract.
