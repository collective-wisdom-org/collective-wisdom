import importlib.util
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("cos_models", Path(__file__).with_name("cos_models.py"))
cos_models = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cos_models)


def pick(instance, model, options, key="providerInstanceId"):
    opts = f',"options":{options}' if options else ""
    return f'{{"{key}":"{instance}","model":"{model}"{opts}}}'


def claude(model, effort, key="providerInstanceId", instance="claudeAgent"):
    return pick(instance, f"claude-{model}-5-5", f'{{"effort":"{effort}"}}', key)


def auto(key="providerInstanceId"):
    return pick("cursor", "default", None, key)


def effort(instance, model, level, key="providerInstanceId"):
    return pick(instance, model, f'{{"reasoningEffort":"{level}"}}', key)


def thread_lines(role, instance, model, level):
    """Expected lines for a thread role on Codex: chief prints modelSelection, build both, the rest target."""
    target, selection = "target: " + effort(instance, model, level), "modelSelection: " + effort(instance, model, level, "instanceId")
    return {"chief": [selection], "build": [target, selection]}.get(role, [target])


def pins(provider_dir, models):
    names = ["implementer", "documenter", "compacter", "code-reviewer", "security-reviewer"]
    return [f"pinned: model: {m} in {provider_dir}/agents/{n}.md" for m, n in zip(models, names)]


SUBAGENTS = ["implementer", "documenter", "compacter", "code-review", "security-review"]
READ_ONLY = ("documenter", "code-review", "security-review")
# Each Codex thread role: its Claude choice, then its GPT choice.
CODEX = {
    "chief": [("claude-sonnet-5-5", "medium"), ("gpt-5.6-terra", "medium")],
    "ticket-helper": [("claude-sonnet-5-5", "high"), ("gpt-5.6-terra", "high")],
    "pm": [("claude-sonnet-5-5", "medium"), ("gpt-5.6-terra", "medium")],
    "spec": [("claude-opus-5-5", "medium"), ("gpt-6-astra", "medium")],
    "build": [("claude-sonnet-5-5", "high"), ("gpt-5.6-terra", "high")],
}
GPT = "gpt-5.6-terra,gpt-6-astra"
NONE = "cos_models: no {} routing for codex: offers none of gpt-5.5"

SHEET = [
    (["claudeAgent", "chief"], 0, ["modelSelection: " + claude("sonnet", "medium", "instanceId")]),
    (["claudeAgent", "ticket-helper"], 0, ["target: " + claude("sonnet", "high")]),
    (["claudeAgent", "pm"], 0, ["target: " + claude("sonnet", "medium")]),
    (["claudeAgent", "spec"], 0, ["target: " + claude("opus", "medium")]),
    (["claudeAgent", "build"], 0, ["target: " + claude("sonnet", "high"), "modelSelection: " + claude("sonnet", "high", "instanceId")]),
    (["cursor", "chief"], 0, ["modelSelection: " + auto("instanceId")]),
    (["cursor", "ticket-helper"], 0, ["target: " + auto()]),
    (["cursor", "pm"], 0, ["target: " + auto()]),
    (["cursor", "spec"], 0, ["target: " + auto()]),
    (["cursor", "build"], 0, ["target: " + auto(), "modelSelection: " + auto("instanceId")]),
    # A custom Claude Code instance takes the claudeAgent table under its own id; offers it lacks exit 1.
    (["claude_work", "spec", "--driver", "claudeAgent"], 0, ["target: " + claude("opus", "medium", instance="claude_work")]),
    (["claude_work", "spec", "--driver", "claudeAgent", "--offers", "claude-sonnet-5-5"], 1, ["cos_models: no spec routing for claude_work: offers none of claude-sonnet-5-5"]),
    (["nope", "implementer"], 1, ["cos_models: no implementer routing for nope"]),
    (["x", "spec", "--driver", "antigravity"], 1, ["cos_models: no spec routing for x"]),
]
SHEET += [(["claudeAgent", r], 0, [p]) for r, p in zip(SUBAGENTS, pins(".claude", ["sonnet"] * 3 + ["opus"] * 2))]
SHEET += [(["cursor", r], 0, [p]) for r, p in zip(SUBAGENTS, pins(".cursor", ["inherit"] * 5))]
for role, ((first, level), (second, _)) in CODEX.items():
    gw = ["--driver", "codex", "--offers", f"{first},claude-opus-5-5,claude-sonnet-5-5"]
    SHEET += [
        (["codex", role], 0, thread_lines(role, "codex", first, level)),
        (["codex_gw", role] + gw, 0, thread_lines(role, "codex_gw", first, level)),
        (["codex", role, "--offers", GPT], 0, thread_lines(role, "codex", second, level)),
        (["codex", role, "--offers", "gpt-5.5"], 1, [NONE.format(role)]),
    ]
for role in SUBAGENTS:
    prompt = f"subagent: model: inherit; prompt: Read ~/.collective-wisdom/docs/agents/{role}.md and follow it." + (" Do not edit files." if role in READ_ONLY else "")
    SHEET += [(["codex", role], 0, [prompt]), (["codex_gw", role, "--driver", "codex", "--offers", "gpt-5.5"], 0, [prompt])]


@pytest.mark.parametrize("args, code, lines", SHEET)
def test_routing_prints_the_table_values_for_the_driver_and_exits_1_when_nothing_is_routed(args, code, lines, capsys):
    assert cos_models.main(args) == code
    assert capsys.readouterr().out.splitlines() == lines


USAGE_ERRORS = [[], ["cursor"], ["cursor", "boss"], ["a", "spec", "x"], ["cursor", "spec", "--bogus", "x"], ["cursor", "spec", "--driver"],
                ["cursor", "spec", "--offers"], ["cursor", "spec", "--driver", "--offers", "x"], ["cursor", "spec", "--driver", "a", "--driver", "b"], ["cursor", "spec", "--offers", ","]]


def test_usage_errors_exit_2(capsys):
    assert [cos_models.main(a) for a in USAGE_ERRORS] == [2] * len(USAGE_ERRORS)
