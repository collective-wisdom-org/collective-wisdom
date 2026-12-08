# WISE-522: Map a Jira ticket to its repo and read that repo's own project config

**Status:** Shipped
**Shipped:** in PR #527, with differences: [as-built](../as-built/2026-12-07-wise-522-jira-ticket-repo-mapping.md)
**Ticket:** [#522](https://github.com/collective-wisdom-org/collective-wisdom/issues/522)
**Related:** [#523](https://github.com/collective-wisdom-org/collective-wisdom/issues/523) (board-scoped Chief of Staff), [#524](https://github.com/collective-wisdom-org/collective-wisdom/issues/524) (subtasks, story as container)

## Goal

A Jira ticket can name the repo its work lands in, and the team can read that repo's own facts (Repo, merge target, branch head, test and lint commands, approval risk tolerance) from that repo's root checkout instead of the board's. A story can be made of subtasks that each land in a different repo, so the lookup works per ticket, and a subtask is a ticket. A `project.md` with no repo list reads and behaves exactly as today.

## Today

- `docs/agents/project.md` of the root checkout is the whole world. `project_config.py` reads it through `app_root.root()` (or `PROJECT_MD`). Some readers take `rows=` (`value`, `setting`, `branch_heads`, `jira_keys`, `jira_status`); `target_branch()` and `repo()` do not. The committed-config readers (`approval_setting`, `no_hands_setting`, `review_after_conflict`) take a `run` callable whose default, `_git`, runs git in `root()`.
- `jira_keys()` and `jira_map()` (WISE-503) let one repo list several Jira projects. Nothing says which repo a Jira ticket's work lands in.
- Cross-repo work is one Chief of Staff per repo: `cos_peer.py find` matches a repo against `t3_project_list` by title, repo name or `owner/name` (`repositoryIdentity`), and reads that project's `workspaceRoot`.

## Config shape (the board's `project.md`)

Rows in § Identity, after the Jira rows:

```
| Jira repo: app | `acme/app` |
| Jira repo: api | `acme/api` |
| Jira default repo (a name from the Jira repo rows, or none) | `app` |
```

- **Repo rows.** `Jira repo: <name>`, one per repo. `<name>` is `[a-z0-9][a-z0-9._-]*`; the value is `<owner>/<repo>`. Names must differ and repos must differ, so a label can never match two rows; a repeat is a config error.
- **Default.** `Jira default repo` names one of the rows. Missing, `none` or unset means no default. A default that names no row is a config error.
- **Label.** A ticket picks a row with the Jira label `repo:<name>`. The `repo:` part and the name are matched case folded (Jira labels keep the case they were typed with).
- **T3 project.** Not a column. The row's `<owner>/<repo>` is matched against `t3_project_list`'s `repositoryIdentity`, as `cos_peer.py find` already does, and that project's `workspaceRoot` is the repo's root checkout. Finding the root and starting children there is WISE-523.
- **No repo rows** (every repo today): every ticket belongs to this repo and nothing below runs. The rows are read only when `Tracker` is `jira`.

## Resolve order

For one ticket, stop at the first step that answers:

1. The ticket's own `repo:<name>` label. A subtask's own label always wins over its story's; a different repo on the story is not a conflict.
2. A subtask only: the `repo:<name>` label on its parent story. One level; an epic's label is never read, and a story's parent is never read.
3. The `Jira default repo` row.
4. Nothing: the ticket is blocked.

A ticket is blocked, never guessed, when no step answers; when a `repo:` label names no row; when the ticket carries `repo:` labels naming two repos; and, at step 2, when the story carries two. Two labels naming the same repo (`repo:app`, `repo:App`) are one answer. A blocked ticket is not started, and the Chief of Staff's report asks the user a question naming the ticket and the repos it could go to (the row names).

A story with subtasks stays a container (WISE-524): it is not resolved and not started. A story with no subtasks is an ordinary ticket and resolves by steps 1, 3 and 4.

## The target repo's own config

Once a ticket has a repo, the work reads that repo's `docs/agents/project.md` at its root checkout, never the board's, for: `Repo`, `Merge target branch`, `Branch pattern`, `Test`, `Lint`, `Approval risk tolerance` (as committed on that repo's `origin/<target>`, the way `approval_setting` reads it today) and § Repo invariants (prose, read by the agent). Ticket ids, the tracker and the Jira rows always come from the board; the target repo's `Tracker`, prefix and Jira rows are ignored for a board ticket.

The ticket stops with `BLOCKED:` and a line naming the repo and the ticket key when the target repo's `project.md` is missing or unreadable, its `Repo` row is unset or names another repo than the board row, or its `Test` row is unset (`TODO(...)` or empty). Other rows keep their documented defaults (`Merge target branch` unset is `main`, an unset `Branch pattern` is `feat/`, an unset `Approval risk tolerance` is `strict`).

## Change

1. `agent-team/scripts/project_config.py`:
   - `jira_repos(rows=None)`: `((name, owner_repo), ...)` from the `Jira repo:` rows in row order, and the default name or None, as `(repos, default)`. `((), None)` when the tracker is not `jira` or there are no repo rows. SystemExit (`project.md: ...`) on a bad name, a bad `<owner>/<repo>`, a repeated name or repo, or a default naming no row.
   - `ticket_repo(ticket, rows=None)`: `ticket` is a dict `{"key", "labels", "subtask", "parent": {"key", "labels"}}` (the parent read only when `subtask` is true). Returns `(name, owner_repo)`, or `None` when there are no repo rows (this repo, as today). Every blocked case of § Resolve order raises SystemExit with a `repo: <KEY> ...` line naming the ticket, and for no answer, an unknown label or two repos, the row names it could go to.
   - `rows_at(root)`: the rows of `<root>/docs/agents/project.md`; SystemExit when it is missing or unreadable.
   - `git_at(root)`: a `run` callable like `_git` that runs in `root`, so `approval_setting(git_at(root))` reads that repo's committed config.
   - `target_branch(rows=None)` and `repo(rows=None)` take rows like the other readers.
   - `repo_facts(root, owner_repo, key, run=None)`: `{"repo", "target", "branch_head", "test", "lint", "approval"}` from `rows_at(root)` and `approval_setting(run or git_at(root))`. SystemExit naming the repo and the key for each blocked case of § The target repo's own config. `lint` is the cell as `setting` reads it (`none` or a command), or None.
   - CLI: `project_config.py ticket-repo` reads the ticket JSON on stdin (ticket text never passes through the shell) and prints `<name><TAB><owner/repo>`, or `this-repo` when there are no repo rows; exit 2 with the `repo:` or `project.md:` line when blocked. `project_config.py repo-facts <root> <owner/repo> <KEY>` prints one `key<TAB>value` line per fact; exit 2 with the blocking line.
2. `agent-team/scripts/test_project_config.py`, table-driven:
   - Standalone ticket: label match, default, no label with no default, unknown label, two labels naming two repos, two labels naming one repo, no repo rows.
   - Subtasks, one fixture story labelled `repo:a`: subtask with no label → a; labelled `repo:b` → b; labelled `repo:a` → a; story unlabelled → default row, and with no default row an error; subtask with two repo labels → error; story with two repo labels and none on the subtask → error; a non-subtask's parent label is never read.
   - Config errors for `jira_repos` (repeat name, repeat repo, bad default) in the same table as the standalone cases.
   - Per-repo facts: a board `PROJECT_MD` and a target root with different `Merge target branch`, `Branch pattern` and `Test`; `repo_facts` gives the target's, and the missing file, `Test` as TODO and a `Repo` mismatch block.
3. `agent-team/docs/agents/trackers/jira.md`: § `project.md` rows gets the repo rows; a new § Ticket repo gives the label, the resolve order, the blocked cases, the subtask rule (read the parent's `labels` with `get-ticket`, and `issuetype.subtask` for the `subtask` flag), the story-as-container line pointing to WISE-524, the two CLI calls, and which facts come from the target repo.
4. `agent-team/templates/project.md`: in § Choosing a tracker, under `jira`, a short paragraph on a board config: the repo rows, the default row, the label, and that per-repo facts come from each repo's own `project.md` (pointer to `jira.md` § Ticket repo).

## Leaves out

- Running children in another repo, finding its root from `t3_project_list`, and trimming the board's `project.md` to the Jira rows and the repo list (WISE-523).
- Creating subtasks, and holding a story with subtasks as a container (WISE-524). This ticket only says how a subtask gets its repo.
- A repo list for the GitHub or Linear trackers.
- `setup_repo.py` writing repo rows.

## Calls I made

- **No repo rows means this repo, not blocked.** The ticket's step 4 blocks a ticket with no answer; applied to a board with no repo list it would block every Jira repo running today. The order runs only when at least one `Jira repo:` row exists.
- **The T3 project is not a column.** The row holds only `<owner>/<repo>`; the T3 project is the one whose `repositoryIdentity` matches, as `cos_peer.py find` does. A second token in a cell would break the first-backticked-token rule, and a name that can drift from the repo is one more thing to get wrong.
- **One row per repo as `Jira repo: <name>` rows, plus a `Jira default repo` row**, instead of a separate table with a default column, so the existing `| Key | Value |` parser reads them unchanged.
- **Names and repos must be unique**, so "a label matches more than one row" cannot happen; a repeat is a config error at read time.
- **Labels match case folded**, and two labels naming the same repo are one answer, not a conflict.
- **The subtask flag comes from the caller** (`issuetype.subtask`), and the parent is ignored for a non-subtask, so a story never inherits from its epic even if the caller passes the epic as parent.
- **Required target facts are `Repo` and `Test` only.** A `Repo` row that names a different repo than the board row also blocks, so a wrong `workspaceRoot` can't send work to the wrong repo. Other rows keep their documented defaults, so a repo with `Lint` as `TODO` still runs, as it does today.
- **The target repo's `Tracker`, prefix and Jira rows are ignored for a board ticket.** The key and its states belong to the board.
- **Approval risk tolerance comes from the target repo**, read as committed on its `origin/<target>`, as the ticket lists it. Which tolerance wins when the board and the repo differ is WISE-523's to wire; this ticket only reads the repo's.
- **Ticket data goes in on stdin as JSON**, never as command arguments.
