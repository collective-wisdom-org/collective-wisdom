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
- [ ] `parent = STORY` returns the story's subtasks. Open: not run; no Jira site reachable from this build.
- [ ] `create` with the project's Subtask type and `parent` makes a subtask. Open: not run, same reason.
- [ ] Subtasks use the project's mapped statuses. Open: not run, same reason.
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
