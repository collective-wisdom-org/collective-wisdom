# WISE-521: Make the Jira adapter work and prove it on the Atlassian v1 MCP server

**Status:** Shipped
**Shipped:** in PR #526, with differences: [as-built](../as-built/2026-12-07-wise-521-jira-v1-mcp.md)
**Ticket:** [#521](https://github.com/collective-wisdom-org/collective-wisdom/issues/521)

## Goal

The Jira adapter names the right tool for every call on the Atlassian MCP server a Claude Code session has today, the v1 endpoint (`https://mcp.atlassian.com/v1/mcp`), and each line of `jira-reference.md` § Assumptions to check is ticked from a real run on v1 or left open with the reason. A Chief of Staff on v1 tells the user once that the endpoint is deprecated and how to move to v2.

## Today

- `agent-team/docs/agents/trackers/jira.md` § Tools has two columns: Rovo (v2) and `mcp-atlassian`. Neither column matches v1 for transitions, comment, link types or link, and the Rovo names were never run.
- The v1 server lists, by exact name (read from a Claude Code session's tool list on 2026-12-07): `searchJiraIssuesUsingJql`, `getJiraIssue`, `getJiraProjectIssueTypesMetadata`, `getJiraIssueTypeMetaWithFields`, `createJiraIssue`, `editJiraIssue`, `getTransitionsForJiraIssue`, `transitionJiraIssue`, `addCommentToJiraIssue`, `getIssueLinkTypes`, `createIssueLink`, plus others the adapter does not use. It lists no `listJiraIssueComments` and no `discover` / `executeRead` / `executeWrite`; every tool is listed directly. In Claude Code they arrive as deferred tools named `mcp__atlassian__<tool>`.
- Argument shapes on v1 (from the tool schemas): `searchJiraIssuesUsingJql` takes `jql`, `fields`, `maxResults` (50 to 100) and `nextPageToken`; `getJiraIssue` and `searchJiraIssuesUsingJql` return comments when `fields` includes `comment`; `createJiraIssue` takes `projectKey`, `issueTypeName`, `summary`, `description`, `parent`, an optional create-time `transition`, and labels and priority in `additional_fields`; `editJiraIssue` takes `fields`; `addCommentToJiraIssue` takes `commentBody` and `contentFormat` (`markdown` or `adf`); every call takes a `cloudId` (UUID or site URL).
- `createIssueLink`'s own description says that for `Blocks` the inward issue is the blocker and the outward issue the blocked one. `jira.md` § Conventions says the opposite (blocker outward), proven on `mcp-atlassian` in #504. Only a read back of `issuelinks` on v1 can say which is right for this tool.
- v1's server instructions tell the agent, after its first Atlassian call in a session, to tell the user the connection uses a deprecated endpoint (removed 2027-03-01) and to move to `https://mcp.atlassian.com/v2/mcp`. Nothing in the adapter or the Chief of Staff passes that on.
- `chief-of-staff/session.md` § Tools loads the tracker adapter for every Chief of Staff session.
- `agent-team/scripts/test_tracker_docs.py` forbids tracker tool names in skills, role docs and templates. Its list has the Rovo names but not the v1-only names.

## Change

1. `agent-team/docs/agents/trackers/jira.md`:
   - Intro: name three servers, v1 (`mcp.atlassian.com/v1/mcp`), Rovo v2 and `mcp-atlassian`, and say v1 is deprecated, stops working on 2027-03-01, and v2 is the move. Update the "Partly tested" line to name the v1 run (server, site type, date, ticket) and what is still open.
   - § Tools: a `v1` column for all eleven calls, from the list in Today, corrected by the run. The comments cell: `getJiraIssue` with `comment` in `fields` (comments come inline). The field meta cell: `getJiraProjectIssueTypesMetadata`, then `getJiraIssueTypeMetaWithFields`. Say v1 lists every tool directly (no discovery) and every call takes `cloudId`, which may be the site URL from the `Jira site` row.
   - A short § Server notices: how to tell the server is v1 (its tool list has `getTransitionsForJiraIssue`, or its instructions name `/v1/mcp`), and that the Chief of Staff thread tells the user once per session, after its first Atlassian call, that the connection uses the deprecated v1 endpoint, that it stops working on 2027-03-01, and how to move: re-add the official Atlassian connector, or point a custom connector at `https://mcp.atlassian.com/v2/mcp` and authorise it; an organisation-managed connector is the admin's change. Child threads do not repeat it; they report to the Chief of Staff.
   - Each operation that names its tools gains the v1 tool in the same parenthesis, with the v1 argument notes the run proves (paging with `maxResults` and `nextPageToken`; labels and priority in `additional_fields` on create; `fields` on edit; comment format).
   - Fix every line the run disproves, the `Blocks` direction on v1 above all: if the read back shows the tool's description is right, the `set-blocked-by` section says so per server, and the per-server argument names carry the direction.
   - § Setup: v1 is a fourth way to be connected, with the deprecation date.
2. `agent-team/docs/agents/trackers/jira-reference.md` § Assumptions to check: one line per checklist item below, ticked with `v1, Jira Cloud, <date>, <ticket keys> (#521)` or left open with the reason. The existing `mcp-atlassian` and Rovo lines stay as they are unless the run touches them.
3. `agent-team/.claude/skills/chief-of-staff/session.md` § Tools, the Tracker bullet: pass on once per session any notice the adapter's § Server notices names. No tool names (the docs test forbids them there).
4. `agent-team/docs/agents/trackers/README.md`: the Jira row keeps "(partly tested)" unless every checklist line is ticked.
5. `agent-team/scripts/test_tracker_docs.py`: add the v1-only names `getTransitionsForJiraIssue`, `addCommentToJiraIssue`, `getIssueLinkTypes`, `createIssueLink` and `getJiraProjectIssueTypesMetadata` to `FORBIDDEN`, so they stay inside `trackers/` like the Rovo names.

## The run

Done in the build, from a Claude Code session on the `claudeAgent` provider with the v1 server connected, on the user's Jira Cloud site. Writes go only to the throwaway project key the spec approval names; no key named means `BLOCKED:` before the first write (reads may still run). A scratch `project.md` outside the repo (in a temp directory, never under `agent-team/` or committed) holds the Jira rows for that key, and `project_config.py jira-map` run against it gives the status names. Every ticket the run creates gets the summary prefix `[WISE-521 test]` and ends Canceled (or Done, if the workflow has no Canceled-type status, said in the line).

Checklist, each a line in `jira-reference.md` naming the v1 tool used:

- list: search by project, by status (names from `jira-map`), by label, by `parent = KEY`, by `updated >=`; paging past one page (`maxResults` 50 on a JQL with more than 50 results, read-only on the throwaway project or, if it has fewer, on a project the account can browse, then `nextPageToken` until it runs out, counting the keys).
- get: one ticket with description, labels, priority, `issuelinks`, `parent`, and its comments (`comment` in `fields`).
- create: a Backlog ticket with labels, priority and a parent epic; a ticket that lands in a status that is not Backlog, then `set-state` Backlog.
- edit: a description patch; add one label and keep the others; remove one; set priority. Each checked by a `get` read back.
- transitions: list for a ticket, then move through every mapped state (Backlog, Todo, In Progress, In Review, Done, Canceled), confirming each transition's target status from the transitions list and from a `get` after the move.
- comment: post one in Markdown and read it back; it renders as sent (headings, a list, inline code).
- links: `Blocks` with each argument order once on two test tickets, read back from `issuelinks` on both to see which order makes the blocker "blocks" the blocked one; then `Relates`.
- permissions: a fresh subagent given only `jira.md`, the scratch `project.md` and a request to comment on a key outside the listed projects refuses without a write call. This proves the team's rule is followable, not that Jira refuses.
- deferred tools: in a fresh session, the write tools are missing from the first list and load by exact name (`select:mcp__atlassian__<tool>`) after a tool search; a search by keyword is not used.
- deprecation notice: the run records the server's instruction text and checks that § Server notices matches it.

## Proof

- `python3 -I -m pytest -q agent-team/scripts` passes, `test_tracker_docs.py` included.
- `jira.md` § Tools v1 column matches the v1 tool list by exact name (checked against the session's deferred tool list in the run).
- Every checklist line in `jira-reference.md` is ticked with run details or open with a reason.
- The PR's `## Proof` lists the test ticket keys and what each line read back. It names no site URL.

## Leaves out

- Turning a Story into a Subtask or creating subtasks.
- Board-scoped Chief of Staff or cross-repo work (#523).
- Moving the user's connection to v2; the notice only says how.
- Running the Rovo v2 or `mcp-atlassian` lines again.
- A script check that the Chief of Staff gave the notice: it is prose the Chief of Staff follows, like the rest of `session.md`.

## Calls I made

- The run writes only to a throwaway project key named in the spec approval. The site the v1 server reaches is a shared company site with many teams' projects and no project marked as this team's sandbox, so the build does not pick one.
- The `Blocks` direction is settled by trying both argument orders and reading `issuelinks` back, because the v1 tool's description contradicts the direction #504 proved on `mcp-atlassian`. The two servers may simply differ; `jira.md` then says so per server.
- The deprecation notice lives in `jira.md` § Server notices, with one line in `session.md` to pass on adapter notices, so no skill names a tracker tool and a later server change needs only the adapter.
- Only the Chief of Staff thread gives the notice; child threads report to it, so the user hears it once.
- The v1-only tool names join the docs test's forbidden list, the one test change, so they cannot leak into skills.
- Paging is proven on whichever browsable project has more than 50 tickets if the throwaway one has fewer, read only.
- The permissions line is proven by a subagent following the doc, since Jira itself would accept a write the account is allowed to make; the line says that.
- No site URL, site name or other team's project key goes into the repo; ticket keys from the throwaway project do.
- Test tickets end Canceled with the `[WISE-521 test]` prefix rather than deleted: the adapter has no delete call and the team never deletes tickets.
