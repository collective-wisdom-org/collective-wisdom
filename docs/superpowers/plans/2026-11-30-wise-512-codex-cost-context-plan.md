# WISE-512 plan: read ticket cost and context size from Codex sessions

Spec: `docs/superpowers/specs/2026-11-30-wise-512-codex-cost-context-design.md` (approved). Follow its `## Design` items 1 to 4 in order.

Tasks, each with its tests (AGENTS.md § Testing: one table per rule):

1. `agent-team/scripts/agent_usage.py`: `read_codex(home, failed)`, `--codex-home`, the Codex part of `ticket_line` and of the window report, `codex_context(home, session)`, docstring. Table test over sample rollout lines (token kinds, a repeated event, a null `info`, a model change between turns, an unpriced model, a partial last line) and a `--ticket` table with a fake Codex home (a priced model gives dollars, `gpt-*` gives `cost unknown`). `conftest.py` clears `CODEX_HOME` so no test reads the real `~/.codex`.
2. `agent-team/scripts/cos_rotation_check.py`: the Codex path in plain mode (`$CODEX_THREAD_ID`, else the newest fresh rollout of the root checkout), `COS_CODEX_HOME`, `--record-takeover` saves the size at once, docstring and the `RESET_MODES` comment. Table test for the Codex Chief of Staff line.
3. Docs: the `no_hands.py` docstring, `agent-team/docs/agents/chief-of-staff.md`, and `docs/compatibility.md` (the Codex cells of the usage and context rows, the No Hands cost cap note, G7, G8, G28), kept to the Codex sentences.

Nothing is checked against a live Codex run; the compatibility cells say so.

Verify: `python3 -I -m pytest -q agent-team/scripts` and `shellcheck install.sh tag-release.sh agent-team/scripts/*.sh`.
