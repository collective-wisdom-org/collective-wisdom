#!/usr/bin/env python3
"""Find the repo a Jira board ticket lands in, for a Chief of Staff that runs a board. Read only: writes nothing.

Usage:
    ~/.collective-wisdom/scripts/cos_board.py resolve [--next] <KEY> < {"ticket": ..., "projects": [...]}

stdin is one JSON object, so ticket text never touches a command line:
    {"ticket": {"key": "<KEY>", "labels": [...], "subtask": false, "parent": {"key": "...", "labels": [...]}},
     "projects": [<the project objects of t3_project_list, all pages merged>]}
The ticket is what `project_config.py ticket-repo` reads (`parent` only matters for a subtask). Its `key` must equal <KEY>.

resolve runs project_config.ticket_repo(), finds the one T3 project whose repositoryIdentity is the row's <owner>/<repo> (case
folded, projects with deletedAt left out, the identity helpers cos_peer.py uses), then reads that project's root checkout with
project_config.repo_facts(). Output, one line each:
    this-repo <KEY>                                         exit 0: the board has no `Jira repo:` rows; go on as today
    repo <KEY> <name> <owner/repo>                          exit 0, then
    fact root <path>, fact projectId <id>, fact target <branch>, fact branch_head <head>, fact test <cmd>, fact lint <cmd or none>,
    state: <JSON>                                           the value of the ticket's `repo` state key, for the start op
    blocked <KEY>: <reason>                                 exit 1: the repo: or BLOCKED: line of project_config, `no T3 project for
                                                            <owner/repo>` or `two T3 projects for <owner/repo>`
Exit 2: a bad call or unreadable input (also a T3 project whose root or id has control characters, repeated spaces or over 300 characters), one `cos_board: <what>` line on stderr, nothing on stdout.
Every printed text from the ticket (a label in a reason) is cut to one line of 300 characters with control characters as spaces.

--next adds `next:` lines (indented lines after the first belong to it) saying what to do with the line: fill the child task template
and pass target.projectId on exit 0, comment, add the agent-skip label and list the ticket under Needs you on exit 1. Exit 2 prints none.
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).absolute().parent))
import cos_peer  # noqa: E402
import project_config  # noqa: E402

KEY = re.compile(r"[A-Z][A-Z0-9]*-[0-9]+")
MAX_LEN = 300
CONTROL = re.compile("[\x00-\x1f\x7f-\x9f  ]+")

NEXT_OK = (
    "fill the child task template from the facts above (`<target>` is target, `<head>` is branch_head, the Repo line has root, test and lint), "
    "pass `target.projectId` = the projectId fact to delegate_task, and send the `state:` JSON as `repo` in the start op."
)
NEXT_THIS_REPO = "go on with the readiness check as today; pass no target.projectId and save no `repo`."
NEXT_BLOCKED = (
    "comment the reason on {key} and name the repo rows it could go to ({names}); `add-label` `agent-skip`; "
    "list it under Needs you as `{key}: <title>, no repo: <reason>`; don't start it. "
    "The slot goes to the next Todo ticket, and the report names this one once."
)


class Unreadable(Exception):
    pass


def clean(text):
    return CONTROL.sub(" ", " ".join(str(text).split()))[:MAX_LEN].strip()


def say_next(nxt, text):
    if nxt:
        print("next: " + text)


def read_input(key):
    try:
        data = json.loads(sys.stdin.read())
        ticket, projects = data["ticket"], data["projects"]
    except (ValueError, KeyError, TypeError):
        raise Unreadable("stdin is not a JSON object with ticket and projects")
    if not isinstance(ticket, dict) or not isinstance(projects, list):
        raise Unreadable("ticket must be an object and projects a list")
    if ticket.get("key") != key:
        raise Unreadable("the ticket on stdin is not " + key)
    parent = ticket.get("parent")
    if parent is not None and not isinstance(parent, dict):
        raise Unreadable("ticket parent must be an object")
    for who in (ticket, parent or {}):
        if who.get("labels") is not None and not (
            isinstance(who["labels"], list) and all(isinstance(l, str) for l in who["labels"])
        ):
            raise Unreadable("labels must be a list of strings")
    return ticket, projects


def blocked(key, why, nxt, names):
    print(f"blocked {key}: {clean(why)}")
    say_next(nxt, NEXT_BLOCKED.format(key=key, names=names or "none"))
    return 1


def resolve(key, nxt):
    ticket, projects = read_input(key)
    try:
        got = project_config.ticket_repo(ticket)
    except SystemExit as e:
        msg = str(e)
        if not msg.startswith("repo: "):
            raise Unreadable(msg)
        return blocked(key, msg[len("repo: "):], nxt, ", ".join(n for n, _ in project_config.jira_repos()[0]))
    if got is None:
        print(f"this-repo {key}")
        say_next(nxt, NEXT_THIS_REPO)
        return 0
    name, owner_repo = got
    names = ", ".join(n for n, _ in project_config.jira_repos()[0])
    hits = [
        p for p in projects
        if isinstance(p, dict) and not p.get("deletedAt") and (cos_peer.slug(p) or "").casefold() == owner_repo.casefold()
    ]
    if len(hits) != 1:
        return blocked(key, f"{'two' if hits else 'no'} T3 project{'s' if hits else ''} for {owner_repo}", nxt, names)
    p = hits[0]
    pid, where = p.get("id"), p.get("workspaceRoot")
    if not (isinstance(pid, str) and pid and isinstance(where, str) and Path(where).is_absolute()):
        raise Unreadable(f"the T3 project for {owner_repo} has no id or no absolute workspaceRoot")
    if clean(pid) != pid or clean(where) != where:  # the fact lines and the `state:` JSON must carry the same value
        raise Unreadable(f"the T3 project for {owner_repo} has a root or id with control characters, repeated spaces or over {MAX_LEN} characters")
    try:
        facts = project_config.repo_facts(where, owner_repo, key)
    except SystemExit as e:
        msg = str(e)
        if not msg.startswith("BLOCKED: "):
            raise Unreadable(msg)
        return blocked(key, msg[len("BLOCKED: "):], nxt, names)
    print(f"repo {key} {name} {owner_repo}")
    for label, val in (
        ("root", where), ("projectId", pid), ("target", facts["target"]), ("branch_head", facts["branch_head"]),
        ("test", facts["test"]), ("lint", facts["lint"] or "none"),
    ):
        print(f"fact {label} {clean(val)}")
    print("state: " + json.dumps({"name": name, "repo": owner_repo, "root": where, "projectId": pid}, separators=(",", ":")))
    say_next(nxt, NEXT_OK)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("resolve")
    r.add_argument("--next", action="store_true")
    r.add_argument("key")
    a = ap.parse_args(argv)
    try:
        if not KEY.fullmatch(a.key):
            raise Unreadable("bad ticket key")
        return resolve(a.key, a.next)
    except Unreadable as e:
        print(f"cos_board: {clean(e)}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
