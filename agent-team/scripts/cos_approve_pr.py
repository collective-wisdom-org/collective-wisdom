#!/usr/bin/env python3
"""Verify the user's own "approve N" in the Chief of Staff thread before a merge approval is relayed.

Usage:
    ~/.collective-wisdom/scripts/cos_approve_pr.py <PREFIX>-N
    ~/.collective-wisdom/scripts/cos_approve_pr.py <PREFIX>-N --auto

The caller picks only the ticket ID (and the optional `--auto` flag): it cannot pick the message store or the state
file. The PR, its head, the thread, the cut-off time and the words (`approve <N>`, or `approve <KEY>-<N>` for a ticket of a non-home Jira key) come from the state file and T3's message store. Run it from the root checkout, signed in to gh as the
mapped GitHub login. It writes nothing: exit 0 is the proof the Chief of Staff needs before it relays the merge approval.

Gates, in order; the first failure stops: root checkout, state, the user's message (~/.collective-wisdom/scripts/cos_user_check.py latest),
gh login, PR facts (open, not a draft, based on the merge target branch), head.

A ticket with a `repo` in state is read in that repo (project_config.ticket_scope): its gh and git calls run in its root checkout, and its
`Merge target branch`, `Approval risk tolerance` and CODEOWNERS are its own. The root checkout gate, user.md and the No Hands run stay this repo's.
No Hands never applies to a ticket whose `repo` is another checkout (project_config.other_checkout): its tolerance and the approval path do.
A ticket with none reads this repo, as before.

With --auto the user's message is not read. Every other gate runs, and the script also needs the approval rule to say
auto (the Risk tail of the ticket's status line in state, and the `Approval risk tolerance` on origin/<merge target branch>; see
~/.collective-wisdom/scripts/approval_policy.py), no PR file on the approval path, no renamed file, and no `flag:` or migration file (~/.collective-wisdom/scripts/cos_brief.py).
While a No Hands run is active (~/.collective-wisdom/scripts/no_hands.py) and the ticket is on its `started` list, --auto skips the tolerance and the Risk level and uses the hands path
(approval_policy.HANDS_PATH) in place of the approval path (a ticket the run did not start keeps the tolerance and the approval path); the renamed-file, 100-file, `flag:`, migration and conflict-note stops stay.

Exit 0: verified. Last line: cos-approve: verified approve N for #N at <SHA> (user wrote: "<snippet>")
  The snippet is the start of the user's message on one line (80 characters at most), so the Chief of Staff can show the user what was verified.
With --auto the last line is: cos-approve: auto-approved #N at <SHA> under <tolerance> (Risk: <Level>)
  (under No Hands: `under No Hands`, and Risk may be `unrated`)
Exit 1: a gate failed. Last line: cos-approve: stop <PREFIX>-N: <reason>
Exit 2: bad arguments, or state, the message store or gh failed, or one of them had an unexpected shape.
Last line: cos-approve: cannot <what>
"""

import argparse
import contextlib
import importlib.util
import io
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).absolute().parent))
import project_config  # noqa: E402
import user_config  # noqa: E402


def _load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


merge_pr = _load("merge_pr")
cos_state = _load("cos_state")
cos_user_check = _load("cos_user_check")
cos_brief = _load("cos_brief")
approval_policy = _load("approval_policy")
ROOT, GH = merge_pr.ROOT, merge_pr.GH
PR_FIELDS = "state,isDraft,baseRefName,isCrossRepository,headRefOid"
AUTO_FIELDS = ",files,comments"
AUTO_RELAY = approval_policy.AUTO_RELAY
FILES_CAP = 100  # gh returns at most this many files; a PR this big can't be checked in full


class Stop(Exception):
    """A gate failed: exit 1."""


class Cannot(Exception):
    """A read failed: exit 2."""


def check_root(run):
    try:
        out = run(["git", "-C", str(ROOT), "worktree", "list", "--porcelain"])
    except merge_pr.CmdError as e:
        raise Cannot(f"list worktrees: {e}")
    first = out.strip().split("\n\n")[0].splitlines()[0].removeprefix("worktree ")
    if ROOT.resolve() != Path(first).resolve():
        raise Stop(f"not run from the root checkout; cd {first} first, its project.md is the one to trust")


def read_state(tid, auto=False):
    try:
        state = cos_state.load(cos_state.DEFAULT_FILE)
    except SystemExit:
        raise Cannot("read the state file")
    t = state.get("tickets", {}).get(tid)
    # --auto also re-checks a merge approval queued by an earlier --auto pass, just before it is sent.
    queued = auto and isinstance(t, dict) and t.get("stage") == "merge-queued" and str(t.get("pendingRelay") or "").startswith(AUTO_RELAY)
    if not isinstance(t, dict) or (t.get("stage") != "awaiting-merge" and not queued):
        raise Stop("ticket not in awaiting-merge")
    pr, sha, seen, thread = str(t.get("pr") or ""), t.get("headSha") or "", t.get("lastSeenAt"), state.get("chiefThreadId")
    status = t.get("status")
    if not re.fullmatch(r"[0-9]+", pr):
        raise Stop("ticket has no pr in the state file")
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise Stop("ticket has no full headSha in the state file")
    if not auto and (not thread or not isinstance(seen, str) or not cos_user_check.valid_after(seen)):
        raise Stop("state file has no chiefThreadId or no usable lastSeenAt")
    return pr, sha, seen, thread, status, t


def user_said(db, thread, n, seen):
    """Return the snippet of the user's own `approve N` (or `approve KEY-N`) message newer than seen, else raise."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            code = cos_user_check.latest(db, thread, f"approve {n}", seen)
    except SystemExit:
        raise Cannot("read the message store")
    line = out.getvalue().strip()
    if code:
        raise Stop(f'no verified "approve {n}" from the user since {seen} ({line})')
    return line.split(" ", 3)[3] if line.count(" ") >= 3 else ""


def read_gh(run, pr, auto=False):
    try:
        login = run([GH, "api", "user", "-q", ".login"]).strip()
        facts = json.loads(run([GH, "pr", "view", pr, "--json", PR_FIELDS + (AUTO_FIELDS if auto else "")]))
    except (merge_pr.CmdError, ValueError) as e:
        raise Cannot(f"read PR #{pr}: {e}")
    return login, facts


def auto_gate(status, files, f=None, login="", tid=None, setting=None, other=False):
    """Return (tolerance, level) when the rule says auto and nothing in the PR needs the user, else raise Stop.

    While a No Hands run is active and tid is a ticket it started, the tolerance is not read, any level is auto, and the hands
    path replaces the approval path. Any other ticket (in flight when the run began) uses the tolerance and the approval path.
    setting gives the tolerance as (tolerance, note); the default is this repo's, a ticket in another repo passes that repo's.
    other: the ticket is in another checkout, so No Hands never applies.
    """
    hands = not other and approval_policy.no_hands.active(ticket=tid)
    level = approval_policy.risk_level(status)
    tolerance, note = ("No Hands", "") if hands else (setting or project_config.approval_setting)()
    auto, why = approval_policy.decide(tolerance, level, hands)
    if not auto:
        raise Stop(f"the user decides: {why}{'; ' + note if note else ''}")
    paths = [x["path"] for x in files]
    for x in files:
        if "changeType" not in x:
            raise Cannot(f"read the PR files: gh gave no changeType for {x['path']}; needs a newer gh")
    renamed = [x["path"] for x in files if x["changeType"] == "RENAMED"]
    if renamed:  # gh gives only the new path, so the old one could be on the approval path
        raise Stop(f"PR renames a file ({renamed[0]}), too hard to check")
    if len(paths) >= FILES_CAP:
        raise Stop(f"PR has {len(paths)} or more files, too many to check")
    on_path = [p for p in paths if (approval_policy.on_hands_path if hands else approval_policy.on_approval_path)(p)]
    if on_path:
        raise Stop(f"PR changes the {'hands' if hands else 'approval'} path ({on_path[0]})")
    flags = cos_brief.flags_for(paths)
    if flags or cos_brief.migration_numbers(paths):
        raise Stop(f"PR needs the user: {flags[0] if flags else 'migration file'}")
    if f and cos_brief.resolved_flag(f["headRefOid"], f.get("comments") or [], login):
        raise Stop("PR needs the user: conflict resolution not reviewed")
    return tolerance, level


def approve(tid, run, auto=False):
    pre, num = tid.rsplit("-", 1)
    n = tid if pre in project_config.jira_keys()[1:] else str(int(num))  # a non-home Jira key needs the full id, as ABC-12 and DEF-12 can both exist
    check_root(run)
    pr, sha, seen, thread, status, t = read_state(tid, auto)
    snippet = "" if auto else user_said(cos_user_check.DEFAULT_DB, thread, n, seen)
    try:
        owner = user_config.login(ROOT)
    except user_config.UserConfigError as e:
        raise Cannot(f"read this repo's GitHub login from user.md: {e}")
    if not owner:
        raise Cannot("read this repo's GitHub login from user.md")
    try:
        rows, git_run, root = project_config.ticket_scope(t)
        target = project_config.target_branch(rows)
    except SystemExit:
        raise Cannot("read the Merge target branch row of project.md")
    if rows is not None:  # a ticket in another repo: its gh and git calls run in its root checkout
        board_run, run = run, lambda cmd, **kw: board_run(cmd, cwd=root, **kw)
    login, f = read_gh(run, pr, auto)
    if login.lower() not in [owner.lower(), *(merge_pr.codeowners(run) if rows is None else merge_pr.codeowners(run, root, rows))]:
        raise Stop(f"gh is signed in as {login}, not {owner}, the login user.md maps to this repo")
    if f["state"] != "OPEN":
        raise Stop(f"PR is {'closed' if f['state'] == 'CLOSED' else f['state'].lower()}")
    if f["isDraft"]:
        raise Stop("PR is a draft")
    if f["isCrossRepository"]:
        raise Stop("PR is from a fork")
    if f["baseRefName"] != target:
        raise Stop(f"base is {f['baseRefName']}, not {target}")
    if f["headRefOid"] != sha:
        raise Stop(f"head {f['headRefOid']} is not the approved head {sha}")
    if auto:
        tolerance, level = auto_gate(status, f["files"], f, login, tid, None if rows is None else lambda: project_config.approval_setting(git_run), project_config.other_checkout(t))
        return f"cos-approve: auto-approved #{pr} at {sha} under {tolerance} (Risk: {level or 'unrated'})"
    return f'cos-approve: verified approve {n} for #{pr} at {sha} (user wrote: "{snippet}")'


def main(argv, run=merge_pr.run):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ticket")
    ap.add_argument("--auto", action="store_true")
    try:
        args = ap.parse_args(argv)
        tid = args.ticket if project_config.ticket_re(anchored=True).match(args.ticket) else None
    except SystemExit as e:  # --help, bad arguments, or no usable prefix in project.md
        if e.code == 0:
            return 0
        tid = None
    if not tid:
        print("cos-approve: cannot read arguments; usage: ~/.collective-wisdom/scripts/cos_approve_pr.py <PREFIX>-N [--auto]")
        return 2
    try:
        print(approve(tid, run, args.auto))
        return 0
    except Stop as e:
        print(f"cos-approve: stop {tid}: {e}")
        return 1
    except Cannot as e:
        print(f"cos-approve: cannot {e}")
        return 2
    except (KeyError, TypeError, AttributeError, ValueError) as e:  # an unexpected shape in state or gh output
        print(f"cos-approve: cannot read the state file or PR facts: {type(e).__name__}")
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
