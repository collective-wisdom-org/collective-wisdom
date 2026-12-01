# As-built: Read ticket cost and context size from Codex sessions (WISE-512)

**Shipped:** in PR #516
**Ticket:** WISE-512
**Spec:** [2026-11-30-wise-512-codex-cost-context-design.md](../specs/2026-11-30-wise-512-codex-cost-context-design.md)

## Differs from the spec

- Spec: the Codex home is `--codex-home`, else `$CODEX_HOME`, else `~/.codex`. Shipped: the rotation check also honours `COS_CODEX_HOME` first, like the other `COS_*` overrides, so tests and a Chief of Staff on another home can point it.
- Spec: the window report's Codex row names are not specified. Shipped: a Codex session's name is the last 8 characters of its id, because Codex ids start with a time prefix that would collide.
- Spec: not stated. Shipped: a session id found in both `sessions/` and `archived_sessions/` counts once, and a session with no `token_count` event is left out, as on Cursor.
- Spec: `$CODEX_THREAD_ID`, when Codex sets it, names the session. Shipped: if that session cannot be found or read, the check still prints `ok (no reset on codex; size unknown)` and exits 0, never `cannot read context`.
- Spec: an event whose total did not grow is skipped. Shipped: an event whose input+output equals the last counted total is a repeat and is skipped; a lower total is a counter restart and counts whole, and later events count from it.
- Spec: Codex cost reaches the dashboard (Goal). Shipped: it reaches `--ticket`, the status and brief scripts and the No Hands cost cap; the dashboard still shows no Codex spend because its spend comes from gantt snapshots (G9).
