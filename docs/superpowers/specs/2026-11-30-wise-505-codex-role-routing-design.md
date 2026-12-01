# WISE-505: Route Chief of Staff roles on Codex, including custom provider instances

**Status:** Shipped
**Ticket:** [#505](https://github.com/collective-wisdom-org/collective-wisdom/issues/505)
**Shipped:** in PR #518, with differences: [as-built](../as-built/2026-11-30-wise-505-codex-role-routing-as-built.md)

## Goal

A Chief of Staff on Codex starts its children, helpers and subagents on its own provider instance, whether that is the stock `codex` instance or a custom one such as an AI gateway's `codex_<name>`. The same fix covers a custom `claudeAgent` or `cursor` instance.

## Today

Facts from main at `4f37121`.

- `agent-team/scripts/cos_models.py <provider> <role>` looks up `MODELS[provider]`, which has only `claudeAgent` and `cursor`. The provider string is both the table key and the id written into `target.providerInstanceId` and `modelSelection.instanceId`. Any other provider exits 1 with `cos_models: no <role> routing for <provider>`.
- `startup.md` step 3 reads the provider from `t3_thread_configure`, which returns the T3 provider instance id, and saves it as `chiefProvider.provider`. A custom instance (`codex_<name>`) therefore has no table even when its driver is `codex`, and a custom `claudeAgent` instance (say `claude_work`) has the same gap.
- `cos_tick.py` prints `harness-mismatch` when a child's `thread.providerInstanceId` differs from `chiefProvider.provider`. Both are instance ids, so a child started on the Chief of Staff's own instance never trips it. No change needed there.
- `orchestrator_capabilities` lists each instance with `providerInstanceId`, `driverKind`, `models` (each with its `options`) and `canRunChildTask`. On this machine the stock `codex` instance is disabled and lists no models.
- Model ids differ by instance. The stock Codex model cache (`~/.codex/models_cache.json`) lists `gpt-6-astra`, `gpt-5.6-sol`, `gpt-5.6-terra`, `gpt-5.6-luna` and `gpt-5.5`, each with `low`, `medium` and `high` reasoning among its levels. The gateway instance in the ticket offered `claude-sonnet-5-5`, `claude-opus-5-5`, GPT and Gemini models, all with a `reasoningEffort` option. `_claude()` passes `effort`, the `claudeAgent` option name.
- Subagents come from `.claude/agents` and `.cursor/agents`. Codex has neither. `ship-loop` § Models has a Fallback (a general subagent, prompt `Read ~/.collective-wisdom/docs/agents/<role doc>.md and follow it.`, plus `Do not edit files.` for the three reviewers), but nothing says Codex uses it.
- `test_cos_models.py` asserts `codex spec` exits 1. `test_cursor_routing.py` walks `cos_models.MODELS["cursor"]` rows for model ids.
- `docs/compatibility.md`: the Codex column says ship loop child threads are not supported (no routing, G2); G2 says no Codex run is recorded; G4 says Codex subagents are untested.

## Design

### 1. `cos_models.py`: table by driver, instance id passed through

New usage:

```
cos_models.py <instance id> <role> [--driver <driverKind>] [--offers <model id>,<model id>,...]
```

- `--driver` picks the table. Omitted, the driver is the instance id, so today's calls (`cos_models.py claudeAgent spec`) print what they print now.
- The instance id, never the driver, goes into `target.providerInstanceId` and `modelSelection.instanceId`.
- Each thread role holds a preference list of `{model, options}` choices, best first. `claudeAgent` and `cursor` keep one choice each, the values they have now.
- `--offers` is the instance's model ids from `orchestrator_capabilities`. Given, the script prints the first choice the instance offers. None offered: exit 1 with `cos_models: no <role> routing for <instance id>: offers none of <ids>`. Omitted, it prints the first choice.
- Subagent roles ignore `--offers`.
- Unknown driver: exit 1 with the line it prints today (`cos_models: no <role> routing for <instance id>`).

### 2. The Codex table

Thread roles, option name `reasoningEffort`. The Claude choice comes first, then a GPT one.

| Role | First choice | Second choice |
|---|---|---|
| chief, pm | `claude-sonnet-5-5`, `medium` | `gpt-5.6-terra`, `medium` |
| ticket-helper, build | `claude-sonnet-5-5`, `high` | `gpt-5.6-terra`, `high` |
| spec | `claude-opus-5-5`, `medium` | `gpt-6-astra`, `medium` |

Subagent roles (implementer, documenter, compacter, code-review, security-review) print one line in place of `pinned:`:

```
subagent: model: inherit; prompt: Read ~/.collective-wisdom/docs/agents/<role doc>.md and follow it.
```

with ` Do not edit files.` appended for documenter, code-review and security-review. The role docs are `implementer.md`, `documenter.md`, `compacter.md`, `code-review.md` and `security-review.md`, the same list as `ship-loop` § Models Fallback.

### 3. Chief of Staff prose

- `models.md` § Models: how to call `cos_models.py`. The instance id is the one startup.md step 3 saves. Pass `--driver` and `--offers` from that instance's `orchestrator_capabilities` entry (`driverKind`, `models[].id`), read once per thread, as T3 already asks before the first `delegate_task`. An instance with `canRunChildTask: false` starts nothing: `BLOCKED: <instance id> cannot run child tasks` under Needs you. An exit 1 stays `BLOCKED: no <role> routing for <provider>`.
- `models.md` § Codex and Antigravity splits. § Codex: driver `codex`, any instance id. Claude models first, GPT when the instance has no Claude ones. Subagents start with the host's native subagent tool (`spawn_agent` on Codex) using the `subagent:` line's prompt and inherit the thread's model. § Antigravity: unchanged, no routing.
- `startup.md` step 3: compare the thread's model with the `chief` role printed with `--driver` and `--offers`. The `chiefProvider` shape does not change.
- `models-notes.md` § Codex: why Claude comes first (the same tiers as Claude Code, and `prices.json` prices Claude, so `agent_usage.py` and the No Hands cost cap work; a GPT ticket is `cost unknown`), why the GPT picks, and that reviewers inherit the build model on Codex.
- `ship-loop/SKILL.md` § Models: one sentence. On Codex, start subagents with the `subagent:` line from `cos_models.py codex <role>`; they inherit the thread's model.
- `agent-team/docs/agents/chief-of-staff.md`: the line saying Codex starts no children becomes Codex routes like the others; Antigravity starts none.

### 4. `docs/compatibility.md`

- Codex column: Ship loop child threads and Subagents become 🟡 partial, routed but no recorded run (G2, G4).
- G2: routing exists since WISE-505; a Codex run from spec to merge is still unrecorded.
- G4: Codex subagents run from the role doc as prompt, with no read-only enforcement; untested.

### 5. Tests

`test_cos_models.py`, still one table-driven test:

- Codex rows for every role, on `codex` and on a custom instance with `--driver codex`. The custom rows check that the instance id lands in `target` and `modelSelection`.
- An `--offers` row with only GPT ids picks the GPT choice.
- An `--offers` row with none of the choices exits 1 with the new line.
- A custom `claudeAgent` instance (`claude_work --driver claudeAgent`) is routed.
- Drop the `codex spec` exits-1 row and keep an unknown-driver row.

`test_cursor_routing.py` keeps reading the Cursor choices after the shape change.

## Builds

- `agent-team/scripts/cos_models.py`
- `agent-team/scripts/test_cos_models.py`
- `agent-team/scripts/test_cursor_routing.py` (only if the row shape change needs it)
- `agent-team/.claude/skills/chief-of-staff/models.md`
- `agent-team/.claude/skills/chief-of-staff/models-notes.md`
- `agent-team/.claude/skills/chief-of-staff/startup.md`
- `agent-team/.claude/skills/ship-loop/SKILL.md`
- `agent-team/docs/agents/chief-of-staff.md`
- `docs/compatibility.md`

## Leaves out

- The live trial (a ticket from spec to merge under a Codex Chief of Staff, recorded under Runs). A Chief of Staff runs from the machine install, which follows `main`, so the trial can only run after this PR merges. It stays open under G2, and the PR's Not proven list names it.
- Cost and context size on Codex (#506), and pricing GPT models.
- Antigravity routing.
- Codex agent files or a Codex `readonly` setting for reviewers.
- Storing the driver or offered models in state.

## Calls I made

- **Reviewers on Codex run on the thread's model, not Opus.** I could not confirm that Codex's `spawn_agent` takes a model, so code and security review inherit the build model (Sonnet on a gateway). That is weaker than Opus on Claude Code. A later ticket can pin them once the native tool's model argument is confirmed.
- **The trial run is left to after merge** (see Leaves out), although the ticket's scope lists it.
- **Claude before GPT on Codex.** It keeps the Claude Code tiers and keeps the cost cap working on a gateway. The stock instance, which offers no Claude models, falls through to GPT.
- **The GPT tiers are a guess from names.** `gpt-6-astra` stands in for Opus, and `gpt-5.6-terra` (the middle of sol, terra and luna) for Sonnet. Nothing on this machine documents their relative strength. Changing them later is a one-line table edit.
- **`reasoningEffort` with `medium` and `high` only.** Every listed Codex model offers both. The gateway in the ticket named this option. The stock instance is assumed to use the same name, since T3's Codex driver defines it.
- **A missing model blocks rather than falling back to the instance default.** Exit 1 means the Chief of Staff reports `BLOCKED: no <role> routing ...` and starts nothing for that role. That follows the rule never to guess a harness's values.
- **`--offers` is optional.** Without it the first choice prints, so existing call sites and tests keep working.
- **No state change.** The driver and offered models are read from `orchestrator_capabilities` each time they are needed, so `cos_state.py` and `cos_tick.py` stay as they are.

## Acceptance

- `cos_models.py codex <role>` and `cos_models.py codex_gw <role> --driver codex --offers claude-sonnet-5-5,claude-opus-5-5` print a `target` or `modelSelection` naming that instance for every thread role, and a `subagent:` line for every subagent role.
- `cos_models.py codex <role> --offers gpt-5.6-terra,gpt-6-astra` picks the GPT choice. `--offers gpt-5.5` exits 1.
- `cos_models.py claudeAgent <role>` and `cos_models.py cursor <role>` print what they print on main.
- `python3 -I -m pytest -q agent-team/scripts` passes.
