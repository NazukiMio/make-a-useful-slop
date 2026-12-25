# Strict Profile (`heavy` / `strict` — High-Risk Ship Mode)

For auth, ledgers/money, multi-tenant systems, private data, and core shared libraries. Inherits `profiles/standard.md` and adds:

- **Seal from day one**: Initialize via `procedures/bootstrap.md` (`"level": "strict"`), require `gitleaks`, run 1 negative + 1 positive boundary drill in `mktemp -d` (`procedures/guardrail-forger.md` §1 step 4), and seal `gate2.sha`, `gate2-init.sha`, `gate-version`, and `manifest.sha256` (including `policy.json`). Recommend protected-branch CI + `CODEOWNERS` locking `.maus/`.
- **Boundary-first discipline**: Document threat boundaries in `docs/spec/02-arch.md`; add boundary tests for every `[KEEP]` item; start even small fixes with a failing boundary test.
- **Verified delivery & independent review**: Run `maus-gate verify` before delivery (`--since` allowed for small fixes) requiring `profile_level == "strict"` and `overall_pass == true`, followed by fresh read-only UX + security review (default `security:full`; if downgraded, log in `docs/spec/decisions.md`). Never waive via self-check.
- **Cross-family review**: Prefer a different model family from the coder when available; otherwise disclose degradation and advise a second tool. Disclose the reviewer model in delivery.
- **Targeted no-echo**: No-echo redaction applies strictly to credentials and privacy fields — never obscure normal user input errors.
