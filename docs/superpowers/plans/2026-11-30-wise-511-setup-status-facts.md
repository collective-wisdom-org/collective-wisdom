# WISE-511 plan: fill first setup from status facts

Spec: `docs/superpowers/specs/2026-11-30-wise-511-setup-status-facts-design.md`. Follow its `## Change` items 1 to 5 in order.

Tasks:

1. `agent-team/scripts/setup_repo.py`: split `_origin(d)` out of `facts()`; `cmd_write` fills `repo`, `host` and `target` from it on a first setup or a repair; `_check_worktree` and the `--next` read fall back to the origin target; docstring.
2. `agent-team/scripts/test_setup_repo.py`: one table for the fill rule (origin HEAD `dev`, an answer that overrides, an origin that is not a GitHub URL).
3. `agent-team/.claude/skills/chief-of-staff/setup.md`: `write` fills repo, host and target; rewrite question 2 so `none` is clear.
4. `agent-team/.claude/skills/chief-of-staff/startup.md`: full `top` op in step 3, the shorthand defined in § State rebuild, the `none` explanation in § User settings check step 3.
5. `agent-team/.claude/skills/chief-of-staff/SKILL.md`: one sentence defining the `top` op shorthand.

Verify: `python3 -I -m pytest -q agent-team/scripts`.
