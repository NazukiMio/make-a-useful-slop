# lite (Light Package)

Ultra-light path for web toys and single-file scripts with no auth/money/privacy/public writes and no long-term user data. Goal: minimal ceremony, minimal token overhead.

## 1. Ask Once Before Coding
Ask once in plain words (in the user's language): whether they want a 1-round requirement critique first (pros: trims unneeded features and rework; cost: 1–2 extra Q&A turns and extra tokens). Default: skip. If user opts in, run `product-critique.md` "Before Coding" short form (3-sentence restatement + 1 acceptance criterion). Ask at most once per new feature; skip full pre-coding critique.

## 2. Skip
- Skip `bootstrap.md`, `.maus/profile`, sealing, and `maus-gate verify`.
- Skip independent review subagents and long decision lists (ask 1 concise sentence only when a real trade-off exists).

## 3. Zero-Token Local Self-Check
- Run available local checks by file type: `node --check`, `python3 -m py_compile`, `bash -n`; opportunistically run `shellcheck` / `gitleaks` if installed. Skip missing tools; never install new ones.
- Run the main flow once (open page / run script) and share screenshot or output summary.
- Deliver in the user's report tier (per `prefs.json`): what works now and how to try it.

## 4. When to Propose Upgrading
Pause and ask once to upgrade to Standard (never silently upgrade) if: auth/money/privacy/public writes appear; persistent user data is needed; a second independent feature or many files appear; or the user wants modules beyond critique and light security. If light security is enabled, self-check `security-check.md` Light Checklist before delivery.

## 5. Persist
Append 1 row (`package=light`, noting critique or light security if added) to `docs/spec/decisions.md` so onboarding isn't repeated (create with `product-critique.md` table header if absent); create no other spec files. On upgrade approval, append a row (`package=standard`, noting superseded row) and initialize Standard gates.
