# WISE-505 plan: Codex role routing

Spec: `docs/superpowers/specs/2026-11-30-wise-505-codex-role-routing-design.md` (approved).

## Task 1: `cos_models.py` and its test

- Add `--driver` and `--offers` (spec § 1), keep `claudeAgent` and `cursor` output byte-identical for calls without flags.
- Thread-role rows become preference lists of `{model, options}`; the instance id (first positional) goes into `providerInstanceId` / `instanceId`; the driver (default: the instance id) picks the table.
- Add the `codex` table (spec § 2) and the `subagent:` line for the five subagent roles.
- Update the docstring (usage, drivers, exit codes).
- `test_cos_models.py`: one table-driven test per spec § 5; `test_cursor_routing.py` adjusted only if the row shape needs it.
- Done when: `python3 -I -m pytest -q agent-team/scripts` passes.

## Task 2: prose and docs

- `models.md`, `models-notes.md`, `startup.md` step 3, `ship-loop/SKILL.md` § Models, `agent-team/docs/agents/chief-of-staff.md`, `docs/compatibility.md` (spec §§ 3 and 4).
- Plain sentences, no em dashes. Do not name any client.
