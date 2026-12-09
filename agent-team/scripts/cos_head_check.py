#!/usr/bin/env python3
"""The head check for a merge approval: did the PR head move, or does the PR now conflict?

Usage:
    ~/.collective-wisdom/scripts/cos_head_check.py <PREFIX>-N [--file STATE] [--no-approval] [--prs FILE] [--next]

Read only: writes, comments and sends nothing. Reads the ticket's `pr` and `headSha` from .agent-team/state.json
(under the repo root unless --file is given), `~/.collective-wisdom/scripts/gh.sh pr view <pr> --json
headRefOid,mergeable` (--prs FILE reads {"<N>": <that JSON>} instead; tests do) and, only when the PR conflicts,
`Review after conflict resolution` from project.md on origin/<target> (project_config.review_after_conflict()).
A ticket with a `repo` in state is read in that repo: its root is the cwd of gh.sh, and its `Merge target branch` and the setting are its own
(project_config.ticket_scope). A ticket with none reads this repo, as before.
Prints the relay to send (none for `ok`), then a last line, exit 0:
    head-check: ok                         (head unchanged, not conflicting)
    head-check: moved <old> <new>          (short SHAs; withdraw the approval, send the relay to the build lane)
    head-check: conflict keep              (head unchanged, conflicting, setting off: keep the approval, send the
                                           relay, which carries it, to the merge lane)
    head-check: conflict stand             (setting off, no approval to carry: reviews stand; send the relay, which
                                           carries none, to the merge lane)
    head-check: conflict withdraw          (setting on, with or without --no-approval: send the relay, which carries
                                           none, to the build lane)
A failed read of `Review after conflict resolution` counts as `on` (`conflict withdraw`). Exit 2 prints "head-check: cannot <what>" when
the state is unreadable, a gh read fails, or the merge target branch is missing or unusable.
--no-approval is for a ticket with no approval to carry (`approve N` on `awaiting-review`, a MERGE READY conflict).
The ticket's `noApproval: true` in state does the same for a merge-lane run that carries none. With either, a
conflict under `off` is `conflict stand`, never `conflict keep`; under `on` it is `conflict withdraw`.
--next (without it the output is exactly the lines above): after the last line (and after `head-check: cannot <what>`, exit 2) print
`next: <instruction>` from the table NEXT below. The relay before the last line is the text to send and has none.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).absolute().parent))
from app_root import root  # noqa: E402
import project_config  # noqa: E402

ROOT = root()
GH = str(Path(__file__).absolute().parent / "gh.sh")
FULL_SHA = re.compile(r"[0-9a-f]{40}")
TICKET = project_config.ticket_re()
MOVED = (
    "CHIEF OF STAFF: the PR head moved from {old} to {new} after the user approved. Re-check the reviews per "
    "ship-loop § Phases, 4. Security review (run ~/.collective-wisdom/scripts/review_gate.py) and report MERGE READY again."
)
CONFLICT = "CHIEF OF STAFF: the PR conflicts with {target}. Resolve it per open-pr § Conflict resolution and report MERGE READY."
CONFLICT_APPROVED = (
    "CHIEF OF STAFF: the PR conflicts with {target}. The user approved the merge at head {head}. "
    "Resolve it per open-pr § Conflict resolution and merge."
)


class Cannot(Exception):
    """The check could not run. The message is a fixed phrase, never text from GitHub."""


def read_pr(n, prs, root=ROOT):
    try:
        if prs is not None:
            raw = prs[str(n)]
        else:
            p = subprocess.run([GH, "pr", "view", str(n), "--json", "headRefOid,mergeable"],
                               cwd=root, capture_output=True, text=True, timeout=30)
            if p.returncode:
                raise Cannot("read the PR")
            raw = json.loads(p.stdout)
        head, mergeable = raw["headRefOid"], raw["mergeable"]
    except Cannot:
        raise
    except (KeyError, TypeError, ValueError, OSError, subprocess.TimeoutExpired):
        raise Cannot("read the PR")
    if not (isinstance(head, str) and FULL_SHA.fullmatch(head) and isinstance(mergeable, str)):
        raise Cannot("read the PR")
    return head, mergeable


def read_ticket(path, tid):
    try:
        info = json.loads(Path(path).read_text())["tickets"][tid]
        pr, head, no_approval = info["pr"], info["headSha"], info.get("noApproval") is True
        pr = int(pr) if isinstance(pr, str) and re.fullmatch(r"[0-9]+", pr) else pr
    except (OSError, UnicodeDecodeError, ValueError, KeyError, TypeError):
        raise Cannot("read the ticket in state")
    if not (type(pr) is int and isinstance(head, str) and FULL_SHA.fullmatch(head)):
        raise Cannot("read pr and headSha in state")
    return pr, head, no_approval, info


def check(pr, stored, live, mergeable, no_approval, setting, rows=None):
    """(relay or None, last line). setting is a function returning `off` or `on`, called only on a conflict. rows are the ticket repo's project.md rows."""
    if live != stored:
        return MOVED.format(old=stored[:7], new=live[:7]), f"head-check: moved {stored[:7]} {live[:7]}"
    if mergeable != "CONFLICTING":
        return None, "head-check: ok"
    try:
        target, rule = project_config.target_branch() if rows is None else project_config.target_branch(rows), setting()
    except SystemExit:
        raise Cannot("read the merge target branch")
    if rule == "off":
        if no_approval:
            return CONFLICT.format(target=target), "head-check: conflict stand"
        return CONFLICT_APPROVED.format(target=target, head=live[:7]), "head-check: conflict keep"
    return CONFLICT.format(target=target), "head-check: conflict withdraw"


# --next: the step for each last line (send-or-queue.md's head check). `<time>` is the clock from `cos_state.py now`; a relay goes out
# through `cos_route.py <PREFIX>-N <caller> --thread <this thread's id>` as the caller named (send-or-queue.md § Send or queue).
WITHDRAWN = "`comment` `Approval withdrawn at <time>: {why}.` (`<time>` from `python3 ~/.collective-wisdom/scripts/cos_state.py now`)"
NEXT = {
    "ok": "Go on with the next step; this check has no relay.",
    "moved": (
        "The head moved after the reviews the user saw. Don't send the approval, and drop it if it was queued. "
        + WITHDRAWN.format(why="the PR head moved") + ", tell the user under Needs you, and send the printed relay (caller `head-moved`)."
    ),
    "conflict keep": "Keep the approval (verified at this head) and send the printed relay (caller `conflict-keep`).",
    "conflict stand": "No approval exists, reviews stand: send the printed relay (caller `conflict-stand`).",
    "conflict withdraw": (
        WITHDRAWN.format(why="the PR conflicts with <target>") + ", tell the user under Needs you, and send the printed relay (caller `conflict-withdraw`)."
    ),
    "cannot": "Don't send, and tell the user under Needs you.",
}


def next_for(last):
    """The `next:` text for the last line `head-check: <kind> ...`."""
    words = last.removeprefix("head-check: ").split()
    return NEXT["conflict " + words[1] if words[0] == "conflict" else words[0]]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Head check for a merge approval.")
    ap.add_argument("ticket")
    ap.add_argument("--file", type=Path, default=ROOT / ".agent-team" / "state.json")
    ap.add_argument("--no-approval", action="store_true")
    ap.add_argument("--prs", type=Path)
    ap.add_argument("--next", dest="nxt", action="store_true")
    args = ap.parse_args(argv)
    try:
        if not TICKET.fullmatch(args.ticket):
            raise Cannot("use a ticket id like <PREFIX>-N")
        pr, stored, ticket_no_approval, info = read_ticket(args.file, args.ticket)
        try:
            rows, run, root = project_config.ticket_scope(info)
        except SystemExit:
            raise Cannot("read the ticket's repo")
        prs = None
        if args.prs:
            try:
                prs = json.loads(args.prs.read_text())
            except (OSError, UnicodeDecodeError, ValueError):
                raise Cannot("read the PR file")
        live, mergeable = read_pr(pr, prs, root)
        setting = (lambda: project_config.review_after_conflict(run)) if rows is not None else project_config.review_after_conflict
        relay, last = check(pr, stored, live, mergeable, args.no_approval or ticket_no_approval, setting, rows)
    except Cannot as e:
        print(f"head-check: cannot {e}")
        if args.nxt:
            print(f"next: {NEXT['cannot']}")
        return 2
    if relay:
        print(relay)
    print(last)
    if args.nxt:
        print(f"next: {next_for(last)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
