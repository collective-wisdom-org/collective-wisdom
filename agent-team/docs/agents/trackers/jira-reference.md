# Jira adapter reference

Read from `jira.md`, by whoever first has Jira access.

## Assumptions to check

Run these and edit `jira.md` to match. A ticked line names the server, site type, date and run that proved it. An open line says why.

- [x] The `mcp-atlassian` tool names in `jira.md` exist in the connected server. mcp-atlassian, Jira Cloud, 2026-11-30 (#504).
- [ ] The Rovo tool names in `jira.md` exist in the connected server. Open: Rovo never run; the names come from Atlassian's page.
- [ ] Rovo discovery works for the tools that are not Primary. Open: Rovo never run.
- [x] `jira_search` accepts a field list. mcp-atlassian, Jira Cloud, 2026-11-30 (#504).
- [ ] `searchJiraIssuesUsingJql` accepts a field list. Open: Rovo never run.
- [x] `jira_get_transitions` returns target statuses, not only transition names. mcp-atlassian, Jira Cloud, 2026-11-30 (#504).
- [ ] `listJiraIssueTransitions` returns target statuses, not only transition names. Open: Rovo never run.
- [ ] The status map matches the project's workflow. Open: the transition to Done is proven (mcp-atlassian, Jira Cloud, 2026-11-30 (#504)); the other five states need the same site, not run in #504; no Jira site or Atlassian MCP is reachable from this build.
- [x] `parent = KEY` finds the children of an epic. mcp-atlassian, Jira Cloud, 2026-11-30 (#504).
- [x] `jira_create_issue_link` direction for `Blocks` is as described (outward is the blocker). mcp-atlassian, Jira Cloud, 2026-11-30 (#504).
- [ ] `createJiraIssueLink` direction for `Blocks` is as described. Open: Rovo never run.
- [ ] Labels with no spaces work, and adding one keeps the others (`jira_update_issue` with the full `labels` list). Open: not run in #504; no Jira site or Atlassian MCP is reachable from this build.
- [x] The `updated >=` clause works with a timestamp. mcp-atlassian, Jira Cloud, 2026-11-30 (#504).
- [x] A description edit with `jira_update_issue` saves the new text. mcp-atlassian, Jira Cloud, 2026-11-30 (#504).
- [ ] A comment write works and the comment renders in the format sent (Markdown on `jira_add_comment`; ADF or Markdown on Rovo). Open: not run in #504; no Jira site or Atlassian MCP is reachable from this build; Rovo never run.
- [x] A transition to Done with `jira_transition_issue` works. mcp-atlassian, Jira Cloud, 2026-11-30 (#504).
- [ ] A transition to a Canceled-type status works. Open: not run in #504; no Jira site or Atlassian MCP is reachable from this build.
- [x] A write tool the host deferred is found by searching for its exact name. mcp-atlassian, Jira Cloud, 2026-11-30 (#504): the write tools loaded only on a second tool search.
