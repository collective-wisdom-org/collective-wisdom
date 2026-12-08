# WISE-522: Map a Jira ticket to its repo plan

Spec: `docs/superpowers/specs/2026-12-07-wise-522-jira-ticket-repo-mapping-design.md`. Follow its `## Change` items 1 to 4.

Tasks:

1. `agent-team/scripts/project_config.py`: `jira_repos`, `ticket_repo`, `rows_at`, `git_at` and `repo_facts`; `repo(rows=None)` and `target_branch(rows=None)` take rows like the other readers; the `ticket-repo` and `repo-facts` CLI calls (ticket JSON on stdin, exit 2 with the `repo:` or `BLOCKED:` line).
2. `agent-team/scripts/test_project_config.py`: one table for `ticket_repo` (standalone, subtask and config-error cases), one for `repo_facts` (the target's facts win, missing file, `Test` unset, `Repo` mismatch), one CLI test.
3. `agent-team/docs/agents/trackers/jira.md`: repo rows under § `project.md` rows, and a new § Ticket repo with the label, resolve order, blocked cases, subtask rule, the two CLI calls and which facts come from the target repo.
4. `agent-team/templates/project.md`: a short paragraph under the `jira` bullet of § Choosing a tracker.

Not in this plan: running children in another repo (WISE-523), subtasks as containers (WISE-524).

Verify:

- `python3.12 -I -m pytest -q agent-team/scripts/test_project_config.py`
- `python3.12 -I -m pytest -q agent-team/scripts`
- `shellcheck install.sh tag-release.sh agent-team/scripts/*.sh`, when shellcheck is installed
- CLI smoke: `echo '<ticket json>' | PROJECT_MD=<fixture> python3.12 agent-team/scripts/project_config.py ticket-repo`
