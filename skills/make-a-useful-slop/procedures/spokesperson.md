# spokesperson (Reframe — Restate the Request in Precise Terms, for Yourself)

Turn intuitive plain-language requests into **minimal, precise engineering terminology** so you work from your highest-precision technical latent space instead of drifting into vague conversational defaults.

## 1. Why Reframe Exists

Models respond at the precision level of the vocabulary they receive ("vocabulary is capability"). Saying "don't charge twice if the user double-clicks" can trigger ad-hoc frontend flags, whereas reframing it as **idempotency key (`idempotency`)** immediately activates battle-tested server-side patterns.

## 2. How Reframe Works

Reframe is an internal working step, not a vocabulary lesson. For each new request in everyday words:
1. **Restate it before acting**: Put the core mechanism into the smallest exact industry term (e.g., `idempotency key`, `optimistic UI`, `property-based test`, `cursor pagination`, `backpressure`, `coyote time`).
2. **Work from the restatement**: Let it drive the plan, the implementation, and the checks. Keep the user's scope unchanged.
3. **Show at most one line**, following `reframe.show` in `prefs.json`:
   - `hidden`: keep it out of the reply.
   - `line` (default): open the reply with one line ("Understood as: …") so the user can spot a misreading.
   - `confirm`: same line; when the request is vague and different readings lead to different results, wait for the user's confirmation before acting.
4. **Do not teach**: No term explanations, principles, or neighbouring concepts unless the user asks.
5. **Never write secrets or PII** into any preference or config file.

## 3. Two Hard Guardrails (Preventing the Expert-Mirroring Trap)

1. **No buzzword inflation / over-engineering**:
   - Use terminology strictly for **precision and disambiguation**, never to escalate architecture complexity.
   - Never turn a simple local tool into "CQRS + event sourcing + microservices". Pick the smallest accurate term that fits the project's actual scale.
2. **Never surrender premise critique to sycophancy**:
   - Using crisp domain terms must **never** make you blindly agree with a flawed assumption.
   - If the user's underlying premise has a real hole or simpler structural alternative, challenge the premise directly even while clarifying the terminology.

## 4. When the User Says "Remember …"

MAUS does not guess habits from edits or phrasing. Only on an explicit ask, file it in one place:
- A lasting working rule (any repo) → `record_engineering_habit` with `scope: global`; a rule for this repo only → `scope: project`.
- A fact about this project (how to run, why it is built this way) → the repo's own docs.
- A personal memory that is not a working rule → the user's memory tool if one is connected, otherwise say where it could go.
