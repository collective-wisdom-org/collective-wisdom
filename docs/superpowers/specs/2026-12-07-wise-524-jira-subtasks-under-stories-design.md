# WISE-524: Jira subtasks under stories, and a parent story treated like an epic

**Status:** Shipped
**Ticket:** [#524](https://github.com/collective-wisdom-org/collective-wisdom/issues/524)
**Shipped:** in PR #525, with differences: [as-built](../as-built/2026-12-07-wise-524-jira-subtasks-under-stories.md)

## Goal

On Jira, the team can file a ticket as a Subtask under a Story, never tries to turn an existing ticket into a Subtask, and treats a Story with subtasks the way it treats an epic: a container that is not ranked, started or counted, while each subtask is one ticket, one branch and one PR. A Story with no subtasks stays an ordinary ticket. When a story's last subtask is done, the Chief of Staff names the story in its report and leaves its state to the user.

## Today

- `jira.md` § Conventions **Parent** knows one parent kind (the Epic or `parent` field, set with `edit`), and `set-parent` sets it to "the epic's key". `create-ticket` says "an issue type" without saying which, and nothing says how to create a Subtask (the Subtask type needs `parent` set at creation).
- Jira refuses to change an existing Task into a Subtask through the API or the Atlassian MCP (seen once in a session, per the ticket); Task to Story works. Nothing in the adapter warns about this.
- `write-ticket` § Placement finds epics by the `Epic:` title text and calls `set-parent`. It has no Jira hierarchy rule.
- The ranking already drops any ticket that is the parent of another (`cos_rank.py count`, `project-manager` § Backlog ranking steps 2 and 4: `list-children` limit 1). The rule is tracker-neutral, so on paper a story with subtasks is already dropped and its subtasks kept. Nothing in the docs says so.
- **But on Jira the scripts drop every ticket.** `pm_hygiene.ticket_id` (used by `ticket_list`, which `cos_rank.py`, `cos_todo.py` and `pm_hygiene.py fill` read through) takes the ticket id from `id`, or from a GitHub `number`. `mcp-atlassian`'s `jira_search` returns `{"id": "10002", "key": "DEF-2", ...}` (`JiraIssue.to_simplified_dict` at `29518e3` always returns `id` and `key`), so `id` is Jira's numeric id, fails the id pattern, and the ticket is dropped. Rovo's `searchJiraIssuesUsingJql` returns the REST shape, where `labels` and `parent` sit under `fields`. `cos_rank.parent_id` reads a parent object's `id` before its `key`, and `mcp-atlassian` passes `parent` through as the raw Jira object (`{"id": "10001", "key": "DEF-1", "fields": {...}}`), so even a kept subtask would point at `10001`, not `DEF-1`.
- `chief-of-staff/readiness.md` § Readiness check starts any Todo ticket it is given; a Story with subtasks that the user moves to Todo would get a child.
- Nothing reports a story whose subtasks are all done.

## Rules

- **Hierarchy (Jira).** An epic is the parent of stories (and tasks and bugs). A story is the parent of subtasks. A subtask never gets an epic: its parent is its story.
- **Container.** A ticket with at least one sub-ticket (`list-children` limit 1 finds one, in any state) is a container. This is the epic rule the team already has; on Jira it now names stories too. A container is not ranked, not started and not counted in the Backlog. Each subtask is an ordinary ticket: ranked, started, one branch and one PR.
- **Story state.** The team never moves a container story. When its last open subtask reaches Done or Canceled, the hygiene pass reports it once under Cleanup, and the user moves it.
- **No type change to Subtask.** No step edits an issue's type to Subtask. A ticket that should sit under a story is created new as a Subtask; an existing one is reported, with the manual way out: a bulk Move in the Jira UI.

## Change

1. `agent-team/scripts/pm_hygiene.py`:
   - `ticket_id(t)`: take `key` first when it matches the id pattern, then `id`, then a GitHub `number`. A Linear ticket has no `key`; a GitHub one has neither.
   - `labels_of(t)`: when `labels` is missing, read `t["fields"]["labels"]` (the Rovo REST shape). Jira labels are plain strings, which `name_of` already reads.
2. `agent-team/scripts/cos_rank.py` `parent_id(t)`: read `parent` or `parentId`, else `fields.parent`; from a parent object take `key`, then `id`, then `number`. Docstring line: a `parent` object may carry `key` (Jira).
3. `agent-team/docs/agents/trackers/jira.md`:
   - § Conventions **Parent**: the hierarchy rule above. Epic children use the `parent` field set with `edit`. A subtask's `parent` is set at creation and is its story. Never edit `issuetype` to Subtask: Jira refuses it from the API and the MCP; create a new Subtask, or tell the user to move the ticket in the Jira UI (bulk Move).
   - § Conventions new **Containers** line: a story with subtasks is a container like an epic (Rules above); subtasks are ordinary tickets. Point to `project-manager` § Hygiene pass for the done-story report.
   - § `list-tickets`: never filter on `issuetype`; `project in (...)` returns subtasks with the rest, so subtasks are listed, ranked and counted like any ticket. Add `parent` to the fields when relations matter. Subtasks use the project's mapped statuses; a Subtask workflow with other status names is not listed (like a Blocked status).
   - § `create-ticket`: issue type is the project's Story (or Task) type by default, Epic for an `Epic:` ticket, and the project's Subtask type (from `field meta`, the type with `subtask: true`) for a child of a story, with `parent` set to the story's key in the same `create` call. Only a story (a non-epic, non-subtask type) can be a Subtask's parent.
   - § `set-parent`: only to an epic. Placing a ticket under a story is not `set-parent`: see **Parent**.
   - § `list-children`: `parent = KEY` returns an epic's children and a story's subtasks alike.
   - § `get-ticket`: add `issuetype` to the fields when the type matters (placement, the done-story check).
4. `agent-team/docs/agents/trackers/jira-reference.md` § Assumptions to check, three open lines: `parent = STORY` returns the story's subtasks; `create` with the Subtask type and `parent` makes a subtask; subtasks use the project's mapped statuses.
5. `agent-team/.claude/skills/write-ticket/SKILL.md` § Placement, one Jira bullet: an epic is the parent of stories, a story the parent of subtasks, a subtask never gets an epic. A new ticket that belongs under a story is created as a Subtask with that parent (`jira.md` § `create-ticket`). An existing ticket that belongs under a story is not converted: report it with the bulk Move as the way out.
6. `agent-team/.claude/skills/project-manager/SKILL.md`:
   - § Backlog ranking step 2: "epics" becomes "containers (an epic, or on Jira a story with subtasks: a ticket that is the `parent` of another in the list)". Step 4 says the same of `list-children`.
   - § Hygiene pass, new step after step 3 (Jira only): **Done stories.** The change check asks for `parent` too. For each ticket it returned in Done or Canceled with a parent: `get-ticket` the parent (fields `id, title, state, issuetype`, once per parent per pass). Skip an Epic, a parent in Done or Canceled, and one in `pm.needsReported`. Otherwise `list-children` the parent (fields `id, state`); when every child is Done or Canceled, report `<KEY>: <title>, every subtask is done; move the story when you're ready` and add the key to `pm.needsReported`. Step 3 already drops it from `needsReported` once the story is Done or Canceled.
   - § Guardrails: the done-story line is a report, never a move.
7. `agent-team/.claude/skills/chief-of-staff/readiness.md` § Readiness check: on Jira, `list-children` limit 1 on the ticket first; a container is not started: `add-label` `agent-skip` and list it under Needs you as `<KEY>: <title>, has subtasks; move its subtasks to Todo instead`. This catches a story the user moves to Todo; the Backlog pick never offers one.
8. `agent-team/.claude/skills/project-manager/reference.md` § State example, `needsReported` row: also the done stories the hygiene child reported.

## Tests

`agent-team/scripts/test_cos_rank_count.py`, one table on the Jira shapes (sized to `AGENTS.md` § Testing):

- `mcp-atlassian` shape: story `DEF-1` (`{"id": "10001", "key": "DEF-1", "labels": []}`), its subtasks `DEF-2` and `DEF-3` with `parent` `{"id": "10001", "key": "DEF-1", "fields": {...}}`, and story `DEF-4` with no subtasks. First pass prints `children DEF-2`, `children DEF-3`, `children DEF-4` and not `DEF-1`.
- Rovo shape: the same tickets with `labels` and `parent` under `fields`; same output; an `agent-skip` label under `fields` drops its ticket.
- Second pass: `DEF-4` with `list-children` empty gives `backlog-count: 1`; a story whose subtasks are not in the list but whose `list-children` returns one counts as a container (`backlog-count: 0` when it is the only one left).

Each case fails on today's code (every Jira ticket is dropped, so today prints `backlog-count: 0`).

## Proof

- `python3 -I -m pytest -q agent-team/scripts` passes.
- `shellcheck install.sh tag-release.sh agent-team/scripts/*.sh` passes (no shell change expected).
- `grep -rn -i "issuetype" agent-team` shows no step that edits `issuetype` to Subtask; the only `issuetype` writes are a `create` field.

## Leaves out

- Moving existing stories or tasks into subtasks (a manual Jira bulk Move).
- Mapping tickets to repos, and the board-scoped Chief of Staff (#523).
- Jira Server or Data Center epic links (`"Epic Link" = KEY`); the adapter keeps `parent = KEY` and the existing `jira_link_to_epic` note.
- Moving a story's state when its subtasks start or finish.
- Changing GitHub or Linear behaviour: their parents are epics already, and the script changes only add readers for Jira's `key` and `fields`.
- Running any of this against a live Jira site: no site or Atlassian MCP is reachable from this build, so the new behaviour is checked against the shapes in source and recorded as open lines in `jira-reference.md`.

## Calls I made

- **The ranking scripts get a real fix, not only a test.** The ticket asks for a test that a story with subtasks is skipped and its subtasks are not. On today's code that test can only pass vacuously, because `pm_hygiene.ticket_id` drops every Jira ticket (numeric `id`, readable `key`), so I read `key` and `fields`. This also fixes `cos_todo.py` and `pm_hygiene.py fill` on Jira, which read through the same `ticket_list`.
- **The container rule stays tracker-neutral.** "A ticket with a sub-ticket is a container" is already how epics are found everywhere, so a Jira story with subtasks is covered without a type check in the scripts. No script reads `issuetype`.
- **The Todo guard is Jira only.** A container in Todo is labelled `agent-skip` and listed under Needs you, the readiness check's existing failure path, rather than started. GitHub and Linear Todo starts stay as they are (one fewer read per start); the ticket names only Jira.
- **The done-story report runs in the daily hygiene pass,** not at merge time. It reads only tickets the change check already found, reuses `pm.needsReported` so it reports once, and keeps merge-pr and the Chief of Staff's tick untouched. The cost: up to a day's delay before the user hears about it.
- **Done and Canceled both count as finished subtasks** for the done-story report. A story whose subtasks were all canceled is still the user's to close.
- **A container is any parent, in any child state.** A story whose subtasks are all done stays a container, like an epic whose children are done, so the team never picks it up after the work is finished.
- **Existing tickets are reported, never recreated.** `write-ticket` does not file a new Subtask copy of an existing ticket (that would leave a duplicate); it reports the bulk Move instead.
- **`set-parent` on Jira is epic-only.** Jira lets a subtask's parent be set only at creation, so placing under a story is a create-time choice.
