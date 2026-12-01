# WISE-504: Jira adapter on non-Rovo Atlassian MCP servers, and its checklist

**Status:** Shipped
**Ticket:** [#504](https://github.com/collective-wisdom-org/collective-wisdom/issues/504)
**Shipped:** in PR #520, with differences: [as-built](../as-built/2026-11-30-wise-504-jira-non-rovo-mcp.md)

## Goal

An agent on either Atlassian MCP server, Rovo or the open-source `mcp-atlassian`, can run every `jira.md` operation without guessing a tool name, knows a write tool may be deferred, and the adapter's checklist says what has been checked live, where, when, and what still hasn't.

## Today

- `agent-team/docs/agents/trackers/jira.md` line 3 marks the adapter UNTESTED; line 5 says it runs "through the Atlassian Rovo MCP (v2)", and every operation names only a Rovo tool (`searchJiraIssuesUsingJql`, `getJiraIssue`, `listJiraIssueTransitions`, `transitionJiraIssue`, `editJiraIssue`, `addOrEditJiraIssueComment`, `createJiraIssue`, `createJiraIssueLink`, ...). § Conventions Write scope speaks of "the Rovo MCP"; § Setup step 1 requires it.
- `jira-reference.md` § Assumptions to check: ten lines, all unticked.
- `trackers/README.md` line 13 lists `jira` as "(untested)". `README.md` line 40 (Requirements) and line 158 (Choosing a tracker) name only the Rovo MCP and call Jira untested.
- `docs/compatibility.md`: the Jira column marks ticket operations, Chief of Staff, ticket helper, setup and PR flow `⚪ untested (G12)`; line 87 and the Jira line under "done when" (line 95) restate it; G12 (line 253) says Jira has never been run.
- The non-Rovo server in the ticket's run is `sooperset/mcp-atlassian` (its tools are `jira_*`). From its source (`src/mcp_atlassian/servers/jira.py`, main at `29518e3`): `jira_search` (JQL, `fields`), `jira_get_issue` (`fields`, `comment_limit`, `include=comments,transitions`), `jira_get_transitions`, `jira_transition_issue`, `jira_update_issue` (`fields` JSON: description in Markdown, `labels` as a full list, `parent` on Cloud), `jira_add_comment` (body in Markdown, converted to ADF on Cloud), `jira_create_issue` (`project_key`, `summary`, `issue_type`, `description`, `additional_fields`), `jira_get_link_types`, `jira_create_issue_link` (`link_type`, `inward_issue_key`, `outward_issue_key`), `jira_link_to_epic`, `jira_search_fields`. It hides write tools under `READ_ONLY_MODE`, and `ENABLED_TOOLS` / `TOOLSETS` can drop any tool.
- Ticket #504 reports a run on Jira Cloud with that server (2026-11-30) that passed: JQL with a field list, `updated >=` with a timestamp, `parent = KEY`, transitions returning target statuses, `Blocks` direction (outward is the blocker), a description edit, a transition to `Done`. Not checked: adding and removing labels, comment writes, a transition to a Canceled-type status, the comment format. Its write tools were deferred and loaded only on a second tool search.

## Change

Docs only.

1. `agent-team/docs/agents/trackers/jira.md`:
   - Header: replace UNTESTED with "Partly tested": one run on Jira Cloud with `mcp-atlassian` (2026-11-30); the Rovo names come from Atlassian's page and have never been run; the checklist in `jira-reference.md` says which steps are proven.
   - Intro: the adapter runs through either Atlassian MCP server: Rovo (v2) or `mcp-atlassian`. Use whichever is connected.
   - § Tools: a table, one row per call the operations use, with the Rovo tool and the `mcp-atlassian` tool:

     | Call | Rovo | `mcp-atlassian` |
     |---|---|---|
     | search | `searchJiraIssuesUsingJql` | `jira_search` |
     | get | `getJiraIssue` | `jira_get_issue` |
     | comments | `listJiraIssueComments` | `jira_get_issue` with `comment_limit` (comments come inline) |
     | field meta | `getJiraIssueTypeMetaWithFields` | `jira_search_fields`, only for a custom field |
     | create | `createJiraIssue` | `jira_create_issue` |
     | edit | `editJiraIssue` | `jira_update_issue` (`fields` JSON) |
     | transitions | `listJiraIssueTransitions` | `jira_get_transitions` |
     | transition | `transitionJiraIssue` | `jira_transition_issue` |
     | comment | `addOrEditJiraIssueComment` | `jira_add_comment` |
     | link types | `listJiraIssueLinkTypes` | `jira_get_link_types` |
     | link | `createJiraIssueLink` | `jira_create_issue_link` (`link_type`, `inward_issue_key`, `outward_issue_key`) |

     Keep the Rovo Primary / `discover` note. Add: **Deferred tools.** A host may defer MCP tools, writes most often, so a tool missing from the first list is not proof it doesn't exist. Before concluding a write is impossible, search for that tool by its exact name (for example `jira_transition_issue`, or the host's prefixed form `mcp__<server>__jira_transition_issue`). Still missing after that search: `mcp-atlassian` may run with `READ_ONLY_MODE` or a tool filter (`ENABLED_TOOLS`, `TOOLSETS`); stop and report which tool is missing, never work around it.
   - § Conventions and § Operations: each step names the call, then both tool names (`search` (`searchJiraIssuesUsingJql` / `jira_search`)). Server-specific notes where the shapes differ:
     - `read-comments`: on `mcp-atlassian`, `jira_get_issue` with `comment_limit` (up to 100).
     - `create-ticket`: `jira_create_issue` with `project_key`, `summary`, `issue_type`, `description`, and `labels`, `priority`, `parent` in `additional_fields`.
     - `add-label` / `remove-label`: `jira_update_issue` takes the full `labels` list (the current list plus or minus one name); the existing fallback line already says this.
     - `set-parent`: on `mcp-atlassian` Cloud, `jira_update_issue` with `parent`; on Server or Data Center, `jira_link_to_epic`.
     - `comment`: `jira_add_comment` takes Markdown and the server converts it; Rovo's format is in the checklist.
   - § Conventions Write scope: "Either server acts with the authorising account's rights across the whole site" (Rovo: the OAuth user; `mcp-atlassian`: the API token's user). The rest stays.
   - § Setup step 1: one of the two servers is connected and authorised for the site; step 3 names both transition tools.
2. `agent-team/docs/agents/trackers/jira-reference.md` § Assumptions to check: each line ticked with `mcp-atlassian, Jira Cloud, 2026-11-30 (#504)` or left open with the reason. Lines split per server where they differ. Added lines: description edit, comment write, transition to Done, transition to a Canceled-type status, deferred write tools found by name.
   - Ticked (from #504's run): field list on search; transitions return target statuses; `parent = KEY`; `Blocks` direction; `updated >=` with a timestamp; description edit; transition to Done; deferred write tools found on a search by name; `mcp-atlassian` tool names exist (the run used them).
   - Open, with reason: Rovo tool names and Rovo discovery (no run on Rovo yet); labels with no spaces and adding one keeps the others, comment write and comment format, transition to a Canceled-type status (not run in #504, and no Jira site or Atlassian MCP is reachable from this build); the status map matches the workflow (Done proven only; the other five need the same site).
3. `agent-team/docs/agents/trackers/README.md` line 13: `(untested)` becomes `(partly tested)`.
4. `README.md`: line 40 names both servers ("the Atlassian Rovo MCP or `mcp-atlassian`"); line 158 says the same and "partly tested: one run on Jira Cloud with `mcp-atlassian`; labels, comments and Canceled are not checked yet, see `jira-reference.md`".
5. `docs/compatibility.md`:
   - Ticket operations cell: `🟡 partial: read, search, transitions, links and description edit run on Jira Cloud with mcp-atlassian; labels, comments and Canceled unchecked, Rovo never run (G12)`.
   - Chief of Staff and ship loop, ticket helper, setup, PR flow cells: stay `⚪ untested`, since only the adapter ran; their text keeps `(G12)`.
   - Line 87: the adapter is partly tested, and its checklist names the open lines.
   - G12: "Jira has run once, on Jira Cloud with `mcp-atlassian` (#504, 2026-11-30): see `jira-reference.md` for what passed. Open: labels, comment writes and format, a Canceled transition, the full status map, any run on Rovo, and a full ship loop on Jira." Ticket: none yet.

## Leaves out

- Any script change: no `jira-map`, dashboard or `pm_hygiene.py` change (G13 stays).
- Several Jira projects (#503, merged): its sections of `jira.md` keep their wording; only tool names inside them change.
- A third server or a generic "any Jira MCP" mapping.
- Running the open checks: no Jira site or Atlassian MCP is reachable from this build.

## Calls I made

- **Ticked lines from the ticket's report, not from my own run.** No Jira site or Atlassian MCP is reachable in this session, so the ticks cite #504's run (`mcp-atlassian`, Jira Cloud, 2026-11-30). The four checks the ticket lists as not checked stay open with that reason, as the task told me to.
- **Named the non-Rovo server `mcp-atlassian` (`sooperset/mcp-atlassian`).** The ticket gives tool names, not the server; those names match its source exactly. Argument shapes (`fields` JSON, `comment_limit`, `inward_issue_key` / `outward_issue_key`) come from that source at `29518e3`, not a live session; the header says so.
- **One mapping table plus both names inline**, not two adapters. The operations and rules are the same; only tool names and a few argument shapes differ.
- **Header "Partly tested", not "tested".** Most write paths and all of Rovo are unproven.
- **Only the ticket-operations cell in `compatibility.md` moves to 🟡.** The ship loop, setup and helper rows depend on a full run, which hasn't happened.
- **Missing tool after a by-name search is a stop, not a workaround** (no REST fallback), matching the adapter's "only the tools named here" write rule.

## Proof

- `grep -n "jira_" agent-team/docs/agents/trackers/jira.md`: every operation names a `mcp-atlassian` tool next to its Rovo one.
- `jira-reference.md`: every line is `[x]` with server, site type and date, or `[ ]` with a reason.
- `python3 -I -m pytest -q agent-team/scripts` passes (docs only; link checks in `test_agent_files.py`).
