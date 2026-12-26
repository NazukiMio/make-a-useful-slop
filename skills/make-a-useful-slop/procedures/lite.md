# lite (Explore Mode / Light Package)

Zero-friction path for wish-first prototyping, exploratory builds, web toys, and single-file scripts with no auth, money, privacy, or public writes. Goal: let the model build fast with minimal ceremony.

## 1. Build First, Zero Forced Interrogation

- Start building immediately when the user's idea is clear enough to materialize.
- Ask 1 short question **only** if there is a genuine blocking ambiguity where guessing would build the wrong thing. Do not force a pre-coding questionnaire or spec documents.

## 2. Skip Heavy Ceremony

- Skip `procedures/bootstrap.md`, `.maus/policy.json`, sealing, and `maus-gate verify`.
- Skip independent review subagents and multi-item decision forms.

## 3. Fast Local Sanity Check

- Run available local syntax checks by file type (`node --check`, `python3 -m py_compile`, `bash -n`) and opportunistically `shellcheck` / `gitleaks` if installed. Skip missing tools; never install new ones.
- Run the main flow once (open the page or run the script) and share a concise summary or screenshot of what works and how to try it.

## 4. When to Propose Graduating to Ship

Pause and suggest graduating to **Ship (Standard)** via `procedures/graduate.md` (never silently upgrade) when:
- Auth, money, privacy, or public writes enter the scope;
- Persistent user data or multiple independent features appear; or
- The user wants deterministic Git gates, `ui`, or `review` modules.

If the work touches login, money, or privacy and stays in Explore, self-check `procedures/security-check.md` Light Checklist before delivery.

## 5. Minimal Persistence

Append 1 row (`package=light`, noting Explore mode) to `docs/spec/decisions.md` so onboarding is not repeated; create no other spec files. On upgrade approval, append a row (`package=standard`, noting superseded row) and initialize Ship gates.
