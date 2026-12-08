# WISE-524 plan: Jira subtasks under stories

Spec: `docs/superpowers/specs/2026-12-07-wise-524-jira-subtasks-under-stories-design.md`. Follow its `## Change` items 1 to 8 in order.

Tasks:

1. `agent-team/scripts/pm_hygiene.py`: `ticket_id` reads `key` first, then `id`, then `number`; `labels_of` falls back to `fields.labels`.
2. `agent-team/scripts/cos_rank.py`: `parent_id` reads `fields.parent` and takes a parent object's `key` before `id`.
3. `agent-team/docs/agents/trackers/jira.md` and `jira-reference.md`: hierarchy, Containers line, operation notes, three open checklist lines.
4. `agent-team/.claude/skills/write-ticket/SKILL.md`: one Jira Placement bullet.
5. `agent-team/.claude/skills/project-manager/SKILL.md` and `reference.md`: containers in the ranking, the Done stories hygiene step, the Guardrails line, the `needsReported` row.
6. `agent-team/.claude/skills/chief-of-staff/readiness.md`: Jira container guard in the readiness check.
7. `agent-team/scripts/test_cos_rank_count.py`: one table on the Jira shapes.

Verify: `python3 -I -m pytest -q agent-team/scripts`, `shellcheck install.sh tag-release.sh agent-team/scripts/*.sh`, and `grep -rn -i "issuetype" agent-team` shows no step that edits `issuetype` to Subtask.
