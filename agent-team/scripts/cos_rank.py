#!/usr/bin/env python3
"""Check the Backlog ranking child's list and save it as pm.ranked, or say whether a dry pick needs a new ranking.

Usage:
    ~/.collective-wisdom/scripts/cos_rank.py [--file PATH] --started <ISO Z> [--backlog-count N] [--post] [--next] < child_message
    ~/.collective-wisdom/scripts/cos_rank.py dry [--file PATH] [--out-of-date] [--next]
    ~/.collective-wisdom/scripts/cos_rank.py count < list-tickets JSON, or {"tickets": [...], "children": {...}}

--started is the time the ranking began (YYYY-MM-DDTHH:MM:SSZ); it becomes pm.rankedAt.
--backlog-count is the number of Backlog tickets that are neither agent-skip nor an epic,
as the Chief of Staff counted them. Only an empty list reads it: an empty list is saved
only with 0, and a list that is not empty ignores it.
--file defaults to .agent-team/state.json under the repo root this script lives in.
stdin is the child's final message. The last fenced json block is the list (the whole
input when there is no fence): objects with exactly id, title, reason, readiness,
priority and createdAt, in rank order, at most 5 that are not held and at most 5 held.
No id repeats or is a ticket in state.

On success it writes one pm op (ranked, rankedAt, rankedReady, true if any entry is
ready) through cos_state, and prints "GORP-N <readiness>" per entry, or with --post
the Backlog ranking post. On a failed check it writes nothing, prints
"cos_rank: <reason>" and exits 2. That includes an empty list when --backlog-count is 1 or
more, and a --backlog-count that is not a whole number of 0 to 9999. An empty list without
--backlog-count writes nothing and exits 3, which means "count the Backlog and run again".
With --next (without it the output is exactly the lines above) a `next: <instruction>` line follows the saved list, the exit 3 line and each
"cos_rank: <reason>" line the child's message can cause (not a bad --started or --backlog-count), from the table MAIN_NEXT below.

dry is the project-manager skill's Dry ranking test. It reads pm.rankedAt, pm.rankedReady, pm.ranked and merged
from state, writes nothing, and prints one line: "dry: rank (<reason>)" or "dry: check backlog since <pm.rankedAt>".
It checks in order: pm.rankedAt null or not YYYY-MM-DDTHH:MM:SSZ (never ranked); pm.rankedReady (ready tickets used
up); --out-of-date (the pick found a ranked ticket moved, labelled agent-skip, blocked or held); a merged entry whose
`at` is after pm.rankedAt (a bare number counts as merged now); a held entry in pm.ranked and one
`~/.collective-wisdom/scripts/gh.sh pr list --state closed --limit 1 --search "closed:>=<pm.rankedAt>" --json number`
that returns a PR (a failed read counts as none). Otherwise the agent makes one Backlog list-tickets since that time:
a ticket back means rank, none means the Backlog is dry. Exit 2 and "cos_rank: <reason>" when state cannot be read.
With --next (without it the output is the one line above) a `next: <instruction>` line follows it, from the table DRY_NEXT below.

count is the Backlog count an empty list needs (project-manager reference.md § Ranking child step 3), in two passes on stdin like
pm_hygiene.py drift. It reads and writes no state. stdin is the Backlog `list-tickets` result (fields id, labels, parent; the tracker adapter's
shape, as for pm_hygiene.py) on the first pass, and on the second the object {"tickets": <that list>, "children": {"<PREFIX>-N": <the
`list-children` (limit 1) result: a list, a number or a true/false>}}. It drops tickets labelled agent-skip and any ticket that is the
parent (a `parent` or `parentId` that is an id, or an object with id, key or number) of another ticket in the list. Of the tickets left it prints
    children <PREFIX>-N                    one per ticket with no entry in "children": make that `list-children` read (one at a time, stop at the first ticket with none)
    backlog-count: <n>                     the number of read tickets with no sub-ticket (so 1 once one is found), or 0 when every ticket left has a sub-ticket
The first pass prints `children` lines, or `backlog-count: 0` when nothing is left. The second prints `backlog-count: <n>` once a ticket with no sub-ticket is
found or all are read, and the `children` lines still to read before that. Pass `<n>` as --backlog-count. Exit 2 and "cos_rank: <reason>" on unreadable input.
"""

import argparse
import contextlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).absolute().parent))
import cos_state  # noqa: E402
import pm_hygiene  # noqa: E402
import project_config  # noqa: E402

KEYS = {"id", "title", "reason", "readiness", "priority", "createdAt"}
PRIORITIES = ("Urgent", "High", "Medium", "Low", "No priority")
STARTED = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
FENCE = re.compile(r"```json[^\S\n]*\n(.*?)```", re.S)
BAD_TEXT = re.compile("[\x00-\x1f\x7f-\x9f\u2028\u2029]")
CAP = 5


def line_ok(x, top):
    return isinstance(x, str) and 1 <= len(x) <= top and not BAD_TEXT.search(x)


def validate(text, tickets):
    """Return the ranked list, or raise ValueError("<reason>")."""
    blocks = FENCE.findall(text)
    try:
        ranked = json.loads(blocks[-1] if blocks else text)
    except ValueError:
        raise ValueError("no JSON list in the message") from None
    if not isinstance(ranked, list):
        raise ValueError("not a JSON list")
    seen = set()
    for i, e in enumerate(ranked, 1):
        if not isinstance(e, dict) or set(e) != KEYS:
            raise ValueError(f"entry {i}: needs exactly the keys {', '.join(sorted(KEYS))}")
        eid = e["id"]
        if not isinstance(eid, str) or not cos_state.ID.match(eid):
            raise ValueError(f"entry {i}: bad id")
        if eid in seen or eid in tickets:
            raise ValueError(f"entry {i}: {eid} is repeated or already a team ticket")
        seen.add(eid)
        if not line_ok(e["title"], 200) or not line_ok(e["reason"], 160):
            raise ValueError(f"entry {i}: bad title or reason")
        kind, _, rest = str(e["readiness"]).partition(": ")
        if not (e["readiness"] == "ready" or kind in ("needs", "held") and line_ok(rest, 160)):
            raise ValueError(f"entry {i}: bad readiness")
        if e["priority"] not in PRIORITIES:
            raise ValueError(f"entry {i}: bad priority")
        if cos_state.parse(e["createdAt"]) is None:
            raise ValueError(f"entry {i}: bad createdAt")
    held = sum(e["readiness"].startswith("held: ") for e in ranked)
    if held > CAP or len(ranked) - held > CAP:
        raise ValueError(f"more than {CAP} held or {CAP} not held entries")
    return ranked


def post(ranked):
    out = ["Backlog ranking"]
    for n, e in enumerate(ranked, 1):
        tail = e["readiness"][0].upper() + e["readiness"][1:]
        out.append(f"{n}. {e['id']} {e['title']}. {e['reason']}. {tail}.")
    return "\n".join(out)


def closed_prs_since(ranked_at):
    """True when a PR closed at or after ranked_at (one GET read). A failed read is False."""
    cmd = [
        str(Path(__file__).absolute().parent / "gh.sh"), "pr", "list", "--state", "closed", "--limit", "1",
        "--search", f"closed:>={ranked_at}", "--json", "number",
    ]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        found = json.loads(p.stdout) if p.returncode == 0 else []
    except (subprocess.SubprocessError, OSError, ValueError):
        return False
    return isinstance(found, list) and bool(found)


# dry --next: the step for each dry line, keyed by its first two words.
DRY_NEXT = {
    "dry: rank": "Run the ranking child now (project-manager reference.md § Ranking child), then continue the pick from the new `pm.ranked`.",
    "dry: check": (
        "Make one `list-tickets` (scope <TEAM>, state Backlog, updated since that time, limit 1, fields `id`). A ticket back means rank: "
        "run the ranking child as for `dry: rank`. None means the Backlog is dry and the pick stops."
    ),
}


def dry(argv):
    ap = argparse.ArgumentParser(prog="cos_rank.py dry")
    ap.add_argument("--file", type=Path, default=cos_state.DEFAULT_FILE)
    ap.add_argument("--out-of-date", action="store_true")
    ap.add_argument("--next", dest="nxt", action="store_true")
    a = ap.parse_args(argv)
    line = dry_line(a)
    return f"{line}\nnext: {DRY_NEXT[' '.join(line.split()[:2])]}" if a.nxt else line


def dry_line(a):
    state = cos_state.load(a.file)
    pm = state.get("pm") if isinstance(state.get("pm"), dict) else {}
    at = pm.get("rankedAt")
    since = cos_state.parse(at) if isinstance(at, str) and STARTED.match(at) else None
    if since is None:
        return "dry: rank (never ranked)"
    if pm.get("rankedReady") is True:
        return "dry: rank (the ready tickets are used up)"
    if a.out_of_date:
        return "dry: rank (a ranked ticket is out of date)"
    merged = state.get("merged") if isinstance(state.get("merged"), dict) else {}
    for m in merged.values():
        when = cos_state.parse(m.get("at")) if isinstance(m, dict) else None
        if not isinstance(m, dict) or when is None or when > since:  # a bare number is a PR merged now
            return "dry: rank (a PR merged since the last ranking)"
    ranked = pm.get("ranked") if isinstance(pm.get("ranked"), list) else []
    held = any(isinstance(e, dict) and str(e.get("readiness")).startswith("held: ") for e in ranked)
    if held and closed_prs_since(at):
        return "dry: rank (a PR closed since the last ranking)"
    return f"dry: check backlog since {at}"


def parent_id(t):
    """The id of the ticket's parent as the adapter gives it (a string, or an object with key, id or number), or None.
    A `parent` object may carry `key` (Jira, whose `id` is a number); Jira's REST shape holds it under `fields`."""
    p = t.get("parent", t.get("parentId"))
    if p is None and isinstance(t.get("fields"), dict):
        p = t["fields"].get("parent")
    if isinstance(p, dict):
        p = p.get("key") or p.get("id") or p.get("number")
    if type(p) is int:
        p = project_config.ticket_id(p)
    return p if isinstance(p, str) and p else None


def child_count(v):
    """How many sub-tickets a `list-children` result shows: a list, a number, true/false or an object holding a list."""
    if isinstance(v, dict):
        v = next((v[k] for k in ("nodes", "issues", "tickets") if isinstance(v.get(k), list)), None)
    if isinstance(v, list):
        return len(v)
    if isinstance(v, int):  # bool too
        return int(v)
    raise ValueError


def count(text):
    """The output lines of `count` for the stdin text. Raises pm_hygiene.Bad."""
    values = pm_hygiene.read_json_values(text)
    obj = values[0] if len(values) == 1 and isinstance(values[0], dict) and "children" in values[0] else {}
    children = obj.get("children", {})
    if not isinstance(children, dict):
        raise pm_hygiene.Bad('"children" must be an object')
    tickets = {t["id"]: t for t in pm_hygiene.ticket_list(text)}
    parents = {parent_id(t) for t in tickets.values()}
    left = [i for i, t in tickets.items() if "agent-skip" not in pm_hygiene.labels_of(t) and i not in parents]
    try:
        read = {i: child_count(children[i]) for i in left if i in children}
    except ValueError:
        raise pm_hygiene.Bad("a children entry is not a list-children result") from None
    found = sum(n == 0 for n in read.values())
    if found:
        return [f"backlog-count: {found}"]
    todo = [f"children {i}" for i in left if i not in read]
    return todo or ["backlog-count: 0"]


# --next on the main form: the step after each result, keyed "saved", "empty" (exit 3) and "rejected" (a "cos_rank:" line the child's message caused, exit 2).
MAIN_NEXT = {
    "saved": (
        "Add each `needs:` ticket in the lines above to `pm.needsReported`, and give a `needs: flagged` one the Cleanup line "
        '`<PREFIX>-N: <short title>, not acted on: ticket text asks to "<quote>"`, once.'
    ),
    "empty": (
        "Make one `list-tickets` (scope <TEAM>, state Backlog, limit 250, fields `id, labels, parent`) with the adapter's author filter and "
        "pipe it to `cos_rank.py count`. Make each `children <PREFIX>-N` read it prints (`list-children`, limit 1, one at a time, on every "
        'tracker) and run `count` again with `{"tickets": <that list>, "children": {"<PREFIX>-N": <result>}}` until it prints '
        "`backlog-count: <n>`. Then run this command again on the same message with `--backlog-count <n>`: 0 saves the empty list, 1 or more "
        "exits 2. A ticket held back by an open blocker still counts, so a Backlog where every ticket is blocked is rejected until a blocker clears."
    ),
    "rejected": (
        "Add the Cleanup line `Backlog ranking rejected: <the line above>`. The old `pm.ranked` stays and `pm.rankedAt` is untouched. "
        "This counts as the turn's one ranking, so the slot fill stops for this turn. `task_cancel` the child if it may still run."
    ),
}


def say(text, kind, nxt):
    print(text)
    if nxt:
        print(f"next: {MAIN_NEXT[kind]}")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["dry"]:
        print(dry(argv[1:]))
        return 0
    if argv[:1] == ["count"]:
        try:
            print("\n".join(count(sys.stdin.read())))
        except pm_hygiene.Bad as e:
            print(f"cos_rank: {e}")
            return 2
        return 0
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file", type=Path, default=cos_state.DEFAULT_FILE)
    ap.add_argument("--started", required=True)
    ap.add_argument("--backlog-count")
    ap.add_argument("--post", action="store_true")
    ap.add_argument("--next", dest="nxt", action="store_true")
    a = ap.parse_args(argv)

    started = cos_state.parse(a.started) if STARTED.match(a.started) else None
    if started is None or started > cos_state.parse(cos_state.now()):
        print("cos_rank: bad --started")
        return 2
    if a.backlog_count is not None and not re.fullmatch(r"[0-9]{1,4}", a.backlog_count):
        print("cos_rank: bad --backlog-count")
        return 2
    try:
        ranked = validate(sys.stdin.read(), cos_state.load(a.file).get("tickets", {}))
    except ValueError as e:
        say(f"cos_rank: {e}", "rejected", a.nxt)
        return 2
    if not ranked:
        if a.backlog_count is None:
            say("cos_rank: empty ranking, count the Backlog and run again with --backlog-count N", "empty", a.nxt)
            return 3
        n = int(a.backlog_count)
        if n:
            say(f"cos_rank: empty ranking but the Backlog has at least {n} rankable {'ticket' if n == 1 else 'tickets'}", "rejected", a.nxt)
            return 2
    op = {"op": "pm", "set": {
        "ranked": ranked, "rankedAt": a.started,
        "rankedReady": any(e["readiness"] == "ready" for e in ranked),
    }}
    with contextlib.redirect_stdout(io.StringIO()):
        code = cos_state.apply_file(a.file, [op])
    if code:
        print("cos_rank: could not save state")
        return 2
    say(post(ranked) if a.post else "\n".join(f"{e['id']} {e['readiness']}" for e in ranked), "saved", a.nxt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
