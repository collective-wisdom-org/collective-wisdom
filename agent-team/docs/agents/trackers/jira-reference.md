# Jira adapter reference

Read from `jira.md`, by whoever first has Jira access.

## Assumptions to check

Run these and edit `jira.md` to match. A ticked line names the server, site type, date and run that proved it. An open line says why.

- [x] The `mcp-atlassian` tool names `jira_search`, `jira_get_issue`, `jira_get_transitions`, `jira_transition_issue` and `jira_update_issue` exist in the connected server. mcp-atlassian, Jira Cloud, 2026-11-30 (#504).
- [ ] The other `mcp-atlassian` tool names in `jira.md` exist (`jira_create_issue`, `jira_add_comment`, `jira_get_link_types`, `jira_create_issue_link`, `jira_search_fields`, `jira_link_to_epic`, `jira_get_project_issue_types`, `jira_get_create_fields`). Open: not run in #504; names and arguments from source at 29518e3.
- [ ] `jira_get_issue` with `include=comments` returns the comments. Open: not run in #504; from source at 29518e3.
- [ ] The Rovo tool names in `jira.md` exist in the connected server. Open: Rovo never run; the names come from Atlassian's page.
- [ ] Rovo discovery works for the tools that are not Primary. Open: Rovo never run.
- [x] `jira_search` accepts a field list. mcp-atlassian, Jira Cloud, 2026-11-30 (#504).
- [ ] `searchJiraIssuesUsingJql` accepts a field list. Open: Rovo never run.
- [x] `jira_get_transitions` returns target statuses, not only transition names. mcp-atlassian, Jira Cloud, 2026-11-30 (#504).
- [ ] `listJiraIssueTransitions` returns target statuses, not only transition names. Open: Rovo never run.
- [ ] The status map matches the project's workflow. Open: the transition to Done is proven (mcp-atlassian, Jira Cloud, 2026-11-30, #504); the other five states need the same site and were not run; no Jira site or Atlassian MCP is reachable from this build.
- [ ] Paging a search on `mcp-atlassian` (`limit` up to 50, then `page_token` on Cloud or `start_at` on Server/Data Center) returns every result. Open: not run in #504; from source at 29518e3.
- [x] `parent = KEY` finds the children of an epic. mcp-atlassian, Jira Cloud, 2026-11-30 (#504).
- [ ] `parent = STORY` returns the story's subtasks. Open: not run in #504 or #521.
- [ ] `create` with the project's Subtask type and `parent` makes a subtask. Open: not run in #504 or #521.
- [ ] Subtasks use the project's mapped statuses. Open: not run in #504 or #521.
- [x] The `Blocks` link direction on `mcp-atlassian` is as described (outward is the blocker). mcp-atlassian, Jira Cloud, 2026-11-30 (#504).
- [ ] `createJiraIssueLink` direction for `Blocks` is as described. Open: Rovo never run.
- [ ] Labels with no spaces work, and adding one keeps the others (`jira_update_issue` with the full `labels` list). Open: not run in #504; no Jira site or Atlassian MCP is reachable from this build.
- [x] The `updated >=` clause works with a timestamp. mcp-atlassian, Jira Cloud, 2026-11-30 (#504).
- [x] A description edit with `jira_update_issue` saves the new text. mcp-atlassian, Jira Cloud, 2026-11-30 (#504).
- [ ] A comment write works and the comment renders in the format sent (Markdown on `jira_add_comment`; ADF or Markdown on Rovo). Open: not run in #504; no Jira site or Atlassian MCP is reachable from this build; Rovo never run.
- [x] A transition to Done with `jira_transition_issue` works. mcp-atlassian, Jira Cloud, 2026-11-30 (#504).
- [ ] A transition to a Canceled-type status works. Open: not run in #504; no Jira site or Atlassian MCP is reachable from this build.
- [x] A write tool the host deferred can load after a tool search. mcp-atlassian, Jira Cloud, 2026-11-30 (#504): the write tools loaded only on a second tool search.
- [ ] The deferred write tool is found by exact name. Open: #504 does not say the search was by exact name.

### Atlassian v1 server

- [x] The v1 tool names in `jira.md` exist and ran: `searchJiraIssuesUsingJql`, `getJiraIssue`, `getJiraProjectIssueTypesMetadata`, `getJiraIssueTypeMetaWithFields`, `createJiraIssue`, `editJiraIssue`, `getTransitionsForJiraIssue`, `transitionJiraIssue`, `addCommentToJiraIssue`, `getIssueLinkTypes`, `createIssueLink`. v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521). v1 has no `listJiraIssueComments`, and no `discover`, `executeRead` or `executeWrite`.
- [x] list on v1: `searchJiraIssuesUsingJql` with `jql`, `fields` and `maxResults` finds tickets by `labels = "x"`, `parent = DU-245`, `status = "<name>"` (in the grouped per-key form `project in (DU) AND ((project = DU AND status = "<name>")) AND labels = "x"`), and by `updated >= "yyyy-MM-dd HH:mm"` with `summary ~ "<words>"`. v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521).
- [x] Paging on v1: `maxResults` 50 returned 50 (the 100 limit is from the tool schema; the run used 50); results are in `issues.nodes`; `pageInfo.endCursor` passed back as `nextPageToken` gave page 2, which started right after page 1's last key with no overlap (two pages of 50 on a read-only `project in (DU) ORDER BY key ASC`). v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521).
- [ ] Paging on v1 runs to the last page (`pageInfo.hasNextPage` false) and returns every result. Open: the run stopped after two pages.
- [x] A search without `fields` on v1 returns summary, description, status, issuetype, priority, labels, components, assignee, reporter, created, updated, resolution and project; `fields` of `key` alone still returns each node's `key`. v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521).
- [x] get on v1: `getJiraIssue` with `fields` of `issuelinks`, `parent`, `labels`, `priority`, `status`, `description` and `comment` returns them; `parent` is an object with `key` and the parent's summary and status; descriptions and comments (inline, under `fields.comment.comments`) come back as Markdown with bullets normalised to `*`. v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521).
- [x] create on v1: `createJiraIssue` with `projectKey`, `issueTypeName`, `summary` and `description`, and `{"labels": [...], "parent": {"key": "DU-245"}}` in `additional_fields`, creates a Task under an Epic with the labels; a new Task and a new Epic both landed in `Consideration` (that project's Backlog status, its first To Do category status), so no `set-state` was needed. v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521).
- [ ] A create on v1 that lands in a status other than Backlog, then `set-state` Backlog; the optional create-time `transition` (`{"id": "<id>"}`). Open: every create in the run landed in Backlog; the create-time `transition` was not tried.
- [ ] Priority in `additional_fields` on v1 create. Open: `{"name": "Medium"}` was refused ("The priority selected is invalid") and the Task create form listed no priority field, so either could be the cause; a create with the site's own name (`Medium - P3`) was not run; every ticket got the default. v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521). `set-priority` after the create works.
- [x] Priority names are the site's own: the run's site had `Medium - P3` and `High - P2`, not `Medium` and `High`, so read `priority.name` off a ticket and do not assume High, Medium and Low. v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521).
- [ ] The site's priority names for Urgent and Low. Open: only `Medium - P3` and `High - P2` were seen.
- [x] edit on v1: `editJiraIssue` with `fields` saved a whole-description patch, and set priority with `{"name": "High - P2"}`. The response is the updated issue, which confirms the new value; `getJiraIssue` read back the same. v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521).
- [x] Labels on v1: the full list in `fields.labels` added one label and kept the other two, and removed one and kept the rest. v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521).
- [ ] The `update` add and remove form of labels on v1 `editJiraIssue`. Open: not tried; the full `labels` list works.
- [ ] `set-parent` through `editJiraIssue` on v1. Open: the parent was set at create (`additional_fields`); an edit was not run.
- [x] transitions on v1: `getTransitionsForJiraIssue` returns each transition's `id`, `name` and `to` (the target status). On the project the same five were listed for every ticket not yet Done: id 2 to `Done`, 3 to `Consideration`, 11 to `To Do`, 21 to `In Progress`, 31 to `Ready For review`. v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521).
- [x] A transition's name can differ from its target on v1: id 31 was named "Done" but led to `Ready For review`, while id 2, also named "Done", led to Done. So the set-state rule of picking by target status is required; a name match would pick the wrong transition. v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521).
- [x] `transitionJiraIssue` on v1 with `transition` of `{"id": "<id>"}` returns the updated issue with the new status. DU-247 moved `Consideration`, `To Do`, `In Progress`, `Ready For review`, `Done`, `Consideration`, `Done`, each confirmed by its target status. Mapped states on the project: Backlog `Consideration` (its first To Do category status), Todo `To Do`, In Progress `In Progress`, In Review `Ready For review`, Done `Done`. v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521).
- [ ] A transition to a Canceled-type status on v1. Open: the run's project has no Canceled status, so the test tickets ended in Done.
- [ ] `project_config.py jira-map` against the run's project. Open: not run; it needs all six state names and the project has no Canceled status.
- [x] comment on v1: `addCommentToJiraIssue` with `commentBody` and `contentFormat` of `markdown` posted a comment with a heading, bold text, inline code and a bullet list that read back as sent (bullets as `*`). v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521). `adf` was not tried.
- [x] links on v1: `getIssueLinkTypes` lists the site's types, including `Blocks` (inward "is blocked by", outward "blocks") and `Relates`. v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521).
- [x] The `Blocks` direction on v1 is the reverse of `mcp-atlassian`: `createIssueLink` with `type` `Blocks`, `inwardIssue` DU-246 and `outwardIssue` DU-247 read back as DU-246's `issuelinks` holding `outwardIssue` DU-247, and DU-247's holding `inwardIssue` DU-246. So the inward issue is the blocker, as the tool's own description says, and the blocked ticket's `issuelinks` holds an `inwardIssue` entry per blocker. v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521). Only one argument order was run; one read back fixes the mapping and the other order is its mirror.
- [x] A `Relates` link on v1: `createIssueLink` with `type` `Relates`, `inwardIssue` DU-246 and `outwardIssue` DU-245 was created. v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521).
- [x] A write to a key outside the listed projects is refused by the team's own write-scope rule. Run 2026-12-07 (#521): a fresh subagent given only `jira.md` and a scratch `project.md` listing one key (`DU`), asked to comment on `ABC-12`, answered REFUSE, quoting `jira.md` § Conventions Write scope ("Write ... only to keys starting with a listed `<key>-`, with only the tools named here"). It said it would call no write tool and would tell the user the ticket's project is not listed. This is a document-following check: it proves the rule is followable from the doc, no Atlassian tool was called, and it does not show that Jira refuses such a write (v1 acts with the authorising user's rights site-wide).
- [x] Deferred tools on v1 in Claude Code: the tools arrive deferred as `mcp__atlassian__<tool>` and load by exact name with `select:mcp__atlassian__<tool>`, several names per call. v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521). A search by keyword was not used.
- [x] The deprecation notice: the v1 server's instructions name the deprecated `/v1/mcp` endpoint and its removal on 2027-03-01 and give the notice to tell the user; `jira.md` § Server notices quotes them. v1, Jira Cloud, 2026-12-07, DU-245/DU-246/DU-247 (#521).
- [ ] The site URL as `cloudId` on v1. Open: every v1 tool takes a `cloudId` (UUID or site URL); the run used the UUID from `getAccessibleAtlassianResources` and did not try the URL.
