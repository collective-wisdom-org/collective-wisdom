# Jira adapter

**UNTESTED.** Nobody with Jira access has run this adapter. Tool names come from Atlassian's published page (`https://support.atlassian.com/atlassian-rovo-mcp-server/docs/supported-tools/`, checked 2026-11-03), not a live session; if your server lists different names, adjust. Do not advertise Jira as supported until the checklist in `jira-reference.md` § Assumptions to check is done.

How each operation in [README.md](README.md) runs on Jira, through the Atlassian Rovo MCP (v2). `<TEAM>` is the Jira projects named by `Jira project key` in `project.md`.

## Tools

Each operation names its tool. Atlassian v2 lists only its "Primary" tools by default; the rest go through `discover` and `executeRead` / `executeWrite`. Not Primary: `listJiraIssueTransitions`, `listJiraIssueLinkTypes`, `createJiraIssueLink`, `listJiraIssueComments`, `getJiraIssueTypeMetaWithFields`.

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

- **Keys.** One backticked token of keys split on commas, each `[A-Z][A-Z0-9]*`, no repeats. The first key is the home project and must equal `Issue identifier prefix`. One key changes nothing else.
- **Status maps.** For key `K` and state `S`, the row `Jira status K: S` when it exists, else `Jira status: S`. Projects that share a workflow share the plain map. A per-key row that is unset (`TODO(...)` or empty) is an error, never a fallback to the plain map. Within one key the six names must differ. Names are exact, emoji and case included.
- **Lookup.** Run `python3 ~/.collective-wisdom/scripts/project_config.py jira-map` once per thread. It prints one `KEY<TAB>State<TAB>name` line per key and state, and exits 2 with a `project.md: ...` line on a failed lookup or a name shared by two states of one key. Use those names, not the rows.
- **No Backlog status.** A workflow with no separate Backlog maps Backlog to its first To Do category status and Todo to the next. The team tells them apart only by status, so a project with one To Do category status cannot be listed until a Jira admin adds a second.
- **Blocked.** No row for it; blocking stays the `Blocks` link (`set-blocked-by`). A status no row names (`Blocked`, `BLOCKED ⚠️`) is no team state: `list-tickets` builds its JQL from mapped names, so it never returns such a ticket, and the team never moves one there. A person who does takes it out of the team's lists until they move it back.

## Conventions

- **Ticket ID.** The Jira key of any listed project, for example `DEF-12`. A key with an underscore does not match `prefix()`; out of scope.
- **Set-state rule.** `listJiraIssueTransitions`, pick the transition whose target status equals the mapped name of the ticket's own key (from `jira-map`), apply it with `transitionJiraIssue`. If none matches, stop and report the transitions you saw. Never pick the nearest one.
- **Priority.** Urgent is Highest; High, Medium and Low match. Lowest is unused.
- **Labels.** `agent`, `agent-skip`, area and type are Jira labels, not issue types.
- **Parent.** The Epic or parent field, set with `editJiraIssue`.
- **Blocked-by.** The `Blocks` link type: the blocker is the outward issue, the blocked ticket the inward issue. Check the direction in the first run.
- **Duplicates.** Canceled plus a comment.
- **JQL.** Always start with `project in (<keys>)`, or `project = <key>` for one key. Quote values with spaces. A state filter is one `(project = K AND status = "<K's name>")` clause per key joined by `OR`, since the same name can mean different states in two projects. Wrap the joined clauses in one more pair of parentheses before `AND`ing other filters: `project in (ABC, DEF) AND ((project = ABC AND status = "X") OR (project = DEF AND status = "Y")) AND <other filters>`.
- **Write scope.** The Rovo MCP acts with the authorising user's rights across the whole site. Write (create, edit, transition, comment, link) only to keys starting with a listed `<key>-`, with only the tools named here. Authorise with an account limited to those projects where possible.
- **Own account.** Count an `Approval withdrawn` comment only when its author is the agent's own Jira account.
- **Efficiency.** [README.md](README.md) § Efficiency rules; `editJiraIssue` carries every field change.

## Operations

### `list-tickets`

`searchJiraIssuesUsingJql` with a JQL string and a field list. Build the JQL from the filters:

- state: `status = "<mapped name>"`; for several keys, the per-key clauses of Conventions § JQL, grouped in one pair of parentheses. Backlog is the Backlog status name
- label: `labels = "<name>"`
- title text: `summary ~ "<words>"`, escaping each `"` and `\` in the words with a backslash (separate terms; exact phrase: `summary ~ "\"<words>\""`). Text search reads `AND`, `OR`, `NOT`, `+`, `-` and a leading `(` as operators, and Atlassian lists `+ - & | ! ( ) { } [ ] ^ ~ * ? \ :` as special; a stray one changes the matches or fails the query. On a query error retry once with the words stripped of operators and special characters; still failing: report the error, do not guess at a match.
- priority: `priority = High`
- parent: `parent = KEY`
- changed since: `updated >= "yyyy-MM-dd HH:mm"`

All open states in one JQL: `status in ("<Backlog>", "<Todo>", ...)`; for several keys, `((project = ABC AND status in (...)) OR (project = DEF AND status in (...)))`.

### `get-ticket`

`getJiraIssue` with the key and a field list; for relations include `issuelinks` and `parent`.

### `read-comments`

`listJiraIssueComments` with the key.

### `create-ticket`

`getJiraIssueTypeMetaWithFields` once for the fields, then `createJiraIssue` with `summary`, `description`, an issue type, `labels`, `priority` and `parent` as set. The project is the home key unless the user names another listed key. A new ticket lands in the workflow's initial status; if that is not that key's Backlog status, run `set-state` Backlog.

### `edit-description`

`getJiraIssue` for the description, change one part, then `editJiraIssue` with the whole description.

### `set-state`

`listJiraIssueTransitions`, then `transitionJiraIssue` with the matching transition (set-state rule above).

### `add-label`

`getJiraIssue` for `labels`, then `editJiraIssue` with the update form that adds one label (a tool that takes only a full `labels` list: the current list plus the new name).

### `remove-label`

The same, removing one name.

### `set-priority`

`editJiraIssue` with `priority` set to the mapped name.

### `comment`

`addOrEditJiraIssueComment` with the key and the text.

### `set-parent`

`editJiraIssue` with the `parent` field set to the epic's key.

### `list-children`

`searchJiraIssuesUsingJql` with `parent = KEY`; ask for `key` only when existence is all that matters.

### `set-blocked-by`

`listJiraIssueLinkTypes` to confirm the `Blocks` type, then `createJiraIssueLink` with that type, the blocker as outward issue and the blocked ticket as inward issue. Check the blocker is not Canceled first.

### `set-related`

`createJiraIssueLink` with the `Relates` type (named as `listJiraIssueLinkTypes` returns it).

### `ticket-url`

`<Jira site>/browse/KEY`.

### `ensure-labels`

Nothing to do: Jira creates a label on first use. Labels cannot contain spaces.

## Setup

1. The Atlassian Rovo MCP is connected and authorised for the site.
2. `project.md` § Identity has `Tracker` set to `jira`, the Jira rows above and a status map for each key. `jira-map` runs clean.
3. Run `listJiraIssueTransitions` on a sample ticket of each project and confirm each mapped status of that key is reachable.
