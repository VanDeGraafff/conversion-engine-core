# Conversion Engine

> We turn fragmented, undocumented technical-modernization workflows — decompilation, static recompilation, legacy toolchain orchestration — into a structured, validated, agent-assisted pipeline, proven against a real, hard reference case before being generalized.

Conversion Engine is an orchestration and validation framework. It **wraps** existing modernization tools (static recompilers, decompilers, build systems) behind ordered phases with enforced entry/exit gates — it never replaces them and it is not a decompiler.

This repository is the open **Tool Adapter + Validation layer**: four small, stdlib-only tools plus a fixture suite that anyone can clone and run in under five minutes, with no installation.

## 60-second demo (Python ≥ 3.11, no installs)

```
python3 tests/run_suite.py
```

This builds a synthetic repository reproducing five real defect classes found in an actual modernization project — a repository with zero commits behind a "setup complete" claim, empty context files, a recursive folder copy, conflicting source checksums across planning documents, and three incompatible config drafts — and shows every one caught automatically, each with a distinct exit code.

## The tools

| Tool | Does |
| --- | --- |
| `tools/gate_runner.py` | Ordered phases with entry/exit gates; refuses to advance past a failing gate. |
| `tools/audit_repo_state.py` | Plan-vs-reality audit: commits, non-empty context files, required dirs, ignore patterns, nested copies, untracked clutter. |
| `tools/verify_source_integrity.py` | Hash an input artifact; detect when planning documents disagree about the expected hash (distinct exit code). |
| `tools/config_schema_diff.py` | Diff competing TOML config drafts by flattened key path. |

Every tool is stdlib-only, stateless, offers `--json`, and uses **exit codes as the contract** (0 pass; distinct non-zero codes per failure mode). See `tools/README.md`.

## Design

- **Stdlib-only at runtime.** Zero-install trust: a stranger must be able to run the suite with nothing but a Python interpreter. Dev-only tooling (ruff, CI) is the only exception.
- **Fixtures are the spec.** Every real defect becomes a fixture in `examples/` and a case in `tests/run_suite.py`. A bug fix without a fixture is not fixed.
- **Wrap, don't replace.** Adapters wrap a tool's invocation and add the gates that make its output trustworthy. Semantics stay in the wrapped tool.

## Content & legal policy

Bring-your-own-input, always. The framework operates only on artifacts the operator owns or is authorized to use. It accepts no third-party ROMs, assets, or proprietary binaries, produces none, and distributes none. Targets requiring circumvention of technical protection measures are out of scope.

## License

Apache-2.0. See `LICENSE`.
