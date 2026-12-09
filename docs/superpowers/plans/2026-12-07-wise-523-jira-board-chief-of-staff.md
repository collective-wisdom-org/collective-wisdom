# WISE-523: Jira board Chief of Staff plan

Spec: `docs/superpowers/specs/2026-12-07-wise-523-jira-board-chief-of-staff-design.md`. Follow its `## Change` items 1 to 6.

Tasks (1 first; 2 and 3 can then run in parallel; 4 last):

1. Core: `project_config.ticket_scope(entry)`; `cos_state.py` `repo` key (`start`, `set`, `show`, docstring); `cos_board.py` `resolve` (+ `test_cos_board.py`, two-repo fixture); tests for `ticket_scope` and the state key.
2. Merge-side scripts in the spec's table (`cos_head_check`, `cos_approve_pr`, `cos_review_check`, `cos_merge_wait`, `cos_merged_check`, `cos_ready_check`, `cos_brief`, `cos_route`, `cos_worktree_check`, `approval_policy auto`, `merge_pr.codeowners` optional `root`/`rows`), each using `ticket_scope`; one table-driven test that the ticket's `root` is the `gh.sh` cwd and its repo's target is read, and that a ticket with no `repo` is unchanged.
3. Dashboard: `api.ts` `repo` on `StatusRow` and the ticket repo's PR URL, `page/app.js` repo tag, tests.
4. Prose: the spec's Change item 6 files.

Verify:

- `python3.12 -I -m pytest -q agent-team/scripts`
- `node --test agent-team/scripts/dashboard/*.test.ts agent-team/scripts/dashboard/page/app.test.js mods/agent-gantt/hooks/*.test.ts`
- `shellcheck install.sh tag-release.sh agent-team/scripts/*.sh`, when installed
