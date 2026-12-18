# How to Run, Sync, Test, and Release

## 1. Sync Guardrails & Templates (Source of Truth -> Skill Resources)

`src/guardrails/` and `templates/` are the source of truth. After changing either directory, always sync into `skills/make-a-useful-slop/resources/`:

```bash
bash scripts/install-skill.sh --sync
```

## 2. Build MAUS Studio Frontend

```bash
node src/studio/ui-src/build.mjs
```

## 3. Tiered Verification Suites

Selftests run in throwaway `/tmp` repos and never touch real repos or installed plugins.

```bash
# Docs, skill wiring, prompt-budget, and HUMAN-ONLY header checks (fast, seconds)
bash tests/guardrail-selftest/run.sh --suite docs

# Studio MCP server + UI checks
bash tests/guardrail-selftest/run.sh --suite studio

# Full end-to-end suite (required before releasing or after core guardrail/hook edits, ~10 min)
bash tests/guardrail-selftest/run.sh
```

## 4. Frozen Runtime Release Packaging

Build Studio, sync resources, then pack a self-contained frozen runtime into `dist/maus/`:

```bash
node src/studio/ui-src/build.mjs
bash scripts/install-skill.sh --sync
bash scripts/package-runtime.sh
```

To launch the standalone Studio web UI from an installed runtime without a host client:

```bash
python3 ~/.local/share/maus/runtime/studio/web_server.py
```

Source reference: [docs/maintainer/README.md](../maintainer/README.md).
