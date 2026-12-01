# As-built: Jira adapter on non-Rovo Atlassian MCP servers

**Shipped:** in PR #520
**Ticket:** WISE-504
**Spec:** [2026-11-30-wise-504-jira-non-rovo-mcp-design.md](../specs/2026-11-30-wise-504-jira-non-rovo-mcp-design.md)

## Differs from the spec

- The spec maps `field meta` to `jira_search_fields`. `jira.md` uses `jira_get_project_issue_types` then `jira_get_create_fields` (`project_key`, `issue_type_id`), and keeps `jira_search_fields` only to find a custom field.
- The spec says nothing on result size. `jira.md` `list-tickets` and `list-children` say `jira_search` returns 10 results by default and to pass `limit` (up to 50) and page with `page_token` (Cloud) or `start_at` (Server/Data Center).
- The spec ticks "the `mcp-atlassian` tool names exist". `jira-reference.md` ticks only the five names #504's run used (`jira_search`, `jira_get_issue`, `jira_get_transitions`, `jira_transition_issue`, `jira_update_issue`) and leaves the other names, paging, and "deferred tool found by exact name" open. The checklist has 22 lines: 9 ticked, 13 open, each with a reason.
- The `jira.md` header says the server name is inferred from the tool names, since #504 does not name it.
- The Deferred tools rule limits the by-name search to the configured Atlassian server's `mcp__<server>__` form.
- The Blocked-by convention says the direction is verified on `mcp-atlassian` and to check it in the first Rovo run.
- `read-comments` on `mcp-atlassian` uses `jira_get_issue` with `include=comments` and `comment_limit`, since a trimmed `fields` list alone returns no comments (source at 29518e3). The checklist keeps it open.
