# As-built: Scope a Chief of Staff to a Jira board and start children in each ticket's repo

**Shipped:** in PR #528
**Ticket:** WISE-523
**Spec:** [2026-12-07-wise-523-jira-board-chief-of-staff-design.md](../specs/2026-12-07-wise-523-jira-board-chief-of-staff-design.md)

## Differs from the spec

- `cos_brief.py` (`spec`, `pr`) and `cos_review_check.py --route` read no state, so they gained an optional `--ticket ID [--file STATE]`. The prose in `approvals.md` and `startup.md` and the `MERGE READY` text in `cos_child_read.py` pass `--ticket <PREFIX>-N`; `cos_restart.py` passes its ticket to the PR brief. These calls are not in the spec's table.
- Code review added the ticket's repo to more readers than the spec's table: `cos_handoff.py` (PR repo, branch heads, review mode), `cos_child_read.py` (the `BUILD READY` branch check, with an optional `--file STATE`), `cos_review_check.py` (`Require teammate approval`), and `Review mode` in `cos_brief.py`, `cos_ready_check.py` and `cos_restart.py` (`project_config.review_mode(rows)`).
- In `ci` review mode, `ci_review.py` (`setup`, `fetch`, `read`) takes the ticket's rows, so the mode, bot login and PR threads come from the ticket's repo. `project_config.ci_bot(rows)` takes rows too.
- `merge_pr.py` also gained `cwd=None` on its `run()` helper, beside the `codeowners(run, root, rows)` change the spec names. Both default to today's behaviour.
- `cos_review_check.py` reads one CODEOWNERS identity per distinct repo root, since owners differ by repo.
- `cos_brief.py` still reads the migrations directory and `flag:` words from the board home; `project_config.migrations_dir()` takes no rows.
- `blocked <KEY>: <reason>` drops the `repo: ` or `BLOCKED: ` tag, because the line names the key. A `project_config` error that is neither (a bad row name) exits 2 as `cos_board: ...`. `cos_board.py` also exits 2 when `<KEY>` or the ticket key is malformed, labels are not strings, or the matched T3 project has no id or no absolute `workspaceRoot`, or its root or id has control characters, repeated spaces or over 300 characters.
- `cos_board.py resolve --next` prints `go on with the readiness check as today` for `this-repo`, which the spec left unsaid.
- The `repo` state value needs four non-empty strings; `name` must match the Jira repo row-name pattern.
- The dashboard builds the PR and spec links from the board Repo's host with the ticket's `<owner>/<repo>`, and a `repo` that is not an object with a name and `<owner>/<repo>` is ignored. The Done list and the open-PR search read only the board home repo, so a card's PR link found by branch is also searched there only. A ticket in another repo shows no spec or PR text in Details and no CI bars.
- `cos_board.py` is mode 644, like `cos_peer.py`.
- The spec's Leaves out says a child in another repo stops with `BLOCKED:`. As shipped, the Chief of Staff also never applies No Hands to a ticket in another repo: `approval_policy.py auto` and `cos_approve_pr.py --auto` use that repo's tolerance and the approval path (`project_config.other_checkout`).
