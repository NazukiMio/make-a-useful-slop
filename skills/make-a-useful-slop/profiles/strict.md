# Strict Profile (`heavy` / `strict`)

For auth, ledgers/money, multi-tenant, private data, and core shared libraries. Inherit `profiles/standard.md` and add:

- **Seal from day one**: Initialize via `bootstrap.md` (`preset=heavy`), require `gitleaks`; run 1 negative + 1 positive boundary drill in `mktemp -d` per `guardrail-forger.md` section 1 step 5, then seal `gate2.sha`, `gate2-init.sha`, `gate-version`, and `manifest.sha256` (including `profile`). Recommend protected-branch CI + `CODEOWNERS` locking `.maus/`.
- **Pre-coding extras**: Document threat boundaries in `docs/spec/02-arch.md`; add boundary tests for every `[KEEP]` item; even small fixes start with a failing boundary test.
- **Dual review on every code change**: Run `maus-gate verify` before delivery (`--since` allowed for small fixes) requiring `profile_level == "strict"` and `overall_pass == true`, followed by fresh read-only UX + security review (default `security:full`; if user downgraded/unsubscribed `security`, follow `slop-audit.md` and log in `decisions.md`). Never waive via self-check.
- **Cross-family review**: Prefer a different model family; otherwise disclose degradation and advise a second tool. Disclose reviewer model in delivery.
- **No-echo rule applies strictly to credentials and privacy fields**, never to normal user input errors.
