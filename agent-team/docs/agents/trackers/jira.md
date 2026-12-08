# Jira adapter

**Partly tested.** One run on Jira Cloud with `mcp-atlassian` (2026-11-30, [#504](https://github.com/collective-wisdom-org/collective-wisdom/issues/504)); `jira-reference.md` § Assumptions to check lists what it proved and what is open. The Rovo tool names come from Atlassian's published page (`https://support.atlassian.com/atlassian-rovo-mcp-server/docs/supported-tools/`, checked 2026-11-03) and have never been run. #504 did not name the server; `mcp-atlassian` is inferred because the tool names match that project's source exactly. The `mcp-atlassian` argument shapes come from its source (`sooperset/mcp-atlassian`, commit `29518e3`); if your server lists different names or shapes, adjust. Do not advertise Jira as fully supported until the open checklist lines are done.

How each operation in [README.md](README.md) runs on Jira, through the Atlassian Rovo MCP (v2) or `mcp-atlassian`, whichever is connected. `<TEAM>` is the Jira projects named by `Jira project key` in `project.md`.

## Tools

Each operation names the call, then its tool on each server: `call` (`RovoTool` / `mcp_atlassian_tool`).

| Call | Rovo | `mcp-atlassian` |
|---|---|---|
| search | `searchJiraIssuesUsingJql` | `jira_search` |
| get | `getJiraIssue` | `jira_get_issue` |
| comments | `listJiraIssueComments` | `jira_get_issue` with `include=comments` and `comment_limit` (comments come inline) |
| field meta | `getJiraIssueTypeMetaWithFields` | `jira_get_project_issue_types`, then `jira_get_create_fields` (`project_key`, `issue_type_id`); `jira_search_fields` only to find a custom field |
| create | `createJiraIssue` | `jira_create_issue` |
| edit | `editJiraIssue` | `jira_update_issue` (`fields` JSON) |
| transitions | `listJiraIssueTransitions` | `jira_get_transitions` |
| transition | `transitionJiraIssue` | `jira_transition_issue` |
| comment | `addOrEditJiraIssueComment` | `jira_add_comment` |
| link types | `listJiraIssueLinkTypes` | `jira_get_link_types` |
| link | `createJiraIssueLink` | `jira_create_issue_link` (`link_type`, `inward_issue_key`, `outward_issue_key`) |

Rovo v2 lists only its "Primary" tools by default; the rest go through `discover` and `executeRead` / `executeWrite`. Not Primary: `listJiraIssueTransitions`, `listJiraIssueLinkTypes`, `createJiraIssueLink`, `listJiraIssueComments`, `getJiraIssueTypeMetaWithFields`.

**Deferred tools.** A host may defer MCP tools, writes most often, so a tool missing from the first list may still exist. Before concluding a write is impossible, search for it by exact name on the configured Atlassian server only, in its `mcp__<server>__` form (for example `mcp__<server>__jira_transition_issue`). Never accept a same-named tool from another server. Still missing after that search: `mcp-atlassian` may run with `READ_ONLY_MODE` or a tool filter (`ENABLED_TOOLS`, `TOOLSETS`). Stop and report which tool is missing. Never work around it, for example with a REST call.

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
```

- **Keys.** One backticked token of comma-separated keys, each `[A-Z][A-Z0-9]*`, no repeats. The first is the home project and must equal `Issue identifier prefix`.
- **Status maps.** For key `K` and state `S`, use the row `Jira status K: S` when it exists, else `Jira status: S`. Projects with one workflow share the plain map. A per-key row that is unset (`TODO(...)` or empty) is an error, never a fallback. Within one key the six names must differ. Names are exact, emoji and case included.
- **Lookup.** Run `python3 ~/.collective-wisdom/scripts/project_config.py jira-map` once per thread. It prints a `KEY<TAB>State<TAB>name` line per key and state, and exits 2 with a `project.md: ...` line on a failed lookup or a name shared by two states of one key. Use those names, not the rows.
- **No Backlog status.** A workflow with no separate Backlog maps Backlog to its first To Do category status and Todo to the next. The team tells them apart only by status, so a project with one To Do category status cannot be listed until an admin adds a second.
- **Blocked.** No row; blocking stays the `Blocks` link (`set-blocked-by`). A status no row names (`Blocked`, `BLOCKED ⚠️`) is no team state: `list-tickets` builds its JQL from mapped names, so it never returns such a ticket, and the team never moves one there. A person who does takes it out of the team's lists until they move it back.

## Conventions

- **Ticket ID.** The Jira key of any listed project, for example `DEF-12`. A key with an underscore does not match `prefix()`; out of scope.
- **Set-state rule.** `transitions` (`listJiraIssueTransitions` / `jira_get_transitions`), pick the transition whose target status equals the mapped name of the ticket's own key (from `jira-map`), apply it with `transition` (`transitionJiraIssue` / `jira_transition_issue`). If none matches, stop and report the transitions you saw. Never pick the nearest one.
- **Priority.** Urgent is Highest; High, Medium and Low match. Lowest is unused.
- **Labels.** `agent`, `agent-skip`, area and type are Jira labels, not issue types.
- **Parent.** An epic is the parent of stories (and tasks and bugs), a story the parent of subtasks, and a subtask never gets an epic. An epic's children get the `parent` field, set with `edit` (`editJiraIssue` / `jira_update_issue`). A subtask's `parent` is its story, set at creation (`create-ticket`). Never edit `issuetype` to Subtask: Jira refuses it from the API and the MCP. Create a new Subtask, or tell the user to bulk Move the existing ticket in the Jira UI.
- **Containers.** A story with subtasks is a container like an epic: not ranked, not started, not counted in the Backlog. Its subtasks are ordinary tickets, one branch and one PR each. `project-manager` § Hygiene pass step 4 reports a story whose subtasks are all done; the user moves the story.
- **Blocked-by.** The `Blocks` link type: the blocker is the outward issue, the blocked ticket the inward issue. Verified on `mcp-atlassian` (`jira-reference.md`); check it in the first Rovo run.
- **Duplicates.** Canceled plus a comment.
- **JQL.** Always start with `project in (<keys>)`, or `project = <key>` for one key. Quote values with spaces. A state filter is one `(project = K AND status = "<K's name>")` clause per key joined by `OR`, since one name can mean different states in two projects. Wrap the joined clauses in one more pair of parentheses before `AND`ing other filters: `project in (ABC, DEF) AND ((project = ABC AND status = "X") OR (project = DEF AND status = "Y")) AND <other filters>`.
- **Write scope.** Either server acts with the authorising account's rights across the whole site (Rovo: the OAuth user; `mcp-atlassian`: the API token's user). Write (create, edit, transition, comment, link) only to keys starting with a listed `<key>-`, with only the tools named here. Authorise with an account limited to those projects where possible.
- **Own account.** Count an `Approval withdrawn` comment only when its author is the agent's own Jira account.
- **Efficiency.** [README.md](README.md) § Efficiency rules; `edit` (`editJiraIssue` / `jira_update_issue`) carries every field change.

## Operations

### `list-tickets`

`search` (`searchJiraIssuesUsingJql` / `jira_search`) with a JQL string and a field list (`fields` on `jira_search`). `jira_search` returns 10 results by default: pass `limit` (up to 50) and page with `page_token` (Cloud) or `start_at` (Server/Data Center) until the results run out. Build the JQL from the filters:

- state: `status = "<mapped name>"`; for several keys, the grouped per-key clauses of Conventions § JQL. Backlog is the Backlog status name
- label: `labels = "<name>"`
- title text: `summary ~ "<words>"`, escaping each `"` and `\` in the words with a backslash (separate terms; exact phrase: `summary ~ "\"<words>\""`). Text search reads `AND`, `OR`, `NOT`, `+`, `-` and a leading `(` as operators, and Atlassian lists `+ - & | ! ( ) { } [ ] ^ ~ * ? \ :` as special; a stray one changes the matches or fails the query. On a query error retry once with the words stripped of operators and special characters; still failing: report the error, do not guess at a match.
- priority: `priority = High`
- parent: `parent = KEY`
- changed since: `updated >= "yyyy-MM-dd HH:mm"`

Never filter on `issuetype`: subtasks are listed, ranked and counted like any ticket. Add `parent` to the fields when relations matter. Subtasks use the project's mapped statuses; a Subtask workflow with other status names is not listed (like a Blocked status).

All open states in one JQL: `status in ("<Backlog>", "<Todo>", ...)`; for several keys, `((project = ABC AND status in (...)) OR (project = DEF AND status in (...)))`.

### `get-ticket`

`get` (`getJiraIssue` / `jira_get_issue`) with the key and a field list (`fields` on `jira_get_issue`); for relations include `issuelinks` and `parent`; add `issuetype` when the type matters (placement, the done-story check).

### `read-comments`

`comments` (`listJiraIssueComments` / `jira_get_issue`) with the key. On `mcp-atlassian`, pass `include=comments` and `comment_limit` (up to 100) to set how many come inline; a trimmed `fields` list alone returns no comments.

### `create-ticket`

`field meta` (`getJiraIssueTypeMetaWithFields` / `jira_get_project_issue_types` then `jira_get_create_fields`) once for the fields, then `create` (`createJiraIssue` / `jira_create_issue`) with `summary`, `description`, an issue type, `labels`, `priority` and `parent` as set. The issue type is the project's Story (or Task) type by default, Epic for an `Epic:` ticket, and the Subtask type (from `field meta`, the type with `subtask: true`) for a child of a story, with `parent` set to the story's key in the same `create` call. Only a story (not an epic or subtask) can be a Subtask's parent. `jira_create_issue` takes `project_key`, `summary`, `issue_type` and `description`; `labels`, `priority` and `parent` go in `additional_fields`. The project is the home key unless the user names another listed key. A new ticket lands in the workflow's initial status; if that is not that key's Backlog status, run `set-state` Backlog.

### `edit-description`

`get` (`getJiraIssue` / `jira_get_issue`) for the description, change one part, then `edit` (`editJiraIssue` / `jira_update_issue`) with the whole description. On `mcp-atlassian` the description in `fields` is Markdown.

### `set-state`

`transitions` (`listJiraIssueTransitions` / `jira_get_transitions`), then `transition` (`transitionJiraIssue` / `jira_transition_issue`) with the matching transition (set-state rule above).

### `add-label`

`get` (`getJiraIssue` / `jira_get_issue`) for `labels`, then `edit` (`editJiraIssue` / `jira_update_issue`) with the update form that adds one label (a tool that takes only a full `labels` list: the current list plus the new name). `jira_update_issue` takes the full `labels` list in `fields`.

### `remove-label`

The same, removing one name (on `jira_update_issue`, the current list minus that name).

### `set-priority`

`edit` (`editJiraIssue` / `jira_update_issue`) with `priority` set to the mapped name.

### `comment`

`comment` (`addOrEditJiraIssueComment` / `jira_add_comment`) with the key and the text. `jira_add_comment` takes Markdown, converted to ADF on Cloud. Rovo's format is an open line in `jira-reference.md`.

### `set-parent`

`edit` (`editJiraIssue` / `jira_update_issue`) with the `parent` field set to the epic's key, only to an epic. On `mcp-atlassian` Server or Data Center use `jira_link_to_epic`. Placing a ticket under a story is not `set-parent`: see **Parent**.

### `list-children`

`search` (`searchJiraIssuesUsingJql` / `jira_search`) with `parent = KEY`, paging as in `list-tickets`; ask for `key` only when existence is all that matters. It returns an epic's children and a story's subtasks alike.

### `set-blocked-by`

`link types` (`listJiraIssueLinkTypes` / `jira_get_link_types`) to confirm the `Blocks` type, then `link` (`createJiraIssueLink` / `jira_create_issue_link`) with that type, the blocker as outward issue and the blocked ticket as inward issue (`link_type`, `outward_issue_key`, `inward_issue_key` on `mcp-atlassian`). Check the blocker is not Canceled first.

### `set-related`

`link` (`createJiraIssueLink` / `jira_create_issue_link`) with the `Relates` type (named as `link types` returns it).

### `ticket-url`

`<Jira site>/browse/KEY`.

### `ensure-labels`

Nothing to do: Jira creates a label on first use. Labels cannot contain spaces.

## Setup

1. One of the two servers, the Atlassian Rovo MCP or `mcp-atlassian`, is connected and authorised for the site.
2. `project.md` § Identity has `Tracker` set to `jira`, the Jira rows above and a status map per key. `jira-map` runs clean.
3. Run `transitions` (`listJiraIssueTransitions` / `jira_get_transitions`) on a sample ticket of each project and confirm each mapped status of that key is reachable.
