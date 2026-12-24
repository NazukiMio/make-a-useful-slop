# upgrade
Upgrade an older MAUS repository (legacy `.guardrails/`, an old `.maus/profile`, or outdated hook/gate/CI config) to `.maus/policy.json` while keeping project rules and preferences intact. Always preview first and wait for one user confirmation before changing repository files.

## 1. Read-Only Inspection
1. Locate `maus-gate` (on `PATH`, or `$SRC/guardrails/maus-gate` via `resources/` inside this skill dir).
2. At repo root, check `.guardrails/`, `.maus/profile` and `.maus/policy.json`. If none exists, explain in user language that MAUS is not enabled in this repo yet and route to `onboarding.md`; stop without editing.
3. Inspect: layout (`.guardrails/` vs `.maus/`), sealed status (`manifest.sha256` / `gate2.sha`), offline `.maus/vendored/`, hooks (`git config --local --get core.hooksPath` and `.git/hooks/pre-commit`), `.maus/gate-version`, `.github/workflows/verify.yml` (checks whether `.guardrails/verify.sh` is called without `.maus/vendored` or release tarball fallback), and `git status --short`.
4. Run `maus-gate migrate --dry-run` when `.guardrails/` or `.maus/profile` exists (the gate no longer reads either); if already `.maus/` and sealed with missing or older `.maus/gate-version`, run `maus-gate reseal --dry-run`.

## 2. Single Preview & User Confirmation
Present one short checklist in the user's `prefs.json` tier and language (skipping steps not needed):
- Convert the old profile into `.maus/policy.json` (keeps any `verify` list), move legacy `.guardrails/` config -> `.maus/`, remove copied judge scripts (preserving `.maus/preferences.json`), and sync `# MAUS-START..# MAUS-END` in `.gitignore`.
- Unset `core.hooksPath=.guardrails` and install thin `.git/hooks/pre-commit` (preserving foreign custom hooks and noting where to call `maus-gate commit` if one exists).
- Optional: update `.github/workflows/verify.yml` from `$SRC/templates/github/workflows/verify.yml`, or refresh `.maus/vendored/` via `maus-gate vendor` if used.
- Sealed repos only: the user runs `maus-gate reseal` in their own terminal to lock `.maus/` and record `.maus/gate-version`.
Note explicitly that any unrelated uncommitted changes in the repo will NOT be committed automatically. Wait for 1 confirmation before proceeding.

## 3. Execute & Verify
1. If `.guardrails/` or `.maus/profile` exists, run `maus-gate migrate` (stages the change and syncs `.gitignore`; unsealed repos then commit it).
2. If already `.maus/`, copy `$SRC/guardrails/pre-commit` to `.git/hooks/pre-commit` (`chmod +x`) when missing (with `core.hooksPath` unset and no foreign hook) and run `maus-gate sync-ignore` if `# MAUS-START` is missing.
3. Apply user-approved `.github/workflows/verify.yml` updates (preserving custom triggers/steps) or `maus-gate vendor` refresh.
4. For sealed repos, ask the user to run `maus-gate reseal` in their own terminal (it refuses agents; commits only the guardrail & seal boundary), then continue.
5. Run `maus-gate doctor` and `maus-gate verify`. Report what upgraded, confirm `.maus/preferences.json` stayed untouched, and share the verification status (noting cleanly if prior uncommitted edits leave `worktree_clean: false`).
