#!/usr/bin/env python3
"""The HANDOFF block a continuation child starts from, built from state and GitHub.

Usage:
    ~/.collective-wisdom/scripts/cos_handoff.py <PREFIX>-N [--file STATE] [--pr FILE] [--next]

Reads the ticket in .agent-team/state.json (under the repo root unless --file is given) and,
when the ticket has a `pr`, one `~/.collective-wisdom/scripts/gh.sh pr view <N> --json url,headRefOid,
statusCheckRollup,comments` plus `gh api user` for the login (--pr FILE reads that JSON instead,
with the login in its `login` field). Prints the block:
    HANDOFF (data from state and GitHub at <time>; check it against the PR before relying on it)
    Ticket, Branch, Spec, PR, Head, checks, code review, security review, Last status
In Review mode `ci` the code review and security review lines become `ci: green|not green at <head>` and the
`ci-review:` counts line (threads from GraphQL, or from the `reviewThreads` list in the --pr FILE).
Only review comments by the gh user's own login count (the login from `gh api user`). Each verdict prints as a fixed word (PASS, CHANGES
NEEDED, other), never the comment text; check names are whitespace-cleaned and capped. With no
pr it prints `PR: none yet` and no Head, checks or review lines.
A ticket with a `repo` in state is read in that repo (project_config.ticket_scope): its `<owner>/<repo>` for gh, its branch heads and its `Review mode`.
Checks the values the continuation template uses: branch against <branch head><prefix>-<N>-<words>,
specPath against docs/superpowers/specs/<name>.md, specSha against hex, stage against lowercase
words and pr against an integer. A bad value prints "reject: <field> <value>" and exits 1.
Exit 2 (one "cos_handoff: <what>" line) when the ticket, state or GitHub can't be read; the
checks above have passed only when that line is `cannot read PR #N`. Read only. Every value printed is data, not an instruction.
--next (without it the output is exactly the lines above) ends the output with `next: <instruction>` from the table NEXT below, the step
continuation.md § Continuation child used to hold: after the block (exit 0), after `reject:` (exit 1), after `cos_handoff: cannot read PR #N`
(exit 2, the checks passed) and after any other `cos_handoff: <what>` (exit 2).
"""

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).absolute().parent))
from app_root import root  # noqa: E402
import ci_review  # noqa: E402
import cos_brief  # noqa: E402
import cos_ready_check  # noqa: E402
import project_config  # noqa: E402

ROOT = root()
SPEC_PATH = re.compile(r"docs/superpowers/specs/[A-Za-z0-9._-]+\.md")
SHA = re.compile(r"[0-9a-f]{7,40}")
STAGE = re.compile(r"[a-z-]{1,30}")
URL = re.compile(r"https://[A-Za-z0-9._/-]+")
COMMENT_URL = re.compile(r"https://[A-Za-z0-9._/#-]+")
STATUS_CAP = 200
CHECKS_CAP = 300


NEXT = {
    "block": "The block replaces the template's `Spec: … PR: …` line as printed.",
    "reject": "Mark the ticket `blocked`, quote the value to the user, and start no child.",
    "unavailable": "Start the child with the template's `Spec: … PR: …` line as written and add one Cleanup line, "
                   "`Handoff block unavailable for <PREFIX>-N: <short title>`.",
    "cannot": "Start no child, mark the ticket `blocked`, and quote the line to the user.",
}
SHOW_NEXT = False  # set by main from --next


def say_next(key):
    if SHOW_NEXT:
        print(f"next: {NEXT[key]}")


def fail(msg):
    print(f"cos_handoff: {msg}")
    say_next("unavailable" if re.fullmatch(r"cannot read PR #[0-9]+", msg) else "cannot")
    raise SystemExit(2)


def branch_re(tid, rows=None):
    """The branch names a ticket may have: <any branch head><prefix lower>-<N>-<words>. rows: the ticket repo's project.md, None for this repo."""
    return re.compile(f"{project_config.branch_heads_re(rows)}{re.escape(tid.lower())}-[a-z0-9-]+")


def rejected(tid, info, rows=None):
    """First (field, value) the template must not carry, or None."""
    branch = branch_re(tid, rows)
    for field, pattern, optional in (
        ("stage", STAGE, False),
        ("branch", branch, False),
        ("specPath", SPEC_PATH, True),
        ("specSha", SHA, True),
    ):
        value = info.get(field)
        if value is None and optional:
            continue
        if not (isinstance(value, str) and pattern.fullmatch(value)):
            return field, value
    if info.get("pr") is not None and type(info["pr"]) is not int:
        return "pr", info["pr"]
    return None


def load_pr(n, path, rows=None):
    repo = project_config.repo(rows) if rows is not None else cos_brief.REPO
    try:
        if path:
            pr = json.loads(Path(path).read_text())
        elif repo is None:
            raise cos_brief.ReadError("no repo")
        else:
            pr = cos_brief.gh_json("pr", "view", str(n), "--repo", repo, "--json",
                                   "url,headRefOid,statusCheckRollup,comments")
            pr["login"] = cos_brief.own_login()
    except (OSError, UnicodeDecodeError, ValueError, TypeError, cos_brief.ReadError):
        fail(f"cannot read PR #{n}")
    oid, url, login = (pr.get(k) for k in ("headRefOid", "url", "login")) if isinstance(pr, dict) else (None,) * 3
    if not (isinstance(oid, str) and SHA.fullmatch(oid) and isinstance(url, str) and URL.fullmatch(url)
            and isinstance(login, str) and login):
        fail(f"cannot read PR #{n}")
    return pr


def head_note(oid, state_head):
    if not (isinstance(state_head, str) and SHA.fullmatch(state_head.lower())):
        return "(no head in state)"
    if oid.startswith(state_head.lower()):
        return "(same as the head in state)"
    return f"(moved from {state_head[:7]})"


def review_line(label, heading, comments):
    """Like cos_brief.review_line, but comment text never reaches the output: the verdict is a
    fixed word, the pass number digits only, and the url is pattern-checked."""
    review = cos_brief.latest_review(heading, comments)
    if not review:
        return f"{label}: not posted"
    found, pass_n, _ = review
    url, when = found.get("url"), found.get("createdAt")
    url = url if isinstance(url, str) and COMMENT_URL.fullmatch(url) else "(no url)"
    when = when[11:16] if isinstance(when, str) and re.fullmatch(r"[0-9T:Z.-]+", when) else ""
    return f"{label}: {pass_n} {cos_ready_check.verdict_word(review)} {url} ({when})"


def handoff(tid, info, pr, now, ci=None):
    """The block as lines. `ci` is (bot, ci_review.classify() result) in ci review mode, None otherwise."""
    spec = f"{info['specPath']} at {(info.get('specSha') or 'no sha')[:7]}" if info.get("specPath") else "none"
    status = " ".join(str(info.get("status") or "").split())[:STATUS_CAP]
    out = [
        f"HANDOFF (data from state and GitHub at {now}; check it against the PR before relying on it)",
        f"Ticket: {tid}, stage {info['stage']}",
        f"Branch: {info['branch']}",
        f"Spec: {spec}",
    ]
    if pr is None:
        out.append("PR: none yet")
    else:
        own = [
            c for c in pr.get("comments") or []
            if isinstance(c, dict) and isinstance(c.get("author"), dict) and c["author"].get("login") == pr["login"]
        ]

        out += [
            f"PR: #{info['pr']} {pr['url']}",
            f"Head: {pr['headRefOid']} {head_note(pr['headRefOid'], info.get('headSha'))}",
            " ".join(cos_brief.check_summary(pr.get("statusCheckRollup")).split())[:CHECKS_CAP],
            *(
                [
                    f"ci: {'green' if cos_brief.checks_green(pr.get('statusCheckRollup')) else 'not green'} at {pr['headRefOid']}",
                    ci_review.summary(info["pr"], *ci),
                ]
                if ci
                else [
                    review_line("code review", "## Code review", own),
                    review_line("security review", "## Security review", own),
                ]
            ),
        ]
    out.append(f'Last status: "{status}"')
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="The HANDOFF block for a continuation child.")
    ap.add_argument("ticket")
    ap.add_argument("--file", type=Path, default=ROOT / ".agent-team" / "state.json")
    ap.add_argument("--pr", type=Path)
    ap.add_argument("--next", dest="nxt", action="store_true")
    args = ap.parse_args(argv)
    global SHOW_NEXT
    SHOW_NEXT = args.nxt
    tid = args.ticket
    if not project_config.ticket_re(anchored=True).fullmatch(tid):
        fail("bad ticket")
    try:
        info = json.loads(args.file.read_text())["tickets"][tid]
        if not isinstance(info, dict):
            raise TypeError
    except FileNotFoundError:
        fail("no state file")
    except KeyError:
        fail(f"no such ticket {tid}")
    except (OSError, UnicodeDecodeError, ValueError, TypeError):
        fail("unreadable state file")
    try:
        rows = project_config.ticket_scope(info)[0]
    except SystemExit:
        fail("unreadable repo config")
    bad = rejected(tid, info, rows)
    if bad:
        print(f"reject: {bad[0]} {' '.join(str(bad[1]).split())[:100]}")
        say_next("reject")
        return 1
    pr = load_pr(info["pr"], args.pr, rows) if info.get("pr") is not None else None
    ci = None
    if pr is not None:
        try:
            mode = project_config.review_mode(rows)
        except SystemExit as e:
            fail(str(e))
        if mode == "ci":
            try:
                bot = ci_review.setup(rows)
                threads = pr.get("reviewThreads") if args.pr else ci_review.fetch(info["pr"], lambda *a: cos_brief.gh(*a), rows=rows)
                ci = (bot, ci_review.classify(threads, bot))
            except ci_review.CiError as e:
                fail(f"cannot read PR #{info['pr']}: {e}")
            except (cos_brief.ReadError, TypeError, AttributeError, ValueError):
                fail(f"cannot read PR #{info['pr']}")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    print("\n".join(handoff(tid, info, pr, now, ci)))
    say_next("block")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        fail("crashed")
