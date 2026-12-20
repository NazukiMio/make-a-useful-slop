# graduate (Prototype-to-Production Graduation)

Use when an **Explore (`light`)** prototype works and the user decides to turn it into a maintained **Ship** project ("graduate this prototype" / "把这版转正").

## 1. Structural Triage (Zero Config)

Run `python3 <skill-dir>/tools/maus_erosion.py --repo .` to inspect the prototype objectively before adding gates:
- Flag god functions (`>120` lines or high branching complexity), source-level circular imports, dead files, and placeholder stubs.
- Delete dead prototypes, unused experiments, and fake placeholder data (`Simpler wins`).

## 2. Lock Core Flows with Real Regression Tests

- Identify the 1–3 core user workflows that must never break.
- Write real behavioral tests hitting the actual entry points (CLI, HTTP, or real browser via `ui_runtime_check.py`) — never mock-only assertions or `assert True` placeholders.
- Verify the tests fail on a real breakage and pass on the current code.

## 3. Attach Minimal Ship Gates

- Run the repo bootstrap procedure to initialize `.maus/policy.json` (`"level": "standard"`, or `"strict"` if auth/money/privacy is involved) and wire `.git/hooks/pre-commit`.
- Record the graduation decision in `docs/spec/decisions.md` (`package=standard` or `package=strict`, superseding `package=light`).

## 4. One-Page Graduation Report

Deliver a concise summary covering:
1. What dead code / stubs were cleaned up and what core regression tests now protect the main flow;
2. The exact proof command and its output (plus one line on what was not covered);
3. At most 1–3 product or architecture Decisions that still need human sign-off.
