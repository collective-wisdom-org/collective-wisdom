# As-built: Map a Jira ticket to its repo and read that repo's own project config

**Shipped:** in PR #527
**Ticket:** WISE-522
**Spec:** [2026-12-07-wise-522-jira-ticket-repo-mapping-design.md](../specs/2026-12-07-wise-522-jira-ticket-repo-mapping-design.md)

## Differs from the spec

- The spec blocks a ticket on a missing `project.md`, a `Repo` row that is unset or names another repo, and an unset `Test` row. `repo_facts` also blocks, with the same `BLOCKED:` line, when the target repo's `Merge target branch` is unusable, so the error names the repo and the ticket.
- `Test` is read from rows named `Test` or `Test (...)` only, so a `Test database` row cannot stand in for a missing one. A `Test` cell of bare `none` counts as set, as `setting` reads it.
- Repos are compared case folded, both for the repeat check on the repo rows and for the target's `Repo` row against the board row.
- A `repo:` label that names no row is reported before the two-repos check, so `repo:app` plus `repo:zzz` reports the unknown label.
- `repo-facts` prints an unset `lint` as an empty value after the tab.
