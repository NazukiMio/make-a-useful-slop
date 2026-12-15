# dev-debug

Load ONLY when user `prefs.json` sets `dev_debug: true`.

## Rules
1. Stay silent if no genuine MAUS tool, hook, or rule defect occurred during this run.
2. Record an event ONLY with concrete observed evidence: exact tool/hook name, failure/latency/false-positive symptom, and category (`false_positive` | `perf` | `rule_conflict` | `tool_gap` | `crash` | `other`).
3. Call `record_maus_debug` (or run `python3 tools/maus_debug.py record ...`). Never store secret values, tokens, or unrelated code.
4. Keep the main chat reply focused on the user's task: do NOT write a long meta-retrospective; append only this single closing line:
   `发现 MAUS 潜在问题，请前往 MAUS Studio 查看。`
