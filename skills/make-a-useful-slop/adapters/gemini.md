# Gemini / Antigravity Adapter (Subagent Edition)

Client-specific rules for Gemini / Antigravity paired with `profiles/{standard,strict}.md`. Read `procedures/team.md` before delegating any reviewer or subagent.

- **Single-Session Default**: Run planning, coding, 1–3 file fixes, and all build/test/`maus-gate verify` checks directly in the main session. Do NOT start a swarm or multi-agent committee by default; only use `/swarm` (`swarm` tool) when the user explicitly invokes `/swarm` or asks for parallel multi-module agents.
- **Model Tier**: Use the active session model by default; never hardcode version numbers or manually micromanage quota pools.
- **Progress & Visual Proof**: Sync multi-step work with `update_steps` / `update_focus`. Use `ask_question` or `Artifact(RequestFeedback=true)` with the recommended option first when `onboarding.md` or an ambiguity-gated Decision is needed. For UI/Web repos, use the browser subagent at real milestones to verify live viewport usability.
- **Independent Review**: When `review` is subscribed on substantial or high-risk work, invoke the bundled read-only `maus-reviewer` fresh. For round-2 re-review after fixing `BLOCK` findings, continue/message the same reviewer with incremental `git diff <prev_sha>..HEAD` and updated `artifacts/` evidence. For Strict or multi-module high-risk audits, you may use `run_workflow` with structured `verdict`/`reviewed_sha`/`findings` output. Cite native replies.
- **Low Noise**: Suggest `/grill-me` or `/goal` only when scope diverges sharply or the user asks about workflows.
