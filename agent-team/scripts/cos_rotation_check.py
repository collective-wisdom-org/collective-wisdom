#!/usr/bin/env python3
"""Does the Chief of Staff session need a reset? One line: "ok ...", "rotate: <reason>; mode <mode>" or "finish: take over unfinished ...".

Usage:
    ~/.collective-wisdom/scripts/cos_rotation_check.py [--record-takeover] [--pass take-over|resume] [--next] [--reset-steps reset|reset-scheduled|compact]   # the model's call, every working turn
    ~/.collective-wisdom/scripts/cos_rotation_check.py --skill-commit        # print the current skill commit only
    ~/.collective-wisdom/scripts/cos_rotation_check.py --hook                # the Stop hook's call (hook JSON on stdin)

Reads the thread's context size (agent_usage.py --context), the skill commit (git history
of the clone this script sits in), the app's branch (git), and the state file. Exit 0 for "ok" and "rotate"; exit 2 with
"rotation-check: cannot read <what>" when the context, git or state is unreadable, or the `Merge target branch` row of project.md is invalid.
Plain mode saves chiefSessionId (when it differs from $CLAUDE_CODE_SESSION_ID) and,
with --record-takeover, takeoverContext, through cos_state.py. It never resets anything.
The reset mode comes from RESET_MODES, keyed by state's chiefProvider.provider (reset, reset-scheduled, compact or none; a
provider missing from it, or a missing chiefProvider, is none). On none the check never prints "rotate:": it prints
"ok (no reset on <provider>; context=<N>k)" or "ok (no reset on <provider>; size unknown)". A stored skillCommit that is not a full sha acts like null and prints
"ok; skillCommit is not a full sha; set skillCommit <sha>" where the null line would. Holds: paused, and a
`reset` marker in state younger than 10 minutes ("ok (held: reset)"); an older marker does not hold and a trigger
then ends "; reset never confirmed". The line is "rotate: size 231k >= 220k; mode reset",
"rotate: skill changed aaaaaaa..bbbbbbb; mode reset" or "rotate: agent-gantt plugin 0.1.12 -> 0.1.13; mode reset".
Triggers: a context of SIZE_CAP (220k) or more, which ignores the quiet-turn rule; a skill change (the current skill commit differs from
state's skillCommit) or a newer agent-gantt plugin than ganttPluginVersion, each only on the merge target branch and in a quiet turn. A turn is
quiet when no ticket is in a `*-queued` stage, lastRelayAt is absent or QUIET_RELAY_MIN (10) or more minutes old, and lastResetAt is absent or
QUIET_RESET_MIN (60) or more minutes old. A null or not-full-sha skillCommit saves the sha and never resets. Codex has no RESET_MODES entry
on purpose: mode none, so no rotate:, no size trigger and no skill-change reset, until a hand reset of a Codex Chief of Staff is recorded (G28);
its size is still read and printed. RESET_MODES goes with the "Context reset" row of docs/compatibility.md.
The plugin trigger reads only mods/agent-gantt/.claude-plugin/plugin.json of the clone (never runs claude) and fires when its version
is newer than ganttPluginVersion in state (gantt_plugin.py's compare; an equal or older clone does not fire). It works like the skill change (merge target branch, quiet turn; otherwise
"ok (plugin change waits: <why>)"); a skill change on the same turn wins the line. It is off when ganttPluginVersion is null or
not dot-separated integers, when the clone's version does not read, and on mode none.
A `takeover` marker in state (a take over or resume pass that has not finished) comes right after the paused hold and prints
"finish: take over unfinished since <N>m; mode <take-over|resume>", ahead of the reset hold and the triggers.
With no $CLAUDE_CODE_SESSION_ID, plain mode looks for the newest Cursor transcript of the app changed in the last
2 minutes. If there is one, the run is on Cursor: that conversation id is saved as chiefSessionId and the size is
read from the Cursor run store: the latest turn's input tokens divided by its model requests, a floor on the last prompt
("ok (size unknown on Cursor)" while the conversation has no usage yet).
Cursor writes a run's usage only when the run ends, so the take-over turn has none when --record-takeover runs. Then (with a
chiefThreadId) it saves takeoverContext {"threadId", "tokens": null, "turn": N}, N the newest run, and the line ends
"; take-over context pending (turn N)". A later plain check (not --hook, which stays read-only) reads run N; once it has usage it
saves {"threadId", "tokens"} (no turn) and the line ends "; take-over context=<K>k (turn N)". Until then nothing changes.
With no $CLAUDE_CODE_SESSION_ID and state's chiefProvider.provider "codex", plain mode reads the size from Codex's rollout file instead: the session
is $CODEX_THREAD_ID when Codex sets it, else the newest rollout under the Codex home whose cwd is the root checkout and that changed in the last 2 minutes.
That id is saved as chiefSessionId and the size is the latest request's input tokens (agent_usage.codex_context): "ok (no reset on codex; context=<N>k)".
No session found, or none with usage yet, prints "ok (no reset on codex; size unknown)" and exits 0. Codex writes its usage as it goes, so --record-takeover
saves takeoverContext from that size at once, with no pending step. There is no Codex Stop hook: --hook is unchanged.
install.sh registers --hook as the Stop hook in ~/.claude/settings.json (Claude Code) and ~/.cursor/hooks.json (Cursor).
--hook is silent in a repo with no docs/agents/project.md, when ~/.collective-wisdom/scripts/cos_rotation_check.py exists and is another file, and unless the session is the Chief of Staff's.
It reads Claude Code's Stop payload (session_id equals chiefSessionId, stop_hook_active false) and blocks the stop with
{"decision": "block", "reason": ...} on any line that does not start with "ok" ("rotate:", "finish:") or exit 2. It reads Cursor's stop payload (conversation_id equals
chiefSessionId, loop_count 0, status completed), reading the size from the run store (silent when the store cannot be read and the mode is none), and answers {"followup_message": reason}.
After the rotation line it also sends the turn back with "late-child: <ticket> <completed|failed|interrupted|cancelled|question> <time> UTC; ...;
read each per chief-of-staff SKILL.md § Child path" for each active child that finished or asked a question after its `lastSeenAt`
(cos_idle_check.py late_children, reading the T3 store at $COS_T3_DB or the default). With a rotation line the reason is both, rotation first.
Silent on that line while `paused`, `reset` or `takeover` is set. Plain mode never prints it.
It never writes and any error exits 0 silently.
--next (plain mode and --record-takeover only; without it the output is the one line): print `next: <instruction>` after the line, from the table
NEXT below: one text for the line's kind (`rotate:`, `finish:`, each `ok` form; the `rotate:` text holds the reset steps for the line's mode, RESET_STEPS) and one for each suffix the line can end in
(`; take-over context=<K>k`, `; take-over context pending (turn N)`, `; take-over context=<K>k (turn N)`). With a figure of 220k or more the
take-over context text adds the Cleanup line for a reset that did not shrink the context. No `next:` follows `rotation-check: cannot read <what>`
(exit 2: reading the item count and deciding on a reset is a judgement) or the `; takeoverContext not saved` suffix (no rule says what to do).
--reset-steps <mode> prints the reset steps (gantt_plugin.py first, then the reset for the mode) and exits 0: the exit-2 item-count fallback uses it.
--pass take-over|resume (with --next; --record-takeover implies take-over) ends the `next:` text with the one-line report that closes the take-over
(`Take-over done. ...`) or resume (`Resumed. ...`) pass, PASS_REPORT below, so the last call of the pass carries it.
COS_STATE_FILE, COS_PROJECTS_DIR, COS_CURSOR_PROJECTS_DIR, COS_CODEX_HOME and COS_T3_DB override the state file, the Claude Code transcripts
directory, the Cursor projects directory (~/.cursor/projects), the Codex home ($CODEX_HOME, else ~/.codex) and the T3 store.
"""

import argparse
import contextlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).absolute().parent))
from app_root import root  # noqa: E402
from gantt_plugin import older, parse  # noqa: E402

HERE = Path(__file__).absolute().parent
# The clone's agent-team/ folder, through any ~/.collective-wisdom link. SKILL_PATHS and their history live here, not in the app.
TEAM = Path(os.path.realpath(HERE)).parent


def _root():
    # The Stop hook runs from wherever the session's cwd has wandered (Cursor starts it in ~/.cursor); both name the project.
    # Move there first, so every script this one loads (project.md, agent_usage) finds the same repo.
    d = os.environ.get("CURSOR_PROJECT_DIR") or os.environ.get("CLAUDE_PROJECT_DIR")
    if d and "--hook" in sys.argv:
        try:
            os.chdir(d)
        except OSError:
            pass  # the hook exits 0 silently on any error
    return root()


ROOT = _root()
import project_config  # noqa: E402  (after _root(): it must find the same repo)
SIZE_CAP = 220_000
FULL_SHA = re.compile(r"[0-9a-f]{40}")
CURSOR_FRESH_SECONDS = 120
QUIET_RELAY_MIN = 10
QUIET_RESET_MIN = 60
RESET_HOLD_MIN = 10
# Reset mode per provider (T3's providerInstanceId, as chiefProvider.provider in state holds it): reset, reset-scheduled,
# compact or none. A provider missing here is none. Codex is missing on purpose: no hand reset of a Codex Chief of Staff is recorded (G28),
# so its size is read but never triggers. Change together with docs/compatibility.md's "Context reset (rotation check)" row.
RESET_MODES = {"claudeAgent": "reset", "cursor": "reset"}
PLUGIN_JSON = "mods/agent-gantt/.claude-plugin/plugin.json"
SKILL_PATHS = [
    ".claude/skills/chief-of-staff",
    ".claude/skills/project-manager",
    "docs/agents/chief-of-staff.md",
]


class Unreadable(Exception):
    pass


def load_module(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def parse_ts(s):
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def k(n):
    return f"{n // 1000}k"


def minutes_since(ts, now):
    t = parse_ts(ts)
    return None if t is None else max(0, int((now - t).total_seconds() // 60))


def quiet_wait(state, now):
    """Why a skill change should wait for a quieter turn, or None when the turn is quiet."""
    tickets = state.get("tickets") if isinstance(state.get("tickets"), dict) else {}
    queued = sorted(
        (i for i, t in tickets.items() if isinstance(t, dict) and str(t.get("stage")).endswith("-queued")),
        key=lambda i: [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", i)],
    )
    if queued:
        return f"queued {queued[0]}"
    relay = minutes_since(state.get("lastRelayAt"), now)
    if relay is not None and relay < QUIET_RELAY_MIN:
        return f"relay {relay}m ago"
    reset = minutes_since(state.get("lastResetAt"), now)
    if reset is not None and reset < QUIET_RESET_MIN:
        return f"reset {reset}m ago"
    return None


def plugin_version():
    """The agent-gantt version in the clone's mod, or None when the file or its version does not read. A file read only."""
    try:
        v = json.loads((TEAM.parent / PLUGIN_JSON).read_text()).get("version")
    except (OSError, ValueError, AttributeError):
        return None
    return v if parse(v) is not None else None


def mode_for(state):
    """(reset mode, provider) from state's chiefProvider.provider; a missing or malformed one is ("none", "unknown")."""
    cp = state.get("chiefProvider")
    p = cp.get("provider") if isinstance(cp, dict) else None
    if not (isinstance(p, str) and re.fullmatch(r"[A-Za-z0-9._:-]+", p)):
        return "none", "unknown"
    return RESET_MODES.get(p, "none"), p


def decide(state, context, now, commit, branch, cap=SIZE_CAP, plugin=None):
    """The one line. now is a datetime; context is a token count, or None when the size is unknown (Cursor).
    plugin is the clone's agent-gantt version, or None when it does not read."""
    mode, provider = mode_for(state)
    if state.get("paused"):
        return "ok (held: paused)"
    take = state.get("takeover")
    if isinstance(take, dict):  # a take over (or resume) pass started and never finished
        age = minutes_since(take.get("startedAt"), now)
        mode = take.get("mode") if take.get("mode") in ("take-over", "resume") else "?"
        return f"finish: take over unfinished since {'?' if age is None else age}m; mode {mode}"
    marker, stale = state.get("reset"), ""
    if isinstance(marker, dict):  # a reset started and never confirmed by a take over
        age = minutes_since(marker.get("startedAt"), now)
        if age is not None and age < RESET_HOLD_MIN:
            return "ok (held: reset)"
        stale = "; reset never confirmed"
    old = state.get("skillCommit")
    bad = bool(old) and not (isinstance(old, str) and FULL_SHA.fullmatch(old))
    if bad:
        old = None
    set_line = f"ok; {'skillCommit is not a full sha; ' if bad else ''}set skillCommit {commit}"
    if mode == "none":
        if not old:
            return set_line
        return f"ok (no reset on {provider}; " + ("size unknown)" if context is None else f"context={k(context)})")
    waits = None
    if branch == project_config.target_branch():
        stored = state.get("ganttPluginVersion")
        have, want = parse(stored), parse(plugin)
        plugin_new = have is not None and want is not None and older(have, want)
        if (old and commit != old) or plugin_new:
            why = quiet_wait(state, now)
            if old and commit != old:
                if not why:
                    return f"rotate: skill changed {old[:7]}..{commit[:7]}; mode {mode}{stale}"
                waits = f"ok (skill change waits: {why})"
            elif not why:
                return f"rotate: agent-gantt plugin {stored} -> {plugin}; mode {mode}{stale}"
            else:
                waits = f"ok (plugin change waits: {why})"
    note = None
    if context is not None and context >= cap:
        tk = state.get("takeoverContext")
        chief = state.get("chiefThreadId")
        off = (
            isinstance(tk, dict)
            and chief
            and tk.get("threadId") == chief
            and isinstance(tk.get("tokens"), int)
            and tk["tokens"] >= cap
        )
        if not off:
            return f"rotate: size {k(context)} >= {k(cap)}; mode {mode}{stale}"
        note = f"ok (size trigger off: take-over ended at {k(tk['tokens'])})"
    if note or waits:
        return note or waits
    if not old:
        return set_line
    return "ok (size unknown on Cursor)" if context is None else f"ok context={k(context)}"


def git(*args, cwd=None):
    try:
        r = subprocess.run(["git", *args], cwd=cwd or ROOT, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        raise Unreadable("git")
    if r.returncode:
        raise Unreadable("git")
    return r.stdout.strip()


def skill_paths():
    """SKILL_PATHS resolved through symlinks, relative to the clone's git top level; missing entries are skipped."""
    top = os.path.realpath(git("rev-parse", "--show-toplevel", cwd=TEAM))
    out = []
    for p in SKILL_PATHS:
        real = os.path.realpath(TEAM / p)
        if os.path.exists(real):
            out.append(os.path.relpath(real, top))
    return out


def skill_commit():
    paths = skill_paths()
    if not paths:
        raise Unreadable("git")
    commit = git("log", "-1", "--format=%H", "--", *[f":(top){p}" for p in paths], cwd=TEAM)
    if not commit:
        raise Unreadable("git")
    return commit


def branch():
    return git("branch", "--show-current")


def cursor_args(sid):
    """(Cursor projects dir, agent id) of Cursor conversation id sid, for agent_usage's cursor_* readers."""
    projects = Path(os.environ.get("COS_CURSOR_PROJECTS_DIR") or Path.home() / ".cursor" / "projects")
    return projects, sid if sid.startswith("agent-") else f"agent-{sid}"


def read_context(sid=None, cursor=False):
    """(tokens, start time) of session sid, or of $CLAUDE_CODE_SESSION_ID. cursor: sid is a Cursor conversation id,
    read from its run store; (None, None) when it has no usage yet."""
    if cursor:
        try:
            return load_module("agent_usage").cursor_context(*cursor_args(sid)) or (None, None)
        except LookupError:
            raise Unreadable("context")
    projects = Path(os.environ.get("COS_PROJECTS_DIR") or Path.home() / ".claude" / "projects")
    try:
        with contextlib.redirect_stderr(io.StringIO()), mock.patch.dict(
            os.environ, {"CLAUDE_CODE_SESSION_ID": sid} if sid else {}
        ):
            line = load_module("agent_usage").context_line(projects)
    except SystemExit:
        raise Unreadable("context")
    m = re.fullmatch(r"context=(\d+) started=(\S+)", line)
    started = parse_ts(m.group(2)) if m else None
    if not started:
        raise Unreadable("context")
    return int(m.group(1)), started


def read_codex_context(sid):
    """(tokens, start time) of Codex session sid from its rollout; (None, None) when there is no session, rollout or usage yet,
    since no reset on Codex hangs on the size."""
    try:
        return load_module("agent_usage").codex_context(codex_home(), sid) or (None, None)
    except LookupError:
        return None, None


def codex_home():
    return Path(os.environ.get("COS_CODEX_HOME") or os.environ.get("CODEX_HOME") or Path.home() / ".codex")


def codex_session():
    """The Chief of Staff's Codex session id: $CODEX_THREAD_ID, else the newest rollout of the root checkout changed in the last 2 minutes, or None."""
    thread = os.environ.get("CODEX_THREAD_ID")
    if thread and re.fullmatch(r"[A-Za-z0-9-]{1,80}", thread):
        return thread
    now, fresh = time.time(), []
    for f in load_module("agent_usage").codex_rollouts(codex_home()):
        try:
            m = f.stat().st_mtime
        except OSError:
            continue
        if 0 <= now - m <= CURSOR_FRESH_SECONDS:
            fresh.append((m, f))
    for _, f in sorted(fresh, reverse=True):
        try:
            with open(f, errors="replace") as fh:
                meta = json.loads(fh.readline()).get("payload")
            if os.path.realpath(meta["cwd"]) == os.path.realpath(ROOT) and isinstance(meta["id"], str) and re.fullmatch(r"[A-Za-z0-9-]{1,80}", meta["id"]):
                return meta["id"]
        except (OSError, ValueError, RecursionError, KeyError, TypeError, AttributeError):
            continue
    return None


def bare(cid):
    """A Cursor conversation id without the `agent-` prefix that sessions started from T3 Code carry in their folder name."""
    return cid[6:] if isinstance(cid, str) and cid.startswith("agent-") else cid


def cursor_conversation():
    """The id of the newest Cursor transcript of this app changed in the last 2 minutes, or None."""
    projects = Path(os.environ.get("COS_CURSOR_PROJECTS_DIR") or Path.home() / ".cursor" / "projects")
    slug = re.sub(r"[^A-Za-z0-9]+", "-", str(ROOT)).strip("-")  # how Cursor names a project folder
    now = time.time()
    fresh = []
    for f in (projects / slug / "agent-transcripts").glob("*/*.jsonl"):
        try:
            m = f.stat().st_mtime
        except OSError:
            continue
        if f.stem == f.parent.name and 0 <= now - m <= CURSOR_FRESH_SECONDS:
            fresh.append((m, f.stem))
    return max(fresh)[1] if fresh else None


def read_state(path):
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            return load_module("cos_state").load(path)
    except SystemExit:
        raise Unreadable("state")


def save_top(path, **keys):
    """Save top-level state keys through cos_state.py. False if it could not."""
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return load_module("cos_state").apply_file(path, [{"op": "top", "set": keys}]) == 0
    except (Exception, SystemExit):
        return False


def takeover_cursor(state, sid, record, context):
    """(takeoverContext to save or None, line suffix) for a Cursor take-over: start one that is still pending when
    record and the size is unknown, or fill a pending one once its run has usage (the hook uses the filled size but never saves it). LookupError means none."""
    chief, tk = state.get("chiefThreadId"), state.get("takeoverContext")
    usage = load_module("agent_usage")
    try:
        if record:
            turn = usage.cursor_latest_turn(*cursor_args(sid)) if context is None and chief else None
            return (None, "") if turn is None else (
                {"threadId": chief, "tokens": None, "turn": turn}, f"; take-over context pending (turn {turn})")
        turn = tk.get("turn") if isinstance(tk, dict) and chief and tk.get("threadId") == chief and tk.get("tokens") is None else None
        got = usage.cursor_context(*cursor_args(sid), turn) if isinstance(turn, int) and not isinstance(turn, bool) else None
    except LookupError:
        return None, ""
    return (None, "") if not got else ({"threadId": chief, "tokens": got[0]}, f"; take-over context={k(got[0])} (turn {turn})")


def check(state, record=False, sid=None, cursor=False, fill=False, codex=False):
    """(line, takeoverContext to save or None). Raises Unreadable. cursor: sid is a Cursor conversation id. codex: sid is a Codex session id or None.
    fill: on Cursor, use a pending takeoverContext's size once its run has usage; only plain mode saves it."""
    context = (read_codex_context(sid) if codex else read_context(sid, cursor))[0]
    tk, suffix = None, ""
    if record and context is not None:
        suffix = f"; take-over context={k(context)}"
        tk = {"threadId": state["chiefThreadId"], "tokens": context} if state.get("chiefThreadId") else None
    elif cursor and (record or fill):
        tk, suffix = takeover_cursor(state, sid, record, context)
    if tk:
        state = {**state, "takeoverContext": tk}
    now = datetime.now(timezone.utc)
    try:
        project_config.target_branch()
    except SystemExit:
        raise Unreadable("the Merge target branch row of project.md")
    return decide(state, context, now, skill_commit(), branch(), plugin=plugin_version()) + suffix, tk


def run_hook(path):
    try:
        if not (ROOT / "docs" / "agents" / "project.md").is_file():
            return 0  # not a repo the agent team serves
        machine = Path.home() / ".collective-wisdom" / "scripts" / "cos_rotation_check.py"
        if machine.exists() and os.path.realpath(machine) != os.path.realpath(__file__):
            return 0  # an app's own copy: the user-level hook runs the machine copy, which reads the clone's history
        if not path.exists():
            return 0
        data = json.loads(sys.stdin.read())
        state = read_state(path)
        cursor = "conversation_id" in data and data.get("hook_event_name") == "stop"
        if cursor:  # sent back once already, or the user stopped it or it errored: leave it be
            sid, skip = data["conversation_id"], bool(data.get("loop_count")) or data.get("status") != "completed"
        else:
            sid, skip = data.get("session_id"), bool(data.get("stop_hook_active"))
        mine = state.get("chiefSessionId")
        if not sid or (bare(sid) != bare(mine) if cursor else sid != mine) or skip:
            return 0
        try:
            line = check(state, sid=sid, cursor=cursor, fill=cursor)[0]  # fill only decides; the hook never saves it
        except Unreadable as e:
            line = "ok" if cursor and mode_for(state)[0] == "none" else f"rotation-check: cannot read {e}"
            # nothing to reset on this provider: don't wake the Chief over a store it can't read
        reasons = [] if line.startswith("ok") else [f"{line}; run chief-of-staff/rotation.md § Thread rotation"]
        if not (state.get("paused") or state.get("reset") or state.get("takeover")):
            db = os.environ.get("COS_T3_DB")
            idle = load_module("cos_idle_check")
            late = idle.late_children(state, Path(db) if db else idle.DEFAULT_DB)
            if late:
                reasons.append(f"late-child: {'; '.join(late)}; read each per chief-of-staff SKILL.md § Child path")
        if reasons:
            reason = "; ".join(reasons)
            answer = {"followup_message": reason} if cursor else {"decision": "block", "reason": reason}
            print(json.dumps(answer, ensure_ascii=False))
    except Exception:
        pass
    return 0


# --next: the step for each line, matched on the line with its take-over suffix taken off.
GANTT = (
    "Before any reset run `python3 ~/.collective-wisdom/scripts/gantt_plugin.py`: on `gantt-plugin: todo <text>` add the Cleanup line "
    "`agent-gantt plugin: <text>`; the reset goes on whatever it prints."
)
SEND_RESET = "`CHIEF OF STAFF RESET <id>. Run /chief-of-staff take over.`"
RESET_STEPS = (  # the reset, in this thread, in this order; {send} and {reason} are filled from the line's mode and reason
    "do the reset, in this thread, in this order. "
    "0. Write `.agent-team/chief-notes.md` (session.md § Working set) with what the next session needs that state does not hold: a plan the user "
    "gave, a test in progress, a promise made in a reply. With nothing to carry, leave it. "
    "1. `top` op: `reset` = `{{\"id\": <8 random hex chars>, \"startedAt\": now, \"reason\": \"{reason}\"{extra}}}`. Save state. "
    "2. {send} "
    "3. End the turn with `Resetting my context ({reason}).` Nothing runs after the send. "
    "If the send or schedule call errors: `top` op `reset` to `null`, one `rotation-failed` sighting with the error, one Cleanup line `Reset refused: "
    "<error>. Carrying on; the next rotation check tries again.`, and finish the turn normally."
)
SENDS = {
    "reset": f"Send this thread one message, {SEND_RESET}: `t3_thread_send` to your own thread ID with `freshContext: true`. Only `freshContext: true` "
    "resets: a send without it, or a typed `take over`, leaves the context and `chiefSessionId` as they were.",
    "reset-scheduled": f"Send this thread one message, {SEND_RESET}, as a one-shot `schedule_task` on your own thread with `freshSession`.",
    "compact": f"Two queued self-sends to your own thread without `freshContext`: `/compact`, then {SEND_RESET}.",
}


def reset_text(line):
    """The reset steps for a `rotate:` line, filled with its mode and reason."""
    m = re.fullmatch(r"rotate: (?P<reason>.*?); mode (?P<mode>[\w-]+)(?:; reset never confirmed)?", line)
    mode = m["mode"] if m and m["mode"] in SENDS else "reset"
    reason = m["reason"] if m else "<the rotate reason>"
    return RESET_STEPS.format(send=SENDS[mode], reason=reason, extra=', \"mode\": \"compact\"' if mode == "compact" else "")


KINDS = [  # (pattern on the line, instruction)
    (r"rotate: ", GANTT + " Then {reset}"),
    (r"finish: ", "A take over or resume pass was interrupted. Finish it first (rotation.md § Thread rotation: Finish take over), then handle the message that woke this turn."),
    (r"ok \(held: ", "Nothing: the check holds while `paused` is set or a reset is in flight. Never reset in the middle of a command."),
    (r"ok; (skillCommit is not a full sha; )?set skillCommit ", "Save that sha as `skillCommit` in a `top` op. Don't reset."),
    (r"ok \((skill|plugin) change waits: ", "Do nothing: the first quiet turn resets (now, if the size trigger also fires)."),
    (r"ok \(size trigger off: ", "Nothing: the size trigger is off for this thread so it does not reset again and again."),
    (r"ok", "Nothing."),
]
SUFFIX = re.compile(r"; take-over context(?: pending \(turn (?P<pending>\d+)\)|=(?P<k>\d+)k(?: \(turn (?P<turn>\d+)\))?)$")


ADDITIONS = (
    " Add `Notes: <first line of chief-notes.md>.` if the file exists; `<M> still under an older thread: <PREFIX>-125: Retry button; "
    "<PREFIX>-127: Search page.` if the sweep's parent check printed any `full` or `idle` line; `<M> in flight but not in my state: <PREFIX>-125: "
    "Retry button; <PREFIX>-126: Search page.` if any untracked ticket is left after sweep.md § Sweep's `get-ticket` drop; `Filling stopped: "
    "<reason>.` (report-format.md § Report format) if a lane is free and nothing started; and the failure line from startup.md § Dashboard. "
    "Report only what the pass's step 3 found."
)
PASS_REPORT = {
    "take-over": " Post one line: `Take-over done. <N> tickets in flight.` plus the take-over context sentence above (`Take-over context <K>k.`)." + ADDITIONS,
    "resume": " Post one line: `Resumed. <N> tickets in flight.`" + ADDITIONS,
}


def next_text(line, report=None):
    """The `next:` instruction for one check line, or None for `; takeoverContext not saved` and `rotation-check: cannot read ...`."""
    if line.endswith("; takeoverContext not saved") and report in PASS_REPORT:
        return PASS_REPORT[report].strip()  # the pass still ends with its report line
    if line.endswith("; takeoverContext not saved") or line.startswith("rotation-check:"):
        return None
    suffix = SUFFIX.search(line)
    base = line[: suffix.start()] if suffix else line
    text = next(t for pat, t in KINDS if re.match(pat, base)).replace("{reset}", reset_text(base) if base.startswith("rotate: ") else "")
    if suffix and suffix["pending"]:
        text += (
            " Take-over context is pending: post `Take-over context pending.`, and add `Take-over context <K>k.` to the report of the next working "
            f"turn whose check line ends `take-over context=<K>k (turn {suffix['pending']})`."
        )
    elif suffix:
        text += f" Take-over context is {suffix['k']}k: it goes in the take-over line (`Take-over context {suffix['k']}k.`)."
        if int(suffix["k"]) * 1000 >= SIZE_CAP:
            text += " That is still 220k or more, so the reset did not shrink the context (the send lacked a fresh context): add the Cleanup line `Reset did not shrink the context`."
    return text + PASS_REPORT[report] if report in PASS_REPORT else text


def main(argv=None):
    ap = argparse.ArgumentParser(description="Does the Chief of Staff session need a reset?")
    ap.add_argument("--hook", action="store_true")
    ap.add_argument("--record-takeover", action="store_true")
    ap.add_argument("--skill-commit", action="store_true")
    ap.add_argument("--pass", dest="report", choices=("take-over", "resume"))
    ap.add_argument("--next", dest="nxt", action="store_true")
    ap.add_argument("--reset-steps", choices=tuple(SENDS), help="print the reset steps for a mode and exit (the exit-2 item-count fallback)")
    args = ap.parse_args(argv)
    if args.reset_steps:
        print(GANTT + " Then " + reset_text(f"rotate: item count; mode {args.reset_steps}"))
        return 0
    path = Path(os.environ.get("COS_STATE_FILE") or ROOT / ".agent-team" / "state.json")
    if args.hook:
        return run_hook(path)
    try:
        if args.skill_commit:
            print(skill_commit())
            return 0
        state = read_state(path)
        sid = os.environ.get("CLAUDE_CODE_SESSION_ID")
        on_codex = not sid and mode_for(state)[1] == "codex"
        cursor_id = None if sid or on_codex else cursor_conversation()
        sid = sid or cursor_id or (codex_session() if on_codex else None)
        if sid and sid != state.get("chiefSessionId"):
            save_top(path, chiefSessionId=sid)
        line, tk = check(state, record=args.record_takeover, sid=sid, cursor=bool(cursor_id), fill=True, codex=on_codex)
    except Unreadable as e:
        print(f"rotation-check: cannot read {e}")
        return 2
    if tk and not save_top(path, takeoverContext=tk):
        line += "; takeoverContext not saved"
    print(line)
    if args.nxt:
        text = next_text(line, args.report or ("take-over" if args.record_takeover else None))
        if text:
            print(f"next: {text}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
