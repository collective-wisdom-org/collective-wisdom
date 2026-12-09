# WISE-523: Scope a Chief of Staff to a Jira board and start children in each ticket's repo

**Status:** Shipped
**Shipped:** in PR #528, with differences: [as-built](../as-built/2026-12-07-wise-523-jira-board-chief-of-staff.md)
**Ticket:** [#523](https://github.com/collective-wisdom-org/collective-wisdom/issues/523)
**Related:** [#522](https://github.com/collective-wisdom-org/collective-wisdom/issues/522) (ticket to repo mapping, shipped), [#524](https://github.com/collective-wisdom-org/collective-wisdom/issues/524) (subtasks, shipped), [#521](https://github.com/collective-wisdom-org/collective-wisdom/issues/521) (v1 Atlassian server, shipped)

## Goal

One Chief of Staff thread runs a Jira board whose tickets land in several repos. For each ticket it starts, it finds the ticket's repo with the WISE-522 lookup and starts the child in that repo's T3 project. The child's brief carries that repo's branch pattern, merge target, test command and invariants. The review, approval and merge steps then read that repo, not the board home. A Chief of Staff with no `Jira repo:` rows behaves exactly as today.

## Today

- A Chief of Staff is bound to one repo: `docs/agents/project.md` and `.agent-team/state.json` in the checkout it runs in (`app_root.root()`, the root checkout because the thread runs there). `PROJECT_MD` overrides the `project.md` path.
- `readiness.md` starts a child with `delegate_task` (`isolation: "worktree"`) and no `target.projectId`, so the worktree is made in the Chief of Staff's own project. `delegate_task` takes an optional `target.projectId`; nothing in the team passes one. The child task template fills `<target>`, `<head>` and the invariants from the board's `project.md`.
- `project_config.py` (WISE-522) has `jira_repos()`, `ticket_repo()`, `rows_at(root)`, `git_at(root)`, `repo_facts(root, owner_repo, key)`, and `repo(rows)` / `target_branch(rows)` / `approval_setting(run)` / `review_after_conflict(run)` that read another repo when given its rows or its `run`. Nothing calls them yet outside the CLI.
- The Chief of Staff's own merge-side scripts read the board's repo: `cos_head_check.py` (`target_branch()`, `review_after_conflict()`, `gh.sh pr view` with `cwd=ROOT`), `cos_approve_pr.py` (`approval_setting()`, `target_branch()`, `merge_pr.ROOT`), `cos_review_check.py` (`merge_pr.ROOT`), `cos_merge_wait.py` (`gh.sh` with `cwd=root()`), `cos_merged_check.py` (`gh.sh pr list` with `cwd=ROOT`), `cos_ready_check.py` (`--repo project_config.repo()`), `cos_brief.py` (module-level `REPO`), `cos_route.py` (`review_after_conflict`), `approval_policy.py auto` (`approval_setting`).
- Child-side scripts (`merge_pr.py`, `review_gate.py`, `wait-for-ci.sh`, `ci_review.py`, `pr_diff_delta.py`, `review_scope.py`, `approval_policy.py check`) run from the child's own worktree and root checkout, so in a child started in repo X they already read X's `project.md`, X's `origin/<target>` and X's GitHub remote.
- The `agent-gantt` mod already labels each row with the repo of its working directory (`repoOf(cwd)` in `mods/agent-gantt/hooks/rows.ts`). The dashboard's ticket rows (`StatusRow` in `agent-team/scripts/dashboard/api.ts`) have no repo field.

## Board mode

- **On** when the board home's `project.md` has `Tracker` `jira` and at least one `Jira repo:` row (`project_config.jira_repos()` returns a non-empty tuple). No new row. The board home is the checkout the Chief of Staff thread runs in; its `project.md` holds the tracker, the Jira rows and the repo list, and its `.agent-team/state.json` holds the state for every repo's tickets.
- **Off** (no repo rows, or another tracker): nothing below runs, no state key changes, and every script reads the board home as today. A repo-only Chief of Staff in a repo that is also on a board keeps working; the two work different tickets.
- The board home may be one of the listed repos or a repo of its own. Its own `Repo`, `Merge target branch` and the rest are used only for tickets with no `repo` in state, which board mode never starts.

## Resolve and start

The readiness check (`readiness.md`) gets one step in board mode, after the container check and `get-ticket` and before step 1 (`set-state` In Progress):

1. `get-ticket` with `labels`, `issuetype` and `parent`; for a subtask, `get-ticket` the parent for its `labels` (`jira.md` § Ticket repo).
2. `t3_project_list` (all pages merged, as `cross-repo.md` does), once per turn.
3. `python3 ~/.collective-wisdom/scripts/cos_board.py resolve <KEY> --next` with `{"ticket": {"key", "labels", "subtask", "parent": {"key", "labels"}}, "projects": [...]}` on stdin (quoted heredoc; ticket text never on a command line).

`cos_board.py resolve` (new, read only):

- Runs `project_config.ticket_repo()`; `this-repo` (board mode off) prints `this-repo <KEY>` and exits 0, and the readiness check goes on as today.
- Finds the T3 project whose `repositoryIdentity` matches the row's `<owner>/<repo>` (case folded, deleted projects skipped), with the same identity helpers `cos_peer.py` uses. No match or two matches block.
- Runs `project_config.repo_facts(<workspaceRoot>, <owner/repo>, <KEY>)`.
- Exit 0 prints `repo <KEY> <name> <owner/repo>`, then one `fact <name> <value>` line each for `root`, `projectId`, `target`, `branch_head`, `test`, `lint`, then a `state:` line holding the JSON for the `repo` key below. With `--next`, a `next:` line saying to fill the child task template from those facts and pass `target.projectId`.
- Exit 1 prints `blocked <KEY>: <reason>` (the `repo:` or `BLOCKED:` line from `project_config`, or `no T3 project for <owner/repo>` / `two T3 projects for <owner/repo>`), with `--next` saying: comment the question on the ticket (naming the row names it could go to), `add-label` `agent-skip`, list it under Needs you as `<KEY>: <title>, no repo: <reason>`, don't start it. This is the same path as a ticket too vague to spec, so the slot goes to the next Todo ticket and the report names it once.
- Exit 2: a bad call or unreadable input, `cos_board: <what>`. The ticket is not started; one Cleanup line.

Then the start (readiness steps 1 to 3) changes only in board mode:

- `delegate_task` also passes `target.projectId` from the `projectId` fact, so the worktree is made in the ticket's repo.
- The child task template's `<target>` and `<head>` come from the `target` and `branch_head` facts, and its `Never` bullets restate § Repo invariants of `<root>/docs/agents/project.md` (the ticket's repo), not the board's. The template gains two lines after `Chief of Staff thread:`:

  ```
  Repo: <owner/repo> (root checkout <root>). Test: <test>. Lint: <lint or none>.
  Board home: <board home root>. Ticket ids, the tracker and the Jira rows come from <board home root>/docs/agents/project.md; prefix only tracker calls with PROJECT_MD=<board home root>/docs/agents/project.md, one command at a time; never export it, so merge_pr.py and the review scripts read this repo. The PR's ticket link is the Jira browse URL (the board's ticket-url), with no Closes line. Everything else comes from this repo's docs/agents/project.md.
  ```

- The `start` op saves the `repo` key. Every later `delegate_task` for the ticket (continuation child, stuck-check restart) passes the same `target.projectId`.

## State

A ticket gains one optional key, written only by the `start` op in board mode:

```json
"repo": {"name": "app", "repo": "acme/app", "root": "/Users/me/code/app", "projectId": "<T3 project id>"}
```

- `cos_state.py` accepts `repo` on `start` (optional) and on `set`, and rejects a value that is not an object with exactly those four string keys, a `repo` that is not `<owner>/<repo>`, or a `root` that is not absolute. `null` is accepted and means the board home.
- A ticket without `repo` (every ticket of a repo-only Chief of Staff, and state written before this change) reads as the board home everywhere. Nothing else in the state file changes.
- `show` prints `[<name>]` after the ticket ID when `repo` is set.
- State rebuild (`startup.md` § State rebuild) re-runs `cos_board.py resolve` for each rebuilt ticket in board mode and saves `repo` with the rebuilt entry; a ticket that no longer resolves is rebuilt `blocked` with the reason as `note`.

## The ticket's repo in the Chief of Staff's scripts

`project_config.py` gets one helper:

- `ticket_scope(entry)`: for a state ticket entry, `(rows, run, root)`. With a `repo` key: `rows_at(entry["repo"]["root"])`, `git_at(root)`, `Path(root)`. Without one: `(None, _git, root())`, so every reader behaves exactly as today. The rows and `run` are used only for the repo-scoped readers (`repo`, `target_branch`, `branch_heads`, `approval_setting`, `review_after_conflict`); ticket ids, prefixes, the tracker and the Jira rows always read the board home.

Each script below, once it has loaded the ticket's entry from state, takes `rows, run, root = project_config.ticket_scope(entry)` and uses them instead of the board home for its repo facts and as the `cwd` of its `gh.sh` and git calls (or `--repo <owner/repo>` where it already passes one):

| Script | What reads the ticket's repo |
|---|---|
| `cos_head_check.py` | `target_branch(rows)`, `review_after_conflict(run)`, `gh.sh pr view` in `root` |
| `cos_approve_pr.py` | `approval_setting(run)` (No Hands keeps the board home's), `target_branch(rows)`, its `gh.sh` and git calls in `root`, `codeowners` as for `cos_review_check.py` |
| `cos_review_check.py` | its `gh.sh` calls in `root`; `merge_pr.codeowners` reads `.github/CODEOWNERS` from `root` at the ticket repo's `origin/<target>` (it gains optional `root` and `rows` arguments) |
| `cos_merge_wait.py` | `gh.sh pr view` in `root` |
| `cos_merged_check.py` | one `gh.sh pr list --state merged` per distinct `root` among the tickets it checks |
| `cos_ready_check.py` | `--repo repo(rows)` per ticket |
| `cos_brief.py` | `repo(rows)` and `target_branch(rows)` for the ticket instead of the module-level `REPO` |
| `cos_route.py` | `review_after_conflict(run)` |
| `cos_worktree_check.py` | `--root` defaults to the ticket's `root`; the branch check takes heads from `branch_heads(rows)` and prefixes from the board home |
| `approval_policy.py auto` | `approval_setting(run)` for the ticket's repo |

The merge itself already runs in the ticket's repo: the child runs `merge_pr.py` from its own root checkout, which merges, deletes the branch, fast-forwards that root checkout and publishes that repo's release notes (when its `Publish release notes` is not `off`). This holds only while `PROJECT_MD` is unset when `merge_pr.py` runs, which is why the brief says to prefix tracker calls and never export it.

`cos_rotation_check.py` keeps reading the board home: it checks the Chief of Staff's own checkout, not a ticket's.

## PRs, branches and the Jira ticket

- **Branch:** `<head><key lower>-<N>-<slug>`, `<head>` from the ticket repo's `Branch pattern`, the key the board's (`feat/def-12-add-login`). The child gets the whole name on its `Branch:` line.
- **PR:** the title carries the key (`feat: add login (DEF-12)`); the body links the Jira ticket's browse URL (the board adapter's `ticket-url`, `jira.md`) and has no `Closes #N`. Today `open-pr` picks the link from the `Tracker` row of the repo it runs in, so the `Board home:` line tells the child to use the board's tracker for it.
- **Ticket moves:** In Review on PR open and Done on merge use the board's tracker, through the `Board home:` line of the task: the child runs `project_config.py jira-map` with `PROJECT_MD=<board home>/docs/agents/project.md` and moves the Jira ticket with the board's adapter. The ticket repo's own `Tracker` row is ignored for a board ticket (WISE-522), so a GitHub-tracked repo can take board tickets without its own tracker being touched.
- `ship-loop` § Repo invariants gets one bullet: a task with a `Board home:` line reads ticket ids, the tracker (ticket moves, the PR's ticket link) and the Jira rows from that `project.md`, prefixing only those calls with `PROJECT_MD`, and everything else from this repo's. `open-pr` § the ticket link and `merge-pr`'s Done step point to that bullet.

## Lanes, ranking and slot fill

- Slot fill, Todo order and the Backlog pick run across the board's tickets: `list-tickets` already spans every key in `Jira project key`, and nothing here filters by repo.
- No limit per repo. The spec and build lanes and the overall cap count across the board. The merge lane stays 1 across the board, so two repos never merge in the same turn: more conservative than needed, never less.

## Dashboard and gantt

- `api.ts` `StatusRow` gains `repo?: string` (the state ticket's `repo.name`), set only when the ticket has `repo`. The PR link uses the ticket's `repo.repo` for its URL instead of the board home's `Repo`.
- `page/app.js` shows the repo name as a small tag on the card, beside the ticket ID, when `repo` is set. No tag otherwise.
- The gantt rows already carry the repo (`repoOf(cwd)`); nothing changes there.

## Tests

Table-driven, one per rule, in `agent-team/scripts/`:

- `test_cos_board.py`: a two-repo fixture (board home `PROJECT_MD` with rows `app` and `api`, two target roots with different `Merge target branch`, `Branch pattern` and `Test`, and a T3 project list). Rows: a ticket labelled for each repo gives that repo's root, project id, target, branch head and test; no label and no default, an unknown label, a repo with no T3 project, two T3 projects for one repo, and a target repo with no `Test` row each exit 1 with a `blocked` line; no repo rows prints `this-repo`.
- `test_project_config.py`: `ticket_scope` with and without `repo` (without: `rows` is None and `root` is the board home).
- Per-repo resolution through the merge scripts, one table: for a state with one ticket in each repo, `cos_head_check`, `cos_approve_pr` and `cos_merged_check` call `gh.sh` with the ticket's `root` as `cwd` and read the ticket repo's merge target; a ticket with no `repo` uses the board home (the repo-only case unchanged).
- `test_cos_state.py`: `start` with a valid `repo` saves it, a bad shape is rejected, and a start without `repo` writes the same entry as before.
- `dashboard/api.test.ts`: a ticket with `repo` gets `repo` and the ticket repo's PR URL; one without gets neither.
- No tests for prose (the template, `readiness.md`, `ship-loop`).

## Change

1. `agent-team/scripts/cos_board.py` (new) and `test_cos_board.py`, as above.
2. `agent-team/scripts/project_config.py`: `ticket_scope(entry)`.
3. The ten scripts in the table above, and their tests in one table.
4. `agent-team/scripts/cos_state.py`: the `repo` key (`start`, `set`, `show`, docstring example).
5. `agent-team/scripts/dashboard/api.ts`, `page/app.js` and their tests.
6. Prose: `open-pr/SKILL.md` and `merge-pr/SKILL.md` (one pointer each to the ship-loop bullet), `chief-of-staff/readiness.md` (the resolve step, the template lines, `target.projectId`), `state-keys.md` (`repo`), `continuation.md` and `stuck.md` (pass the same `target.projectId`), `startup.md` § State rebuild (re-resolve), `ship-loop/SKILL.md` § Repo invariants (the `Board home:` bullet), `trackers/jira.md` § Ticket repo (replace the "Not here" line with a pointer to the board mode in `chief-of-staff/readiness.md`), `templates/project.md` (one sentence: a board's Chief of Staff starts each child in its ticket's repo).

## Leaves out

- A limit per repo, or a merge lane per repo.
- The dashboard reading gantt data from other repos' root checkouts (each child writes its gantt data under its own repo's `.agent-team/gantt/`), so the dashboard's per-ticket timeline shows only sessions in the board home. The card's repo tag and the gantt mod's own repo column still show the repo.
- No Hands for board tickets: `approval_policy.py check no-hands` in a child reads the state of the child's root checkout, which in another repo has no run, so the child stops with `BLOCKED:` instead of building. Safe; wiring it is a follow-up.
- Trimming the board home's `project.md` to the Jira rows and the repo list; it stays a full `project.md`.
- `setup_repo.py` writing repo rows, and the GitHub and Linear trackers.
- Cross-repo requests (`cos_peer.py`) between boards and repo-only Chief of Staff threads: unchanged.

## Calls I made

- **Board mode is the presence of `Jira repo:` rows**, not a new row. WISE-522 already made no rows mean "this repo"; a second switch could disagree with the rows.
- **The ticket's repo decides the approval risk tolerance**, read as committed on that repo's `origin/<target>`, as the ticket's Scope says. A repo with `strict` stays strict even on a `permissive` board. No Hands stays a board-level run setting.
- **The child reaches the board's tracker through `PROJECT_MD`**, the env var `project_config.py` already honours, prefixed on the tracker calls only and never exported (an exported one would make `merge_pr.py` read the board's merge target). No new file is written into the ticket's repo, and its own `project.md` is untouched.
- **A ticket that cannot be resolved takes the "too vague" path** (comment, `agent-skip`, Needs you once). Without the label, every tick would re-read it and re-report it. The user removes `agent-skip` after fixing the label.
- **The merge lane stays 1 across the board.** A lane per repo is possible (merges in different repos can't conflict) but adds a new limit; the ticket says add one only if needed.
- **`repo` in state carries the T3 project id and root**, so a continuation or restart starts in the same project without another `t3_project_list` read, and the scripts need no T3 access.
- **One helper (`ticket_scope`) feeds ten scripts** instead of each reading the state's `repo` its own way; without `repo` it returns the board home, which is what keeps a repo-only Chief of Staff's behaviour byte-for-byte the same.
- **The dashboard's cross-repo gantt is left out.** The card tag and the gantt mod already show the repo, which is what the ticket asks; merging other repos' gantt files is a separate read path.
