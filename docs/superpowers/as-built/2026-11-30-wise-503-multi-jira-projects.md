# As-built: Several Jira projects, each with its own status map, in one repo

**Shipped:** in PR #519
**Ticket:** WISE-503
**Spec:** [2026-11-30-wise-503-multi-jira-projects-design.md](../specs/2026-11-30-wise-503-multi-jira-projects-design.md)

## Differs from the spec

- The spec's dashboard item names `titles.ts`, `api.ts` and `server.ts`. `lists.ts` also changed: the saved Todo and Backlog lists keep ids of every listed Jira key, so `DEF-3` is no longer dropped. `merged.ts`, `open.ts`, `updated.ts` and `backlog.ts` read GitHub issue numbers and stay as they were.
- The dashboard accepts a Jira key as `[A-Z][A-Z0-9]*`, as the Python side does. The old link check was `[A-Z][A-Z0-9_]+`, which refused a one-letter key and accepted `_`.
- `cos_untracked_check.py` no longer imports the module-level `TICKET` regex, which was compiled before the keys were read. `same_ticket_key` does that check.
- `rowValue` and `firstTicked` moved from `api.ts` to `titles.ts` and are exported, so `titles.ts` can read the key row.
