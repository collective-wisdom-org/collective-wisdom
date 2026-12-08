# Jira adapter

**Partly tested.** Two runs on Jira Cloud: `mcp-atlassian` (2026-11-30, [#504](https://github.com/collective-wisdom-org/collective-wisdom/issues/504)) and the Atlassian v1 MCP server (`https://mcp.atlassian.com/v1/mcp`, team-managed project DU, 2026-12-07, tickets DU-245, DU-246 and DU-247, [#521](https://github.com/collective-wisdom-org/collective-wisdom/issues/521)). `jira-reference.md` § Assumptions to check lists what they proved and what is open. The Rovo (v2) tool names come from Atlassian's published page (`https://support.atlassian.com/atlassian-rovo-mcp-server/docs/supported-tools/`, checked 2026-11-03) and have never been run. #504 did not name the server; `mcp-atlassian` is inferred because the tool names match that project's source exactly. The `mcp-atlassian` argument shapes come from its source (`sooperset/mcp-atlassian`, commit `29518e3`); if your server lists different names or shapes, adjust. Do not advertise Jira as fully supported until the open checklist lines are done.

How each operation in [README.md](README.md) runs on Jira, through one of three servers, whichever is connected: the Atlassian v1 MCP (`https://mcp.atlassian.com/v1/mcp`), the Atlassian Rovo MCP (v2) or `mcp-atlassian`. v1 is deprecated and stops working on 2027-03-01; v2 is the move (§ Server notices). `<TEAM>` is the Jira projects named by `Jira project key` in `project.md`.

## Tools

Each operation names the call, then its tool on each server. An operation section below lists `RovoTool` / `mcp_atlassian_tool`, and adds `v1 v1Tool` only where the v1 name differs from the Rovo one.

| Call | Rovo | `mcp-atlassian` | v1 |
|---|---|---|---|
| search | `searchJiraIssuesUsingJql` | `jira_search` | `searchJiraIssuesUsingJql` |
| get | `getJiraIssue` | `jira_get_issue` | `getJiraIssue` |
| comments | `listJiraIssueComments` | `jira_get_issue` with `include=comments` and `comment_limit` (comments come inline) | `getJiraIssue` with `comment` in `fields` (comments come inline; v1 has no comments tool) |
| field meta | `getJiraIssueTypeMetaWithFields` | `jira_get_project_issue_types`, then `jira_get_create_fields` (`project_key`, `issue_type_id`); `jira_search_fields` only to find a custom field | `getJiraProjectIssueTypesMetadata`, then `getJiraIssueTypeMetaWithFields` (`projectIdOrKey`, `issueTypeId`; `requiredFieldsOnly` false lists all fields) |
| create | `createJiraIssue` | `jira_create_issue` | `createJiraIssue` |
| edit | `editJiraIssue` | `jira_update_issue` (`fields` JSON) | `editJiraIssue` (`fields`) |
| transitions | `listJiraIssueTransitions` | `jira_get_transitions` | `getTransitionsForJiraIssue` |
| transition | `transitionJiraIssue` | `jira_transition_issue` | `transitionJiraIssue` |
| comment | `addOrEditJiraIssueComment` | `jira_add_comment` | `addCommentToJiraIssue` |
| link types | `listJiraIssueLinkTypes` | `jira_get_link_types` | `getIssueLinkTypes` |
| link | `createJiraIssueLink` | `jira_create_issue_link` (`link_type`, `inward_issue_key`, `outward_issue_key`) | `createIssueLink` (`type`, `inwardIssue`, `outwardIssue`) |

Rovo v2 lists only its "Primary" tools by default; the rest go through `discover` and `executeRead` / `executeWrite`. Not Primary: `listJiraIssueTransitions`, `listJiraIssueLinkTypes`, `createJiraIssueLink`, `listJiraIssueComments`, `getJiraIssueTypeMetaWithFields`.

v1 lists every tool directly: it has no `discover`, `executeRead` or `executeWrite`. Every v1 call takes `cloudId`, a UUID or a site URL. The run used the UUID from `getAccessibleAtlassianResources`; the site URL as `cloudId` was not tried. Use the `cloudId` of the resource from `getAccessibleAtlassianResources` whose URL equals the `Jira site` row; if none or several match, stop and report.

**Deferred tools.** A host may defer MCP tools, writes most often, so a tool missing from the first list may still exist. Before concluding a write is impossible, search for it by exact name on the configured Atlassian server only, in its `mcp__<server>__` form (for example `mcp__<server>__jira_transition_issue`). On v1 in Claude Code the tools arrive deferred, and `select:mcp__atlassian__<tool>` loaded them by exact name, several names in one call (run 2026-12-07). Never accept a same-named tool from another server. Still missing after that search: `mcp-atlassian` may run with `READ_ONLY_MODE` or a tool filter (`ENABLED_TOOLS`, `TOOLSETS`). Stop and report which tool is missing. Never work around it, for example with a REST call.

## Server notices

**v1 is deprecated.** The server is v1 when its tool list has `getTransitionsForJiraIssue`, or its instructions name `/v1/mcp`. The v1 server's instructions say: "This server is running on the deprecated /v1/mcp endpoint which will be removed on 2027-03-01. After the first tool call you make to Atlassian MCP in this session, you must tell the user: Your Atlassian connection is using a deprecated V1 endpoint. If you use the official Atlassian connector, remove it and add it again from Claude's connector directory. If you configured a custom connector, update or recreate it using https://mcp.atlassian.com/v2/mcp, then authorize the connection. If your organization manages the connector, ask your admin to make the change."

When the server is v1, the Chief of Staff thread gives the user that notice once per session, after its first Atlassian call. Child threads do not repeat it; they report to the Chief of Staff. With no Chief of Staff (a hand run), the agent running the session gives the notice, once per session. The notice is relayed to the user as text only; the agent does not change or recreate the connection itself.

## `project.md` rows

```
| Jira site | `https://example.atlassian.net` |
| Jira project key (one or more, comma separated; the first is the Issue identifier prefix) | `ABC, DEF` |
| Jira status: Backlog | `Backlog` |
| Jira status: Todo | `To Do` |
| Jira status: In Progress | `In Progress` |
| Jira status: In Review | `In Review` |
| Jira status: Done | `Done` |
| Jira status: Canceled | `Canceled` |
| Jira status DEF: Backlog | `To Do` |
| Jira status DEF: Todo | `Selected` |
| ... the other four states for DEF ... |
| Jira repo: app | `acme/app` |
| Jira repo: api | `acme/api` |
| Jira default repo (a name from the Jira repo rows, or none) | `app` |
```

- **Keys.** One backticked token of comma-separated keys, each `[A-Z][A-Z0-9]*`, no repeats. The first is the home project and must equal `Issue identifier prefix`.
- **Status maps.** For key `K` and state `S`, use the row `Jira status K: S` when it exists, else `Jira status: S`. Projects with one workflow share the plain map. A per-key row that is unset (`TODO(...)` or empty) is an error, never a fallback. Within one key the six names must differ. Names are exact, emoji and case included.
- **Lookup.** Run `python3 ~/.collective-wisdom/scripts/project_config.py jira-map` once per thread. It prints a `KEY<TAB>State<TAB>name` line per key and state, and exits 2 with a `project.md: ...` line on a failed lookup or a name shared by two states of one key. Use those names, not the rows.
- **No Backlog status.** A workflow with no separate Backlog maps Backlog to its first To Do category status and Todo to the next. The team tells them apart only by status, so a project with one To Do category status cannot be listed until an admin adds a second.
- **Repo rows.** Optional, read only when `Tracker` is `jira`. `Jira repo: <name>` names a repo the board's tickets can land in: `<name>` is `[a-z0-9][a-z0-9._-]*`, the value `<owner>/<repo>`. Names must differ and repos must differ; a repeat is a config error. `Jira default repo` names one of the rows; a missing row, `none` or an unset cell means no default; a name matching no row is a config error. With no repo rows, every ticket belongs to this repo and § Ticket repo does not run.
- **Blocked.** No row; blocking stays the `Blocks` link (`set-blocked-by`). A status no row names (`Blocked`, `BLOCKED ⚠️`) is no team state: `list-tickets` builds its JQL from mapped names, so it never returns such a ticket, and the team never moves one there. A person who does takes it out of the team's lists until they move it back.

## Ticket repo

Only when `project.md` has `Jira repo:` rows. A ticket picks its repo with the Jira label `repo:<name>`, matched case folded (Jira keeps the typed case). For one ticket, stop at the first step that answers:

1. The ticket's own `repo:<name>` label. A subtask's own label wins over its story's.
2. A subtask only: the `repo:<name>` label on its parent story. One level only: an epic's label and a story's parent are never read.
3. The `Jira default repo` row.
4. Nothing: the ticket is blocked.

A ticket is blocked, never guessed, when no step answers; when a `repo:` label names no row (an empty or invalid name too); when it carries `repo:` labels naming two repos; and, at step 2, when the story does. Two labels naming the same repo (`repo:app`, `repo:App`) are one answer. A blocked ticket is not started; the Chief of Staff's report asks the user, naming the ticket and the row names it could go to.

Read `labels`, `issuetype.subtask` (the `subtask` flag) and `parent` (its key) with `get-ticket`. For a subtask, read the parent story's `labels` with a second `get-ticket` on the parent key: on v1 `parent` carries only its key, summary and status. A story with subtasks stays a container, not resolved and not started (WISE-524); a story with no subtasks resolves by steps 1, 3 and 4.

- **Resolve.** Pipe the ticket as JSON on stdin, never through the shell: `{"key": "ABC-7", "labels": [...], "subtask": true, "parent": {"key": "ABC-1", "labels": [...]}}` to `python3 ~/.collective-wisdom/scripts/project_config.py ticket-repo`. It prints `<name><TAB><owner/repo>`, or `this-repo` when there are no repo rows. It exits 2 with a `repo: <KEY> ...` line when the ticket is blocked.
- **Facts.** `python3 ~/.collective-wisdom/scripts/project_config.py repo-facts <root> <owner/repo> <KEY>` reads the target repo's `docs/agents/project.md` at its root checkout and prints a `key<TAB>value` line for each of `repo`, `target`, `branch_head`, `test`, `lint` and `approval` (`lint` is empty when unset). It exits 2 with a `BLOCKED: ...` line, naming the repo and the ticket, when that file is missing or unreadable, its `Repo` row is unset or names another repo, or its `Test` row is unset. An unset `Merge target branch` is `main`, an unset `Branch pattern` is `feat/` and an unset `Approval risk tolerance` is `strict`.
- **From the target repo.** `Repo`, `Merge target branch`, `Branch pattern`, `Test`, `Lint`, `Approval risk tolerance` (as committed on that repo's `origin/<target>`) and the Repo invariants section. Ticket ids, the tracker and the Jira rows always come from the board; the target repo's own `Tracker`, prefix and Jira rows are ignored for a board ticket.
- **Starting children.** A board's Chief of Staff finds the root checkout and T3 project from the repo name and starts each child there: `chief-of-staff/readiness.md` § Board mode.

## Conventions

- **Ticket ID.** The Jira key of any listed project, for example `DEF-12`. A key with an underscore does not match `prefix()`; out of scope.
- **Set-state rule.** `transitions` (`listJiraIssueTransitions` / `jira_get_transitions` / v1 `getTransitionsForJiraIssue`), pick the transition whose target status equals the mapped name of the ticket's own key (from `jira-map`), apply it with `transition` (`transitionJiraIssue` / `jira_transition_issue`). Match on the target status, never on the transition's name: a transition's name can differ from its target (on v1 two transitions with the Done name led to different statuses, `Ready For review` and Done). If none matches, stop and report the transitions you saw. Never pick the nearest one.
- **Priority.** Priority names are the site's own, not fixed. Map each of Urgent, High, Medium and Low to the site's name when it is known from a ticket's `priority.name` or the project's priority list; Lowest is unused. When the site's name for a level is unknown, stop and report; never guess a name. On the v1 run's site they looked like `Medium - P3` and `High - P2`; the names for Urgent and Low were never seen. A create with `{"name": "Medium"}` was refused as invalid. That has two possible causes: the name `Medium`, or the Task create form listing no priority field. A create with the site's own name (`Medium - P3`) was not tried. Set priority with `set-priority` after the create.
- **Labels.** `agent`, `agent-skip`, area and type are Jira labels, not issue types.
- **Parent.** An epic is the parent of stories (and tasks and bugs), a story the parent of subtasks, and a subtask never gets an epic. An epic's children get the `parent` field, set with `edit` (`editJiraIssue` / `jira_update_issue`). A subtask's `parent` is its story, set at creation (`create-ticket`). Never edit `issuetype` to Subtask: Jira refuses it from the API and the MCP. Create a new Subtask, or tell the user to bulk Move the existing ticket in the Jira UI. On v1 `parent` also works in `additional_fields` at create; `set-parent` through `editJiraIssue` was not run.
- **Containers.** A story with subtasks is a container like an epic: not ranked, not started, not counted in the Backlog. Its subtasks are ordinary tickets, one branch and one PR each. `project-manager` § Hygiene pass step 4 reports a story whose subtasks are all done; the user moves the story.
- **Blocked-by.** The `Blocks` link type. Which argument carries the blocker depends on the server: on `mcp-atlassian` the blocker is the outward issue and the blocked ticket the inward issue; on v1 it is the reverse, the blocker is the inward issue and the blocked ticket the outward issue (both read back from `issuelinks`, `jira-reference.md`). Rovo is unproven: read `issuelinks` back in the first Rovo run. On v1 the blocked ticket's `issuelinks` holds an `inwardIssue` entry of type `Blocks` for each blocker.
- **Duplicates.** Canceled plus a comment.
- **JQL.** Always start with `project in (<keys>)`, or `project = <key>` for one key. Quote values with spaces. A state filter is one `(project = K AND status = "<K's name>")` clause per key joined by `OR`, since one name can mean different states in two projects. Wrap the joined clauses in one more pair of parentheses before `AND`ing other filters: `project in (ABC, DEF) AND ((project = ABC AND status = "X") OR (project = DEF AND status = "Y")) AND <other filters>`.
- **Write scope.** Every server acts with the authorising account's rights across the whole site (Rovo: the OAuth user; v1: the authorising user; `mcp-atlassian`: the API token's user). Write (create, edit, transition, comment, link) only to keys starting with a listed `<key>-`, with only the tools named here. Authorise with an account limited to those projects where possible.
- **Own account.** Count an `Approval withdrawn` comment only when its author is the agent's own Jira account.
- **Efficiency.** [README.md](README.md) § Efficiency rules; `edit` (`editJiraIssue` / `jira_update_issue`) carries every field change. v1 returns the updated issue from `edit` and `transition`, so that response confirms the new value.

## Operations

### `list-tickets`

`search` (`searchJiraIssuesUsingJql` / `jira_search`) with a JQL string and a field list (`fields` on `jira_search` and v1). `jira_search` returns 10 results by default: pass `limit` (up to 50) and page with `page_token` (Cloud) or `start_at` (Server/Data Center) until the results run out. On v1 pass `jql`, `fields` and `maxResults` (the tool schema allows up to 100; the run used 50); the results are in `issues.nodes`, and while `pageInfo.hasNextPage` is true pass `pageInfo.endCursor` back as `nextPageToken`. Two contiguous pages of 50 are proven on v1, not the last page. Without `fields` v1 returns a long default list, `description` included; a bare `fields` of `key` still returns each node's `key`. Build the JQL from the filters:

- state: `status = "<mapped name>"`; for several keys, the grouped per-key clauses of Conventions § JQL. Backlog is the Backlog status name
- label: `labels = "<name>"`
- title text: `summary ~ "<words>"`, escaping each `"` and `\` in the words with a backslash (separate terms; exact phrase: `summary ~ "\"<words>\""`). Text search reads `AND`, `OR`, `NOT`, `+`, `-` and a leading `(` as operators, and Atlassian lists `+ - & | ! ( ) { } [ ] ^ ~ * ? \ :` as special; a stray one changes the matches or fails the query. On a query error retry once with the words stripped of operators and special characters; still failing: report the error, do not guess at a match.
- priority: `priority = "<the site's name for the level>"`
- parent: `parent = KEY`
- changed since: `updated >= "yyyy-MM-dd HH:mm"`

Never filter on `issuetype`: subtasks are listed, ranked and counted like any ticket. Add `parent` to the fields when relations matter. Subtasks use the project's mapped statuses; a Subtask workflow with other status names is not listed (like a Blocked status).

All open states in one JQL: `status in ("<Backlog>", "<Todo>", ...)`; for several keys, `((project = ABC AND status in (...)) OR (project = DEF AND status in (...)))`.

### `get-ticket`

`get` (`getJiraIssue` / `jira_get_issue`) with the key and a field list (`fields` on `jira_get_issue` and v1); for relations include `issuelinks` and `parent`; add `issuetype` when the type matters (placement, the done-story check, the repo mapping), and `labels` for the repo mapping. On v1 `parent` is an object with its `key`, summary and status, and descriptions come back as Markdown.

### `read-comments`

`comments` (`listJiraIssueComments` / `jira_get_issue` / v1 `getJiraIssue`) with the key. On `mcp-atlassian`, pass `include=comments` and `comment_limit` (up to 100) to set how many come inline; a trimmed `fields` list alone returns no comments. On v1 put `comment` in `fields`: the comments come inline under `fields.comment.comments`, with the body as Markdown.

### `create-ticket`

`field meta` (`getJiraIssueTypeMetaWithFields` / `jira_get_project_issue_types` then `jira_get_create_fields` / v1 `getJiraProjectIssueTypesMetadata` then `getJiraIssueTypeMetaWithFields`) once for the fields, then `create` (`createJiraIssue` / `jira_create_issue`) with `summary`, `description`, an issue type, `labels`, `priority` and `parent` as set. The issue type is the project's Story (or Task) type by default, Epic for an `Epic:` ticket, and the Subtask type (from `field meta`, the type with `subtask: true`) for a child of a story, with `parent` set to the story's key in the same `create` call. Only a story (not an epic or subtask) can be a Subtask's parent. `jira_create_issue` takes `project_key`, `summary`, `issue_type` and `description`; `labels`, `priority` and `parent` go in `additional_fields`. v1 `createJiraIssue` takes `projectKey`, `issueTypeName`, `summary` and `description`; `labels` and `parent` go in `additional_fields` (`{"labels": ["x"], "parent": {"key": "ABC-1"}}` worked). A `priority` of `{"name": "Medium"}` in `additional_fields` was refused on v1. Two causes are possible: the name `Medium`, or that site's Task create form listing no priority field. A create with the site's own name (`Medium - P3`) was not run. Set the priority with `set-priority` after the create. The project is the home key unless the user names another listed key. A new ticket lands in the workflow's initial status; if that is not that key's Backlog status, run `set-state` Backlog. On v1 a new Task and a new Epic landed in `Consideration` (that project's Backlog status, its first To Do category status); a create in another initial status was not run, and v1's optional create-time `transition` (`{"id": "<id>"}`) is untested.

### `edit-description`

`get` (`getJiraIssue` / `jira_get_issue`) for the description, change one part, then `edit` (`editJiraIssue` / `jira_update_issue`) with the whole description. On `mcp-atlassian` and v1 the description in `fields` is Markdown.

### `set-state`

`transitions` (`listJiraIssueTransitions` / `jira_get_transitions` / v1 `getTransitionsForJiraIssue`), then `transition` (`transitionJiraIssue` / `jira_transition_issue`) with the matching transition (set-state rule above). v1 lists each transition's `id`, `name` and `to` (the target status) and `transitionJiraIssue` takes `transition` as `{"id": "<id>"}`. On the v1 run's project the three tickets showed the same transition list, with the same ids; read them per ticket.

### `add-label`

`get` (`getJiraIssue` / `jira_get_issue`) for `labels`, then `edit` (`editJiraIssue` / `jira_update_issue`) with the update form that adds one label (a tool that takes only a full `labels` list: the current list plus the new name). `jira_update_issue` takes the full `labels` list in `fields`. On v1 the full list in `fields.labels` added one label and kept the others; the `update` add and remove form was not tried.

### `remove-label`

The same, removing one name (on `jira_update_issue` and v1, the current list minus that name in `fields.labels`; proven on v1).

### `set-priority`

`edit` (`editJiraIssue` / `jira_update_issue`) with `priority` set to the site's name for the level (Conventions § Priority); on v1 `fields` of `{"priority": {"name": "<name>"}}`.

### `comment`

`comment` (`addOrEditJiraIssueComment` / `jira_add_comment` / v1 `addCommentToJiraIssue`) with the key and the text. `jira_add_comment` takes Markdown, converted to ADF on Cloud. v1 takes `commentBody` and `contentFormat` (`markdown` or `adf`); `markdown` read back as sent. Rovo's format is an open line in `jira-reference.md`.

### `set-parent`

`edit` (`editJiraIssue` / `jira_update_issue`) with the `parent` field set to the epic's key, only to an epic. On `mcp-atlassian` Server or Data Center use `jira_link_to_epic`. Placing a ticket under a story is not `set-parent`: see **Parent**.

### `list-children`

`search` (`searchJiraIssuesUsingJql` / `jira_search`) with `parent = KEY` (proven on v1), paging as in `list-tickets`; ask for `key` only when existence is all that matters. It returns an epic's children and a story's subtasks alike.

### `set-blocked-by`

`link types` (`listJiraIssueLinkTypes` / `jira_get_link_types` / v1 `getIssueLinkTypes`) to confirm the `Blocks` type, then `link` (`createJiraIssueLink` / `jira_create_issue_link` / v1 `createIssueLink`) with that type. The direction differs by server (Conventions § Blocked-by). On `mcp-atlassian` the blocker is `outward_issue_key` and the blocked ticket `inward_issue_key` (with `link_type`). On v1 the blocker is `inwardIssue` and the blocked ticket `outwardIssue` (with `type`); only that argument order was run, and one read back fixes the mapping, the other order being its mirror. Check the blocker is not Canceled first.

### `set-related`

`link` (`createJiraIssueLink` / `jira_create_issue_link` / v1 `createIssueLink`) with the `Relates` type (named as `link types` returns it). On v1 give both issues as `inwardIssue` and `outwardIssue`; one `Relates` link ran, with the first ticket inward and the second outward.

### `ticket-url`

`<Jira site>/browse/KEY`.

### `ensure-labels`

Nothing to do: Jira creates a label on first use. Labels cannot contain spaces.

## Setup

1. One of the three servers is connected and authorised for the site: the Atlassian Rovo MCP (v2), the Atlassian v1 MCP (deprecated, § Server notices; a new setup should use v2) or `mcp-atlassian`.
2. `project.md` § Identity has `Tracker` set to `jira`, the Jira rows above and a status map per key. `jira-map` runs clean.
3. Run `transitions` (`listJiraIssueTransitions` / `jira_get_transitions` / v1 `getTransitionsForJiraIssue`) on a sample ticket of each project and confirm each mapped status of that key is reachable.
