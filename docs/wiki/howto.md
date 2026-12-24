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

## 5. Move an Old Repo to `.maus/policy.json`

A repo set up before Batch 9b still has `.maus/profile` (or a `.guardrails/` directory); the gate refuses it until it is converted once:

```bash
maus-gate migrate --dry-run   # shows the converted policy.json
maus-gate migrate             # converts, stages; nothing is committed
git commit                    # unsealed repos
maus-gate reseal              # sealed / strict / high_risk repos instead of a plain commit
```

## 6. Commit Only Your Part When the Tree Has Someone Else's Staged Work

The maintainer often has uncommitted doc reorganisation staged. Build the commit from a temporary index so their staging stays put: `GIT_INDEX_FILE=<tmp> git read-tree HEAD`, `git add` your files, write blobs for files that also hold their hunks (HEAD plus only your lines) with `git hash-object -w` + `git update-index --cacheinfo`, then `git write-tree`, `git commit-tree -p HEAD`, `git update-ref HEAD`, and finally `git reset -q HEAD -- <your files>` with the normal index. Check afterwards that their renames still show as staged.

## 7. Work on MAUS While Using MAUS

The installed runtime (`~/.local/share/maus/runtime/`) is the judge; this repo is the code under test. Install a copy, never `--link`: with a link, editing the repo also edits the rules checking you. Don't edit the installed copy mid-task; reinstall after the change has passed.

## 8. Read `artifacts/verify-report.json`

- `checks[]`: every declared command that ran, its source (`brief`, `policy`, `module`, `frozen`) and exit code.
- `checks_declared: false`: no `proof` in `artifacts/brief.json` and no `verify` in `.maus/policy.json`; a repo with the `gate` module fails.
- `overall_pass: true` covers the gate's own checks and declared commands. It does not say a review happened; that evidence is `artifacts/review.json` matching HEAD.

Source reference: [docs/maintainer/README.md](../maintainer/README.md).
