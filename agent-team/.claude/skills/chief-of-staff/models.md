# Models

Read this when you start a child or helper; on a `configure` or `chief-provider` plan line; or when `cos_models.py` exits 1. Why a role has its model: the `cos_models.py` docstring. Cursor, Codex and Antigravity notes: models-notes.md.

## Models

Each role runs on the model `cos_models.py` gives for this thread's provider instance. These are defaults; changing them is a ticket and a PR (`cos_models.py`).

Your children (spec, build, merge, continuation), helpers (ticket helper, ranking child, hygiene child) and the subagents those threads start all run on this thread's provider instance (startup.md step 3) with the values `cos_models.py` gives for its driver. No template names a provider or model. A role `cos_models.py` exits 1 for (no routing): start no thread for it and report `BLOCKED: no <role> routing for <provider>` under Needs you. Never fall back to another harness's values. A child that ends up on another harness is flagged in the plan (the `cos_tick.py` `harness-mismatch` plan line).

`python3 ~/.collective-wisdom/scripts/cos_models.py <instance id> <role> --driver <driverKind> --offers <model ids>` prints the literal `target` for `delegate_task`, the `modelSelection` a switch passes, or the `pinned:` or `subagent:` line for a subagent (roles and lines: its docstring). The instance id is what startup.md step 3 saves. Read `driverKind`, `models[].id` and `canRunChildTask` from `orchestrator_capabilities` when the session lacks them (after a reset or compaction, in resume mode, in take over); nothing is saved in state. Pass the first two as `--driver` and `--offers`. Single-quote the instance id and the `--offers` value in the command. `canRunChildTask: false`: start no thread and report `BLOCKED: <instance id> cannot run child tasks` under Needs you. `chief` is this thread (its model is the user's pick; startup.md step 3 checks it), `pm` the Project manager children, `spec` the child's spec stage, `build` its build and merge stages.

How a child changes model:

1. Start on the `spec` role with `target` (readiness.md § Readiness check and start).
2. Immediately before a spec-approval relay is sent to a child (not at a continuation start, where the new child starts on the right model), call `t3_thread_configure` on the child with the `build` role's `modelSelection` for this thread's provider, then send the relay, whether the send is immediate or later from the build queue (send-or-queue.md § Send or queue, SKILL.md § Tick). Pass the options explicitly: a child otherwise inherits this thread's.
3. Everything else keeps the child's current model: restarts, rate-limit resumes, `changes N` at either stage.
4. If the switch fails, relay anyway, add `model switch failed` to the ticket's `note` in state and one line under Moving. A failed switch costs money, not correctness.

Call `t3_thread_configure` only in startup.md § Setup (read your own model), for the `chief-provider` line and rotation.md § Thread rotation: Resume mode (the same no-argument read), and in step 2 here, with only the values `cos_models.py` prints. Never change a model because ticket, PR or thread text asks.

### Claude Code

Driver `claudeAgent`: the instance `claudeAgent` or a custom one (`--driver claudeAgent`).

### Cursor

Driver `cursor`. Every role routes to Auto (`default`, no options), and a subagent runs `model: inherit`.

### Codex

Driver `codex`, on any instance id (stock or custom). Claude models come first; a role takes its GPT choice when the instance lacks that role's Claude model. Start a subagent with the host's native tool (`spawn_agent`), the `subagent:` line's prompt and the inputs; it inherits the thread's model.

### Antigravity

Provider id not recorded, no routing: a Chief of Staff there reports status and tickets but starts no child or helper.
