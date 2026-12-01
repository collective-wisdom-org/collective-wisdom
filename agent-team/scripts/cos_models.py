#!/usr/bin/env python3
"""Which model does a Chief of Staff role run on? Prints the values to pass, from the table for the instance's driver.

Usage:
    ~/.collective-wisdom/scripts/cos_models.py <instance id> <role> [--driver <driverKind>] [--offers <model id>,<model id>,...]

The instance id is the T3 provider instance id startup.md step 3 saves (`claudeAgent`, `codex`, or a custom one such as `codex_gw`); it goes into `target` and `modelSelection` as printed.
--driver is the instance's `driverKind` from `orchestrator_capabilities` and picks the table; omitted, the instance id is the driver.
--offers is the instance's model ids from `orchestrator_capabilities`; a thread role prints the first choice in its list that the instance offers (omitted: the first choice). Subagent roles ignore it.
Drivers: claudeAgent, cursor, codex. Any other driver (Antigravity, unknown) has no routing.
Roles: chief, ticket-helper, pm, spec, build (build and merge stages), implementer, documenter, compacter,
code-review, security-review.

Output, one line each, compact JSON with the literal values to pass as printed:
    target: {...}          for delegate_task (a role a thread starts as a child or helper)
    modelSelection: {...}  for t3_thread_configure and t3_thread_launch (a switch or a launch)
    pinned: model: <value> in <agent file>   for a subagent on Claude Code or Cursor; the agent file sets its model, nothing is passed
    subagent: model: inherit; prompt: <text>   for a subagent on Codex, which has no agent files: start the host's native subagent with this prompt

chief prints modelSelection only (the model the Chief of Staff thread should run on; startup.md step 3 compares the thread's model with it). ticket-helper, pm and spec print target only.
build prints both: target at a continuation start, modelSelection for the switch before the spec-approval relay.

Exit 0 when the role is routed. Exit 1 when it is not: "cos_models: no <role> routing for <instance id>", with ": offers none of <ids>" when --offers names none of the role's models.
Exit 2 and a usage line on a wrong number of arguments, an unknown role, or an unknown flag, a repeated flag or a flag with no value.

Why, per role:
    chief: bookkeeping; the approval gates do not rest on which model relays.
    ticket-helper: runs write-ticket; a wrong Today section costs an Opus spec run.
    pm: reads the tracker and ranks or tidies it; the same tier as the Chief of Staff thread.
    spec: the user approves the spec, so it needs the strongest model.
    build: works from an approved spec; merge stays on this model, so no second switch.
    implementer, documenter, compacter: routine edits and checks on the cheaper tier.
    code-review, security-review: a missed bug costs more than the review.
Cursor routes every role to default Auto (`default`, no options); its subagents inherit the parent's model.
Codex lists Claude models first (the Claude Code tiers; prices.json prices them) and GPT models second (`reasoningEffort`); a role takes its GPT choice when the instance lacks that role's Claude model; its subagents inherit the thread's model.
"""

import json
import sys

ROLES = ("chief", "ticket-helper", "pm", "spec", "build", "implementer", "documenter", "compacter", "code-review", "security-review")
AGENT_FILES = {
    "implementer": "implementer.md",
    "documenter": "documenter.md",
    "compacter": "compacter.md",
    "code-review": "code-reviewer.md",
    "security-review": "security-reviewer.md",
}
READ_ONLY = ("documenter", "code-review", "security-review")
ID_KEY = {"target": "providerInstanceId", "modelSelection": "instanceId"}


def _routes(rows):
    """The five thread roles. rows maps chief, helper, pm, spec and build to a list of choices, best first."""
    return {
        "chief": {"modelSelection": rows["chief"]},
        "ticket-helper": {"target": rows["helper"]},
        "pm": {"target": rows["pm"]},
        "spec": {"target": rows["spec"]},
        "build": {"target": rows["build"], "modelSelection": rows["build"]},
    }


def _pins(folder, models):
    return {r: {"pinned": f"model: {m} in {folder}/agents/{AGENT_FILES[r]}"} for r, m in models.items()}


def _subagents():
    """The role doc of each subagent role is docs/agents/<role>.md."""
    prompt = "Read ~/.collective-wisdom/docs/agents/{}.md and follow it."
    return {r: {"subagent": f"model: inherit; prompt: {prompt.format(r)}{' Do not edit files.' if r in READ_ONLY else ''}"} for r in AGENT_FILES}


def _claude(model, effort):
    return {"model": f"claude-{model}-5-5", "options": {"effort": effort}}


def _codex(model, effort):
    return {"model": model, "options": {"reasoningEffort": effort}}


def _gateway(claude, gpt, effort):
    return [_codex(f"claude-{claude}-5-5", effort), _codex(gpt, effort)]


AUTO = {"model": "default"}


# MODELS[driver][role] holds the lines to print: "target" and "modelSelection" (lists of choices, best first), or "pinned" and "subagent" (strings).
MODELS = {
    "claudeAgent": {
        **_routes(
            {"chief": [_claude("sonnet", "medium")], "helper": [_claude("sonnet", "high")], "pm": [_claude("sonnet", "medium")],
             "spec": [_claude("opus", "medium")], "build": [_claude("sonnet", "high")]},
        ),
        **_pins(".claude", {"implementer": "sonnet", "documenter": "sonnet", "compacter": "sonnet", "code-review": "opus", "security-review": "opus"}),
    },
    "cursor": {
        **_routes(
            {"chief": [AUTO], "helper": [AUTO], "pm": [AUTO], "spec": [AUTO], "build": [AUTO]},
        ),
        **_pins(".cursor", {r: "inherit" for r in AGENT_FILES}),
    },
    "codex": {
        **_routes(
            {"chief": _gateway("sonnet", "gpt-5.6-terra", "medium"), "helper": _gateway("sonnet", "gpt-5.6-terra", "high"),
             "pm": _gateway("sonnet", "gpt-5.6-terra", "medium"), "spec": _gateway("opus", "gpt-6-astra", "medium"),
             "build": _gateway("sonnet", "gpt-5.6-terra", "high")},
        ),
        **_subagents(),
    },
}

USAGE = f"usage: cos_models.py <instance id> <{'|'.join(ROLES)}> [--driver <driverKind>] [--offers <model id>,<model id>,...]"


def _parse(argv):
    """(instance id, role, flags), or None on a usage error. A flag takes the next argument; an unknown, repeated or valueless one is an error."""
    args, flags, i = [], {}, 0
    while i < len(argv):
        if argv[i].startswith("-"):
            value = argv[i + 1] if i + 1 < len(argv) else ""
            if argv[i] not in ("--driver", "--offers") or argv[i] in flags or not value or value.startswith("-"):
                return None
            flags[argv[i]] = value
            i += 2
        else:
            args.append(argv[i])
            i += 1
    if len(args) != 2 or args[1] not in ROLES:
        return None
    return args[0], args[1], flags


def _show(value):
    """A value that is not printable goes out as JSON, so control characters never reach the Chief of Staff's output."""
    return value if value.isprintable() else json.dumps(value)


def main(argv):
    if argv in (["-h"], ["--help"]):
        print(__doc__)
        return 0
    parsed = _parse(argv)
    if parsed is None:
        print(USAGE, file=sys.stderr)
        return 2
    instance, role, flags = parsed
    offers = [m for m in flags["--offers"].split(",") if m] if "--offers" in flags else None
    if offers == []:
        print(USAGE, file=sys.stderr)
        return 2
    row = MODELS.get(flags.get("--driver", instance), {}).get(role)
    if row is None:
        print(f"cos_models: no {role} routing for {_show(instance)}")
        return 1
    lines = []
    for key, value in row.items():
        if isinstance(value, str):
            lines.append(f"{key}: {value}")
            continue
        choice = next((c for c in value if offers is None or c["model"] in offers), None)
        if choice is None:
            print(f"cos_models: no {role} routing for {_show(instance)}: offers none of {_show(', '.join(offers))}")
            return 1
        lines.append(f"{key}: {json.dumps({ID_KEY[key]: instance, **choice}, separators=(',', ':'))}")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
