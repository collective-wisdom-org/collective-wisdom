# WISE-503: Several Jira projects, each with its own status map: plan

Spec: `docs/superpowers/specs/2026-11-30-wise-503-multi-jira-projects-design.md`. Item numbers below are the spec's `Change` items.

## Tasks

1. `agent-team/scripts/project_config.py` (item 1): add `jira_keys`, `jira_status`, `jira_map`, `branch_ticket_id`, `same_ticket_key` and the `jira-map` CLI; `prefixes()` takes the other Jira keys; `tracker()` takes optional rows. Test: `agent-team/scripts/test_project_config.py`.
2. `agent-team/scripts/cos_untracked_check.py` and `agent-team/scripts/pm_hygiene.py` (item 2): use `branch_ticket_id`; dedup on `same_ticket_key`. Tests: `test_cos_untracked_check.py`, `test_pm_hygiene.py`.
3. `agent-team/scripts/setup_repo.py` (item 3): `tracker_scope` is a key list for `jira`, the first key must equal the prefix, `write` fills the keys row and per-key status rows. Test: `test_setup_repo.py`.
4. `agent-team/scripts/dashboard/` (item 4): a separate implementer; not in this plan's write scope.
5. `agent-team/docs/agents/trackers/jira.md` (item 5), only the sections the spec names.
6. `agent-team/.claude/skills/chief-of-staff/setup.md` (item 6): questions 3 and 4.
7. `agent-team/templates/project.md` and `agent-team/docs/agents/trackers/README.md` (item 7): wording for several Jira projects.

## Proof

- `python3 -I -m pytest -q agent-team/scripts`
- `shellcheck install.sh tag-release.sh agent-team/scripts/*.sh`
- `PROJECT_MD=<two-key file> python3 agent-team/scripts/project_config.py jira-map`
