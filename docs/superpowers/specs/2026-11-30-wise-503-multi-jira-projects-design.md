# WISE-503: Several Jira projects, each with its own status map, in one repo

**Status:** Shipped
**Ticket:** [#503](https://github.com/collective-wisdom-org/collective-wisdom/issues/503)
**Shipped:** in PR #519, with differences: [as-built](../as-built/2026-11-30-wise-503-multi-jira-projects.md)

## Goal

A repo whose tickets live in several Jira projects can run the team. `project.md` lists every Jira project key, each key has a status map (its own, or the shared one), Jira reads span all listed projects, writes reach only them, and every script that matches a ticket id knows all the keys. A `project.md` with one key reads and behaves exactly as today.

## Today

- `jira.md` § `project.md` rows: one `Jira project key` row and one status map (`Jira status: Backlog` to `Jira status: Canceled`). Its conventions build JQL as `project = <key>` and write only to keys starting `<key>-`; the `Issue identifier prefix` row is the key.
- `setup_repo.py` `JIRA` (line 84) writes the same eight rows as `TODO(<login>)`, even though question 3 already took the key as `tracker_scope`. Setup question 3 (`chief-of-staff/setup.md`) takes one key.
- `project_config.prefixes()` is the current prefix plus `Retired issue prefixes`; `ticket_re()`, `branch_ticket_re()` and `branch_search_re()` build on it. `ticket_id(number)` turns a bare number into an id, which is right only while one prefix owns the numbers: `cos_untracked_check.prs_by_ticket` and `pm_hygiene.ticket_of` drop the prefix their branch match found and call it, and `cos_untracked_check` treats two ids with the same number as one ticket (`known_numbers`).
- Dashboard: `api.ts` `trackerLinksFromProject` reads one key, links only ids of that key and builds `project = <key> AND statusCategory = "To Do"`. `titles.ts` `prefixesPattern` knows the current and retired prefixes only, and `api.ts` `ticketOf` rebuilds a branch's id from its number with `idForNumber`.
- The `agent-gantt` mod already takes any `[A-Z][A-Z0-9]*-N` as a filed ticket (`snapshot.ts` `FILED`); it holds no prefix.
- One map can't cover projects whose workflows differ: no separate Backlog (`To Do` and `Selected`, both To Do category), Canceled named `Discard`, `Abort` or `Abandoned`, names with emoji or upper case (`BLOCKED ⚠️`, `Done ✅`), and a `Blocked` status the map has no row for.

## Config shape

```
| Jira site | `https://example.atlassian.net` |
| Jira project key (one or more, comma separated; the first is the Issue identifier prefix) | `ABC, DEF` |
| Jira status: Backlog | `Backlog` |
| Jira status: Todo | `To Do` |
| ... the other four states ... |
| Jira status DEF: Backlog | `To Do` |
| Jira status DEF: Todo | `Selected` |
| ... the other four states for DEF ... |
```

- **Keys.** One backticked token, keys split on commas and trimmed, each `[A-Z][A-Z0-9]*`, no repeats. The first key must equal `Issue identifier prefix`: it is the home project (the Chief of Staff thread title, new tickets unless the user names another listed key). One key is today's row, unchanged; the longer key name still matches readers that look for `Jira project key` (Python `value()` by prefix, the dashboard's `rowValue` by `name (`).
- **Status maps.** For key `K` and state `S`, the row `Jira status K: S` when it exists, else `Jira status: S`. So projects sharing a workflow share the plain map, and one-key files need nothing new. A per-key row that exists but is unset (`TODO(...)`, empty) is an error, never a fallback to the plain map, so a half-filled map can't move tickets to the wrong status. Within one key the six names must differ.
- **Blocked.** No row. Blocking between tickets stays the `Blocks` link (`set-blocked-by`). A status no row names (`Blocked`, `BLOCKED ⚠️`) is no team state: `list-tickets` builds its JQL from mapped names, so it never returns such a ticket, and the team never transitions to one. A person who moves a ticket there takes it out of the team's lists until they move it back.
- **No Backlog status.** Map Backlog to the project's first To Do category status and Todo to the next one (`To Do` and `Selected` in the example). The team tells Backlog from Todo only by status, so a project with a single To Do category status can't be listed until a Jira admin adds a second one; `jira-map` refuses a map where two states share a name and says so.
- **Odd names.** The map holds exact names, emoji and case included; JQL quotes them and the set-state rule compares them exactly, as today.

## Change

1. `agent-team/scripts/project_config.py`:
   - `jira_keys(rows=None)`: the keys of the `Jira project key` row as a tuple. Raises `SystemExit("project.md: ...")` on a bad or repeated key, or when the first key is not `Issue identifier prefix`. `()` when the tracker is not `jira` or the row is unset.
   - `jira_status(key, state, rows=None)`: the mapped name per the rule above; raises on an unset per-key row, a missing plain row, a key not in `jira_keys()` or a state not in the six.
   - `prefixes()` becomes the current prefix, then the other Jira keys in row order, then the retired prefixes. `ticket_re`, `branch_ticket_re`, `branch_search_re`, `ticket_number` and every caller of them pick the keys up unchanged.
   - `branch_ticket_id(prefix, number)`: the id for a branch or title match. A Jira key other than the home one gives `KEY-N`; the current or a retired prefix gives `ticket_id(number)` as today.
   - `same_ticket_key(tid)`: `(group, number)`, where the current and retired prefixes share one group and each other Jira key is its own; `None` for a non-id.
   - CLI `project_config.py jira-map`: one `KEY<TAB>State<TAB>name` line per key and state, keys in row order; exit 2 with the `project.md: ...` line when any lookup fails or two states of one key share a name. `jira.md` tells agents to run it once per thread.
2. `cos_untracked_check.py` `prs_by_ticket` and `pm_hygiene.py` `ticket_of`: call `branch_ticket_id(<matched prefix>, <number>)` instead of `ticket_id(<number>)`. `cos_untracked_check` dedups on `same_ticket_key` instead of `ticket_number`, so `DEF-12` is not hidden by a known `ABC-12` while `CW-12` and `WISE-12` stay one ticket.
3. `agent-team/scripts/setup_repo.py`:
   - `tracker_scope` for `jira` is a comma-separated list of keys (each `[A-Z][A-Z0-9]*`, no repeats); `prefix` must equal its first key, else exit 2 naming both.
   - `write` with `jira` sets `Tracker scope` and `Jira project key` to the list (one backticked token, `, ` between keys) instead of `TODO`, keeps the plain map rows as `TODO(<login>)` when unset, and adds `Jira status K: S` rows as `TODO(<login>)` for each key after the first that has none. Rows for a key no longer listed are dropped; leaving `jira` drops every `Jira ...` row, as today.
   - Docstring lines for `tracker_scope` and the Jira follow-up say "one or more Jira project keys, comma separated".
4. Dashboard (`agent-team/scripts/dashboard/`):
   - `titles.ts`: `jiraKeysFromProject(markdown)` reads the keys when `Tracker` is `jira` (`[]` otherwise or on a bad cell), and `prefixesPattern` takes the extra keys. `api.ts` `ticketOf` captures the branch's prefix and builds `KEY-N` for a non-home Jira key, `idForNumber` otherwise. `server.ts` passes the keys wherever it passes `retired`.
   - `api.ts` `trackerLinksFromProject`: links ids of every listed key; the backlog JQL is `project in (ABC, DEF) AND statusCategory = "To Do" ...` for several keys and stays `project = ABC ...` for one.
5. `agent-team/docs/agents/trackers/jira.md` (kept to these sections, since WISE-504 edits the same file):
   - Intro: `<TEAM>` is the Jira projects named by `Jira project key`.
   - § `project.md` rows: the shape above, the lookup rule, `jira-map`, the no-Backlog and Blocked notes.
   - § Conventions: Ticket ID (any listed key; the first is the prefix); JQL (`project in (<keys>)`, or `project = <key>` for one; a state filter is one `(project = K AND status = "<K's name>")` clause per key joined by `OR`, since the same name can mean different states in two projects); Write scope (keys starting any listed `<key>-`); set-state uses the map of the ticket's own key.
   - § `create-ticket`: the home key unless the user names another listed key; Backlog uses that key's map.
   - § Setup step 2 and 3: the rows per key, and `listJiraIssueTransitions` on a sample ticket of each project.
6. `agent-team/.claude/skills/chief-of-staff/setup.md` question 3: "the Linear team name, or the Jira project keys (one or more, comma separated; the first is the issue prefix)". Question 4 for `jira` takes the first key as the guess.
7. `agent-team/templates/project.md`: the `Tracker scope` hint says "the Jira project keys". `agent-team/docs/agents/trackers/README.md`: `<TEAM>` is "the Jira projects".

## Tests

Sized to `AGENTS.md` § Testing, one table per rule:

- `test_project_config.py`: one table over `project.md` texts for `jira_keys`, `jira_status` and `jira-map`: one key (today's file, same map and ids as before), two keys with a per-key map, two keys sharing the plain map, a per-key row left `TODO`, a first key that is not the prefix, a repeated key, two states sharing a name. One table for ids: `ticket_re` matches `ABC-1` and `DEF-1` and not `XYZ-1`; `branch_ticket_id` and `same_ticket_key` for a Jira key, the home key and a retired prefix.
- `test_cos_untracked_check.py` (or its existing table): a known `ABC-12` and an open PR on `feat/def-12-x` reports `DEF-12`.
- `test_setup_repo.py`: a two-key `jira` write gives the list in both rows and `TODO` rows for the second key; a prefix that is not the first key exits 2.
- `dashboard/api.test.ts`: two keys link both and build `project in (...)`; a session on `feat/def-12-x` lands on `DEF-12`.

## Proof

- `python3 -I -m pytest -q agent-team/scripts` passes.
- `node --test agent-team/scripts/dashboard/*.test.ts agent-team/scripts/dashboard/page/app.test.js mods/agent-gantt/hooks/*.test.ts` passes.
- `PROJECT_MD=<scratch two-key file> python3 agent-team/scripts/project_config.py jira-map` prints both maps; the one-key file prints today's map for its one key.

## Leaves out

- Keys with `_` on Jira Data Center (G24 in `docs/compatibility.md`) and subtasks, as the ticket says.
- A live Jira run: the adapter stays marked UNTESTED, and the acceptance "lists, moves and writes in both projects" is proven by the doc contract and the script tests, not a site.
- Non-Rovo Atlassian MCPs (WISE-504).
- Dashboard ticket titles and owners for Jira ids (it reads titles from GitHub only today).
- `Retired issue prefixes` for Jira: still GitHub only.
- A `Blocked` team state, and any reaction when a person moves a team ticket into an unmapped status.

## Calls I made

- **No `Blocked` row, and unmapped statuses are invisible to the team.** Blocking is already a link, and the team only moves tickets along six states; a person-set block is respected by leaving the ticket alone.
- **A project with one To Do category status can't be listed.** Backlog and Todo sharing a name would make every Todo ticket also a Backlog ticket, and the Backlog pick would start tickets no one marked ready. Asking a Jira admin for a second status is the safer cost.
- **A per-key map overrides the plain one per state, and an unset per-key row is an error.** Projects that share a workflow write one map; a half-filled map stops instead of silently borrowing the plain row.
- **The keys stay in the `Jira project key` row** (comma list in one backticked token, row name lengthened in the template) rather than a new row, so a one-key file is unchanged and the existing readers find the row.
- **The first key must equal `Issue identifier prefix`**, so the thread title, branch default and new-ticket project have one obvious home.
- **Per-key rows are named `Jira status K: S`**, not `Jira status (K): S`, because `setup_repo._put` cuts a key at ` (` and `value("Jira status: S")` matches by prefix; this form collides with neither.
- **`jira-map` is a CLI, not just a doc rule**, so agents get the per-key lookup and its checks from one place instead of reading tables by hand.
- **The `agent-gantt` mod is not changed**: its filed-ticket pattern already takes any key.
- **Number-to-id stays as is for the home key and retired prefixes**; only matches that carry a non-home Jira key keep that key.
