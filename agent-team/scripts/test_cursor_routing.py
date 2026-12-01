"""Every model the Cursor routing names is priced, Auto included, and none is a Claude model (CW-272, CW-275, WISE-442)."""

import re
from pathlib import Path

import agent_usage
import cos_models

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / ".claude" / "skills"


def routed_models():
    """(where, model id) for each Cursor model: agent files, the cos_models.py Cursor routes, and cursor values in skills.

    `inherit` names no model (the parent's route is collected from cos_models.py), so it is dropped.
    """
    found = []
    for f in sorted((ROOT / ".cursor" / "agents").glob("*.md")):
        found += [(f.name, m) for m in re.findall(r"^model:\s*(\S+)", f.read_text(), re.M)]
    for role, row in cos_models.MODELS["cursor"].items():
        found += [(f"cos_models.py cursor {role}", c["model"]) for choices in row.values() if isinstance(choices, list) for c in choices]
        found += [(f"cos_models.py cursor {role}", m) for m in re.findall(r"model: (\S+)", row.get("pinned", ""))]
    for f in sorted(SKILLS.glob("**/*.md")):
        found += [(str(f.relative_to(ROOT)), m) for m in re.findall(r'[iI]nstanceId: "cursor", model: "([^"]+)"', f.read_text())]
    return [(where, m) for where, m in found if m != "inherit"]


def test_every_cursor_model_is_priced_and_none_is_claude():
    found = routed_models()
    assert {m for _, m in found} >= {"default"}  # the collection found the routing, not nothing
    for where, model in found:
        assert agent_usage.family(model) in agent_usage.PRICES, f"{where}: no price for {model}"
        assert "claude" not in model, f"{where}: Claude model {model} on Cursor"
