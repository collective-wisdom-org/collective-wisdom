import importlib.util
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "agent_usage", Path(__file__).with_name("agent_usage.py")
)
agent_usage = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(agent_usage)


def line(rid, ts, inp, cache_read, out=100):
    usage = {
        "input_tokens": inp,
        "cache_read_input_tokens": cache_read,
        "output_tokens": out,
    }
    return json.dumps(
        {
            "type": "assistant",
            "requestId": rid,
            "timestamp": ts,
            "message": {"model": "claude-opus-5-5", "usage": usage},
        }
    )


IN = "2026-11-01T10:00:00Z"


@pytest.mark.parametrize(
    "root_reqs, sub_ctx, want_n, want_ctx, want_avg",
    [
        # r1 appears twice (deduped); the subagent's 900k context must not count.
        (
            [("r1", IN, 10, 20_000), ("r1", IN, 10, 20_000), ("r2", IN, 10, 60_000)],
            900_000,
            2,
            "60k",
            0.010,
        ),
        # r2 is before --since: it counts toward neither requests nor max context.
        (
            [("r1", IN, 5, 5_000), ("r2", "2026-10-30T10:00:00Z", 5, 500_000)],
            900_000,
            1,
            "5k",
            0.003,
        ),
    ],
)
def test_turns_report_ignores_subagents(
    tmp_path, capsys, monkeypatch, root_reqs, sub_ctx, want_n, want_ctx, want_avg
):
    proj = tmp_path / f"-Users-x-Documents-{agent_usage.PROJECT}"
    (proj / "sess1" / "subagents").mkdir(parents=True)
    (proj / "sess1.jsonl").write_text(
        "\n".join(line(r, ts, i, c) for r, ts, i, c in root_reqs)
    )
    (proj / "sess1" / "subagents" / "agent-1.jsonl").write_text(
        line("s1", IN, 10, sub_ctx)
    )
    argv = ["agent_usage", "--projects", str(tmp_path), "--turns"]
    argv += ["--since", "2026-11-01T00:00:00Z", "--until", "2026-11-02T00:00:00Z"]
    monkeypatch.setattr(sys, "argv", argv)
    agent_usage.main()
    out = capsys.readouterr().out
    row = next(
        ln for ln in out.split("root sessions (turns)")[1].splitlines() if "root " in ln
    )
    cols = row.split()
    assert (int(cols[-4]), cols[-3], float(cols[-2])) == (
        want_n,
        want_ctx,
        pytest.approx(want_avg, abs=1e-3),
    )


def user(ts, content="hello"):
    msg = {"role": "user", "content": content}
    return json.dumps({"type": "user", "timestamp": ts, "message": msg})


SID = "aaaaaaaa-0000-4000-8000-000000000001"


@pytest.mark.parametrize(
    "mode, sid, want",
    [
        ("--context", SID, "context=120030 started=2026-11-01T10:01:00Z"),
        ("--context", None, 2),
        ("--context", "missing", 2),
        ("--context", "../" + SID, 2),
        # Stops at the second human message; the tool result does not end the turn.
        ("--turns", SID, "80k"),
    ],
)
def test_context_and_start_ctx(tmp_path, capsys, monkeypatch, mode, sid, want):
    proj = tmp_path / f"-Users-x-Documents-{agent_usage.PROJECT}"
    (proj / SID / "subagents").mkdir(parents=True)
    result = [{"type": "tool_result", "content": "ok"}]
    (proj / f"{SID}.jsonl").write_text(
        "\n".join(
            [
                user("2026-11-01T10:00:00Z"),
                line("r1", "2026-11-01T10:01:00Z", 10, 10_000),
                line("r2", "2026-11-01T10:02:00Z", 10, 50_000),
                user("2026-11-01T10:03:00Z", result),
                line("r3", "2026-11-01T10:04:00Z", 10, 80_000),
                user("2026-11-01T10:05:00Z"),
                line("r4", "2026-11-01T10:06:00Z", 30, 120_000),
            ]
        )
    )
    (proj / SID / "subagents" / "agent-1.jsonl").write_text(
        line("s1", "2026-11-01T10:07:00Z", 10, 900_000)
    )
    if sid:
        monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", sid)
    else:
        monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    argv = ["agent_usage", "--projects", str(tmp_path), mode]
    argv += ["--since", "2026-11-01T00:00:00Z", "--until", "2026-11-02T00:00:00Z"]
    monkeypatch.setattr(sys, "argv", argv)
    if want == 2:
        with pytest.raises(SystemExit) as e:
            agent_usage.main()
        assert e.value.code == 2
        return
    agent_usage.main()
    out = capsys.readouterr().out
    if mode == "--context":
        assert out.strip() == want
    else:
        table = out.split("root sessions (turns)")[1]
        row = next(ln for ln in table.splitlines() if "root " in ln)
        assert row.split()[-1] == want


@pytest.mark.parametrize("mode", ["main", "worktree", "no-git"])
def test_project_name_is_main_checkout_dir(tmp_path, mode):
    root = tmp_path / "myapp"
    (root / "scripts").mkdir(parents=True)
    script = root / "scripts" / "agent_usage.py"
    script.touch()
    if mode != "no-git":
        git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
        subprocess.run([*git, "init", "-q"], check=True)
        subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "x"], check=True)
    if mode == "worktree":
        wt = tmp_path / "t3-ae642d70"
        subprocess.run([*git, "worktree", "add", "-q", str(wt)], check=True)
        (wt / "scripts").mkdir()
        script = wt / "scripts" / "agent_usage.py"
        script.touch()
    assert agent_usage.project_name(script.parent.parent) == "myapp"


def ev(ts, branch, **kw):
    # Compact separators, like Claude Code's transcripts; the --ticket pre-filter reads raw text.
    return json.dumps({"timestamp": ts, "gitBranch": branch, **kw}, separators=(",", ":"))


def asst(ts, branch, rid, tokens):
    usage = {"input_tokens": tokens}
    msg = {"model": "claude-opus-5-5", "usage": usage}
    return ev(ts, branch, type="assistant", requestId=rid, message=msg)


def human(ts, branch, content):
    return ev(ts, branch, type="user", message={"role": "user", "content": content})


# Opus input is $4 per million tokens, so 1_000_000 tokens cost $4.00.
TICKET_LINE = (
    "cost $19.20 API-equivalent, 4.8M tokens, spec $4.00 / build $14.00 / merge $1.20, "
    "2 child runs, wall 2h 03m"
)


def shared(pct):
    return TICKET_LINE.replace("API-equivalent,", f"API-equivalent ({pct} of the subscription),")


# usage is the Value cell of the user.md subscription row; None leaves the row out.
@pytest.mark.parametrize(
    "ticket, usage, want",
    [
        ("CW-57", None, TICKET_LINE),
        ("cw-57", None, TICKET_LINE),
        ("CW-57", "`12000`", shared("0.16%")),  # $19.20 of $12000
        ("CW-57", "`1000000`", shared("<0.01%")),
        ("CW-57", "`none`", TICKET_LINE),
        ("CW-57", "`0`", TICKET_LINE),
        ("CW-57", "`-5`", TICKET_LINE),
        ("CW-57", "`abc`", TICKET_LINE),
        ("CW-57", "`12,000`", TICKET_LINE),
        ("CW-99", None, 2),  # no sessions
        ("CW57", None, 2),  # not an ID
    ],
)
def test_ticket_line(tmp_path, capsys, monkeypatch, user_md, ticket, usage, want):
    user_md("me", usage)
    t3, b = "t3/abc", "feat/cw-57-foo"
    wt = tmp_path / f"-Users-x--t3-worktrees-{agent_usage.PROJECT}-t3-aaa"
    (wt / "s1" / "subagents").mkdir(parents=True)
    # Spec on the t3 branch, approval relay, build on the feature branch, a subagent in build.
    (wt / "s1.jsonl").write_text("\n".join([
        human("2026-11-01T10:00:00Z", t3, "Run /ship-loop for CW-57"),
        asst("2026-11-01T10:01:00Z", t3, "r1", 1_000_000),
        human("2026-11-01T10:10:00Z", b, "CHIEF OF STAFF: the user approved the spec"),
        asst("2026-11-01T10:11:00Z", b, "r2", 2_000_000),
    ]))
    (wt / "s1" / "subagents" / "agent-1.jsonl").write_text(
        asst("2026-11-01T10:12:00Z", b, "s1", 500_000)
    )
    # A continuation child starts in build, then the merge approval moves it to merge.
    (wt / "s2.jsonl").write_text("\n".join([
        human("2026-11-01T11:00:00Z", "feat/cw-57", "Act as the implementation sub-agent for this task. TEAM MODE. CONTINUE. Run /ship-loop. Do the build stage."),
        asst("2026-11-01T11:01:00Z", "feat/cw-57", "r3", 1_000_000),
        human("2026-11-01T12:00:00Z", "feat/cw-57", "CHIEF OF STAFF: the user approved the merge"),
        asst("2026-11-01T12:03:00Z", "feat/cw-57", "r4", 300_000),
    ]))
    # Neither of these belongs to CW-57: a longer number, and the root checkout.
    (wt / "s3.jsonl").write_text(asst("2026-11-01T10:00:00Z", "feat/cw-570-x", "r5", 9_000_000))
    root = tmp_path / f"-Users-x-Documents-{agent_usage.PROJECT}"
    root.mkdir()
    (root / "s4.jsonl").write_text(asst("2026-11-01T10:00:00Z", b, "r6", 9_000_000))
    monkeypatch.setattr(sys, "argv", ["agent_usage", "--projects", str(tmp_path), "--ticket", ticket])
    if want == 2:
        with pytest.raises(SystemExit) as e:
            agent_usage.main()
        assert e.value.code == 2
        assert capsys.readouterr().out == ""
        return
    agent_usage.main()
    assert capsys.readouterr().out.strip() == want


def cursor_store(proj, aid, msgs, runs, ref, results=None):
    """Write a Cursor index.db (only the columns agent_usage reads) and transcript for one agent. results (turn number to result text) adds a result column."""
    store = proj / "sdk-agent-store" / aid
    store.mkdir(parents=True)
    db = sqlite3.connect(store / "index.db")
    db.execute("create table agents (agent_id, workspace_ref)")
    db.execute(f"create table runs (agent_id, turn_number, model, usage_json, started_at, created_at{', result' * (results is not None)})")
    db.execute("insert into agents values (?, ?)", (aid, str(ref)))
    for t, m, u, ts in runs:
        row = (aid, t, m, u and json.dumps(u), ts, ts) + ((results.get(t, ""),) if results is not None else ())
        db.execute(f"insert into runs values ({','.join('?' * len(row))})", row)
    db.commit()
    db.close()
    (proj / "agent-transcripts" / aid).mkdir(parents=True)
    wrap = lambda m: {"role": "user", "message": {"content": [{"type": "text", "text": f"<user_query>\n{m}\n</user_query>"}]}}
    (proj / "agent-transcripts" / aid / f"{aid}.jsonl").write_text("\n".join(json.dumps(wrap(m)) for m in msgs))


OPUS, T0, T1 = "claude-opus-5-5", "2026-11-01T10:01:00Z", "2026-11-01T10:31:00Z"
# Opus: 1.5M input less 0.5M of cache is 1M at $4, 40k out at $20, 400k read at $0.20, 100k written at $5 (5 minute rate): $5.38.
PRICED = {"inputTokens": 1_500_000, "cacheReadTokens": 400_000, "cacheWriteTokens": 100_000, "outputTokens": 40_000}
# One Auto run of the WISE-441 trial: 383k input and 343k read, so 40k net input at $10, 343k read at $0.50, 4k out at $50.
AUTO = {"inputTokens": 383_000, "cacheReadTokens": 343_000, "outputTokens": 4_000}
HERE = "Branch: feat/cw-57-foo. Create it yourself."
BOTH = "cost $9.38 API-equivalent (0.40% of the subscription), Cursor $5.38, 2.5M tokens, spec $9.38 / build $0.00 / merge $0.00, 2 child runs, wall 0h 30m"
ONLY_CLAUDE = "cost $4.00 API-equivalent (0.40% of the subscription), 1.0M tokens, spec $4.00 / build $0.00 / merge $0.00, 1 child run, wall 0h 00m"


# Each session is (messages, runs, workspace); claude says whether a Claude Code session ($4.00) ran feat/cw-57-foo too.
@pytest.mark.parametrize(
    "claude, sessions, bad, want",
    [
        # a cancelled run (no usage) adds nothing
        (True, [([HERE], [(1, "default", None, T0), (2, OPUS, PRICED, T1)], "/none")], False, BOTH),
        # an unreadable store may hold this ticket's work: the cost is unknown, not lower
        (True, [([HERE], [(2, OPUS, PRICED, T1)], "/none")], True,
         "cost unknown (cannot read a Cursor store; $9.38 priced), 2.5M tokens, spec $9.38 / build $0.00 / merge $0.00, 2 child runs, wall 0h 30m"),
        # the branch only from git in the workspace
        (True, [(["go"], [(2, OPUS, PRICED, T1)], "git")], False, BOTH),
        # a run with no price, or no model, makes the whole cost unknown but keeps the priced dollars
        (True, [([HERE], [(2, OPUS, PRICED, T1), (3, "gemini-4-argon", {"inputTokens": 100_000}, T1), (4, None, {"inputTokens": 100_000}, T1)], "/none")], False,
         "cost unknown (no price for gemini-4-argon, unknown model; $9.38 priced), 2.7M tokens, spec $9.38 / build $0.00 / merge $0.00, 2 child runs, wall 0h 30m"),
        # each routed Cursor model gives dollars, not cost unknown: 1M input at the input rate, 40k out, 400k read, 100k written at the input rate
        (False, [([HERE], [(1, "grok-4.7", PRICED, T1)], "/none")], False,
         "cost $2.64 API-equivalent (0.00% of the subscription), Cursor $2.64, 1.5M tokens, spec $2.64 / build $0.00 / merge $0.00, 1 child run, wall 0h 00m"),
        (False, [([HERE], [(1, "composer-2.5", PRICED, T1)], "/none")], False,
         "cost $0.73 API-equivalent (0.00% of the subscription), Cursor $0.73, 1.5M tokens, spec $0.73 / build $0.00 / merge $0.00, 1 child run, wall 0h 00m"),
        # Auto runs (token counts of WISE-441 trial runs) are priced at the ceiling rate and the line says so: 383k input, 343k read, 4k out is $0.77
        (False, [([HERE], [(1, "default", AUTO, T1)], "/none")], False,
         "cost $0.77 API-equivalent (0.00% of the subscription), Cursor $0.77 (Auto at the ceiling rate), 0.4M tokens, spec $0.77 / build $0.00 / merge $0.00, 1 child run, wall 0h 00m"),
        # an Auto run beside a run on an unpriced model is still cost unknown
        (False, [([HERE], [(1, "default", AUTO, T0), (2, "gemini-4-argon", {"inputTokens": 100_000}, T1)], "/none")], False,
         "cost unknown (no price for gemini-4-argon; $0.77 priced), 0.5M tokens, spec $0.77 / build $0.00 / merge $0.00, 1 child run, wall 0h 30m"),
        (True, [(["Branch: feat/cw-570-x"], [(2, OPUS, PRICED, T1)], "/none")], False, ONLY_CLAUDE),
        # infra/ branches count for the ticket on both sides, and infra/cw-570 is not cw-57
        ("infra/cw-57-foo", [(["Branch: infra/cw-570-x"], [(2, OPUS, PRICED, T1)], "/none")], False, ONLY_CLAUDE),
        (False, [(["Branch: infra/cw-57-foo"], [(2, OPUS, PRICED, T1)], "/none")], False,
         "cost $5.38 API-equivalent (0.00% of the subscription), Cursor $5.38, 1.5M tokens, spec $5.38 / build $0.00 / merge $0.00, 1 child run, wall 0h 00m"),
        (False, [(["Branch: feat/cw-570-x"], [(2, OPUS, PRICED, T1)], "/none")], False, 2),
        # an unreadable store does not give a ticket with no session a cost: no_hands relies on exit 2 for it
        (False, [(["Branch: feat/cw-570-x"], [(2, OPUS, PRICED, T1)], "/none")], True, 2),
        # a relay in turn 2 puts turn 1 in spec and turns 2 and 3 in build; 200k input is $0.80 a run
        (False, [([HERE, "CHIEF OF STAFF: the user approved the spec", "go"], [(n, OPUS, {"inputTokens": 200_000}, T1) for n in (1, 2, 3)], "/none")], False,
         "cost $2.40 API-equivalent (0.00% of the subscription), Cursor $2.40, 0.6M tokens, spec $0.80 / build $1.60 / merge $0.00, 1 child run, wall 0h 00m"),
    ],
)
def test_ticket_line_with_cursor(tmp_path, capsys, monkeypatch, user_md, claude, sessions, bad, want):
    user_md("me", "`1000`")
    wt = tmp_path / f"-Users-x--t3-worktrees-{agent_usage.PROJECT}-t3-aaa"
    wt.mkdir()
    if claude:
        (wt / "s1.jsonl").write_text(asst(T0, claude if isinstance(claude, str) else "feat/cw-57-foo", "r1", 1_000_000))
    ws = tmp_path / "ws"
    subprocess.run(["git", "init", "-q", "-b", "feat/cw-57-foo", str(ws)], check=True)
    cur = tmp_path / "cursor" / wt.name
    for i, (msgs, runs, ref) in enumerate(sessions):
        cursor_store(cur, f"agent-{i}", msgs, runs, ws if ref == "git" else ref)
    if bad:
        (cur / "sdk-agent-store" / "bad").mkdir()
        (cur / "sdk-agent-store" / "bad" / "index.db").write_text("not a database")
    argv = ["agent_usage", "--projects", str(tmp_path), "--cursor-projects", str(tmp_path / "cursor"), "--ticket", "CW-57"]
    monkeypatch.setattr(sys, "argv", argv)
    if want == 2:
        with pytest.raises(SystemExit) as e:
            agent_usage.main()
        assert e.value.code == 2
        return
    agent_usage.main()
    out, err = capsys.readouterr()
    assert out.strip() == want
    assert ("cannot read" in err) == bad


# --cursor-agent: stores hold agent-1 (runs given out of turn order, with results) and agent-2 (no result column); want is the (runs, results) printed, or 2 for an exit 2.
MS0, MS1 = 1_793_527_260_000, 1_793_529_060_000  # T0 and T1 in ms since epoch
@pytest.mark.parametrize(
    "agent, extra, want",
    [
        # turn order, input net of cache, an unpriced or missing model kept, a run without usage left out of runs;
        # results in turn order from every run: turn 3 has a result and no usage (kept), turn 2 has an empty result (left out)
        ("agent-1", None, ([
            {"at": MS0, "model": OPUS, "input": 1_000_000, "output": 40_000, "read": 400_000, "write": 100_000},
            {"at": MS1, "model": None, "input": 100_000, "output": 0, "read": 0, "write": 0},
        ], ["first reply", "third reply"])),
        ("agent-3", None, 2),
        # an unreadable store might hold the agent
        ("agent-3", "bad store", 2),
        # an unreadable store beside the one that has the agent changes nothing; a store without a result column gives no results
        ("agent-2", "bad store", ([{"at": MS0, "model": "gemini-4-argon", "input": 5, "output": 0, "read": 0, "write": 0}], [])),
        ("agent-4", "bad usage", 2),
        ("../agent-1", None, 2),
    ],
)
def test_cursor_agent(tmp_path, capsys, monkeypatch, agent, extra, want):
    cur = tmp_path / "cursor" / "proj"
    cursor_store(cur, "agent-1", ["go"], [(2, None, {"inputTokens": 100_000}, T1), (3, "default", None, T1), (1, OPUS, PRICED, T0)], "/none", {1: "first reply", 2: "", 3: "third reply"})
    cursor_store(tmp_path / "cursor" / "other", "agent-2", ["go"], [(1, "gemini-4-argon", {"inputTokens": 5}, T0)], "/none")
    if extra == "bad store":
        (cur / "sdk-agent-store" / "bad").mkdir()
        (cur / "sdk-agent-store" / "bad" / "index.db").write_text("not a database")
    if extra == "bad usage":
        cursor_store(cur, "agent-4", ["go"], [(1, OPUS, 5, T0)], "/none")
    monkeypatch.setattr(sys, "argv", ["agent_usage", "--cursor-projects", str(tmp_path / "cursor"), "--cursor-agent", agent])
    if want == 2:
        with pytest.raises(SystemExit) as e:
            agent_usage.main()
        assert e.value.code == 2
        assert capsys.readouterr().out == ""
        return
    agent_usage.main()
    assert json.loads(capsys.readouterr().out) == {"runs": want[0], "results": want[1]}


def context_store(proj, aid, turns, events=True):
    """A Cursor index.db with run_events. turns are (turn number, usage or None, call_id prefixes): each call is logged
    twice (running, completed) as the real store does, after a non-call event."""
    store = proj / "sdk-agent-store" / aid
    store.mkdir(parents=True)
    db = sqlite3.connect(store / "index.db")
    db.execute("create table agents (agent_id, workspace_ref)")
    db.execute("create table runs (run_id, agent_id, turn_number, model, usage_json, started_at, created_at)")
    db.execute("create table run_events (run_id, payload_json)")
    db.execute("insert into agents values (?, '/none')", (aid,))
    for t, usage, calls in turns:
        ts = T0 if t == 1 else T1
        db.execute("insert into runs values (?, ?, ?, null, ?, ?, ?)", (f"run-{t}", aid, t, usage and json.dumps(usage), ts, ts))
        msgs = [{"type": "assistant"}] + [{"type": "tool_call", "call_id": f"{c}\nfc_x_{i}"} for c in calls for i in (0, 1)]
        for m in msgs:
            db.execute("insert into run_events values (?, ?)", (f"run-{t}", json.dumps({"message": m})))
    if not events:
        db.execute("drop table run_events")
    db.commit()
    db.close()


# "call-u1-0" and "call-u1-1" are parallel calls of one request.
@pytest.mark.parametrize(
    "agent, turns, extra, want",
    [
        ("agent-1", [(1, {"inputTokens": 28_000}, [])], None, 28_000),  # no tool calls: one request, the prompt itself
        ("agent-1", [(1, {"inputTokens": 90_000}, ["call-u1-0", "call-u1-1"])], None, 45_000),  # 2 requests: sum // 2
        ("agent-1", [(1, {"inputTokens": 10_000}, []), (2, {"inputTokens": 50_000}, [])], None, 50_000),  # latest turn wins
        ("agent-1", [(1, {"inputTokens": 20_000}, []), (2, None, ["call-u1-0"])], None, 20_000),  # a running or cancelled turn has no usage
        ("agent-1", [(1, None, [])], None, None),  # no usage yet
        ("agent-1", [(1, {"inputTokens": 5}, [])], "no run_events", LookupError),
        ("agent-1", [(1, 5, [])], None, LookupError),  # usage that is not a record
        ("agent-9", [(1, {"inputTokens": 5}, [])], None, LookupError),  # no store has the agent
        ("agent-9", [(1, {"inputTokens": 5}, [])], "bad store", LookupError),  # an unreadable store might hold it
    ],
)
def test_cursor_context(tmp_path, agent, turns, extra, want):
    proj = tmp_path / "proj"
    context_store(proj, "agent-1", turns, events=extra != "no run_events")
    if extra == "bad store":
        (proj / "sdk-agent-store" / "bad").mkdir()
        (proj / "sdk-agent-store" / "bad" / "index.db").write_text("not a database")
    if want is LookupError:
        with pytest.raises(LookupError):
            agent_usage.cursor_context(tmp_path, agent)
    else:
        got = agent_usage.cursor_context(tmp_path, agent)
        assert got is None if want is None else got == (want, agent_usage.parse_ts(T0))


@pytest.mark.parametrize("turns, turn, want", [
    ([(1, {"inputTokens": 10_000}, []), (2, {"inputTokens": 50_000}, [])], 1, 10_000),  # turn= reads that run, not the latest
    ([(1, {"inputTokens": 10_000}, []), (2, None, [])], 2, None),  # a running turn has no usage
    ([(1, {"inputTokens": 10_000}, [])], 7, None),  # no such turn
])
def test_cursor_context_reads_the_asked_for_turn(tmp_path, turns, turn, want):
    context_store(tmp_path / "proj", "agent-1", turns)
    got = agent_usage.cursor_context(tmp_path, "agent-1", turn)
    assert got is None if want is None else got[0] == want
    assert agent_usage.cursor_latest_turn(tmp_path, "agent-1") == max(t[0] for t in turns)  # running turns count
    with pytest.raises(LookupError):
        agent_usage.cursor_latest_turn(tmp_path, "agent-9")


def cx(ts, kind, **payload):
    """One Codex rollout line: session_meta, turn_context or event_msg."""
    return json.dumps({"timestamp": ts, "type": "event_msg" if kind in ("user_message", "token_count") else kind, "payload": {"type": kind, **payload}})


def cx_meta(cwd, sid="s1"):
    return json.dumps({"timestamp": T0, "type": "session_meta", "payload": {"id": sid, "cwd": cwd, "timestamp": T0}})


def cx_tok(ts, inp=0, cached=0, write=0, out=0, reasoning=0, last=None):
    """A token_count event whose running total is the given kinds; last is last_token_usage.input_tokens."""
    total = {"input_tokens": inp, "cached_input_tokens": cached, "cache_write_input_tokens": write, "output_tokens": out, "reasoning_output_tokens": reasoning}
    return cx(ts, "token_count", info={"total_token_usage": total, "last_token_usage": {"input_tokens": last if last is not None else inp}})


def cx_home(tmp_path, cwd, lines, sid="s1", archived=False):
    """Write one rollout under a fake Codex home and return the home."""
    home = tmp_path / "codex"
    folder = home / "archived_sessions" if archived else home / "sessions" / "2026" / "11" / "01"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"rollout-2026-11-01T10-00-00-{sid}.jsonl").write_text("\n".join([cx_meta(cwd, sid), *lines]))
    return home


CHILD = f"/Users/x/.t3/worktrees/{agent_usage.PROJECT}/t3-aaa"
ROOTDIR = f"/Users/x/Documents/{agent_usage.PROJECT}"
GPT = "gpt-6-astra"
TURN = lambda m: cx(T0, "turn_context", model=m)


# Each case is the rollout's lines after session_meta and the (model, billed tokens, dollars or None) of each request it should give.
@pytest.mark.parametrize(
    "lines, want",
    [
        # kinds: 1.5M input less 0.5M of cache is 1M at $4, 40k out at $20 (reasoning is inside it), 400k read, 100k written: $5.38
        ([TURN(OPUS), cx_tok(T0, 1_500_000, 400_000, 100_000, 40_000, reasoning=30_000)], [(OPUS, 1_540_000, 5.38)]),
        # a repeated event, a null info and an info with no total count once
        ([TURN(OPUS), cx_tok(T0, 1_000_000), cx_tok(T0, 1_000_000), cx(T1, "token_count", info=None), cx(T1, "token_count", info={})], [(OPUS, 1_000_000, 4.0)]),
        # a total that fell is a counter restart: the new total is a request of its own, and later events count from it
        ([TURN(OPUS), cx_tok(T0, 1_000_000), cx_tok(T1, 900_000), cx_tok(T1, 900_000), cx_tok(T1, 1_000_000)], [(OPUS, 1_000_000, 4.0), (OPUS, 900_000, 3.6), (OPUS, 100_000, 0.4)]),
        # each request is the change in the running total, priced at the model of the latest turn
        ([TURN(OPUS), cx_tok(T0, 1_000_000), TURN(GPT), cx_tok(T1, 1_500_000)], [(OPUS, 1_000_000, 4.0), (GPT, 500_000, None)]),
        # a model with no price, or no turn_context, keeps its tokens and has no dollars
        ([TURN(GPT), cx_tok(T0, 1_000_000)], [(GPT, 1_000_000, None)]),
        ([cx_tok(T0, 1_000_000)], [(None, 1_000_000, None)]),
        # a negative field counts as 0: without that, the second total (700k) would look like a counter restart
        ([TURN(OPUS), cx_tok(T0, 1_000_000), cx_tok(T1, 1_200_000, out=-500_000)], [(OPUS, 1_000_000, 4.0), (OPUS, 200_000, 0.8)]),
        # the line Codex is still writing is skipped
        ([TURN(OPUS), cx_tok(T0, 1_000_000), '{"timestamp": "2026-11-01T10:3', ""], [(OPUS, 1_000_000, 4.0)]),
        # a line nested too deep for the JSON parser is skipped too
        ([TURN(OPUS), cx_tok(T0, 1_000_000), "[" * 100_000], [(OPUS, 1_000_000, 4.0)]),
    ],
)
def test_read_codex_requests(tmp_path, lines, want):
    s = agent_usage.read_codex(cx_home(tmp_path, CHILD, lines))[0]
    assert [(m, n, p and round(sum(p.values()), 2)) for _, m, _, p, n, _ in s["runs"]] == want


def test_read_codex_skips_other_projects_and_reads_archives_once(tmp_path):
    home = cx_home(tmp_path, "/Users/x/other-app", [TURN(OPUS), cx_tok(T0, 1000)], "s1")
    cx_home(tmp_path, ROOTDIR, [TURN(OPUS), cx_tok(T0, 1000)], "s2", archived=True)
    cx_home(tmp_path, ROOTDIR, [TURN(OPUS), cx_tok(T0, 1000)], "s2")
    assert [(s["id"], s["root"]) for s in agent_usage.read_codex(home)] == [("s2", True)]


BRANCH = "Branch: feat/cw-57-foo. Create it yourself."
CODEX_UNREADABLE = "cost unknown (cannot read a Codex session; $4.00 priced), 1.0M tokens, spec $4.00 / build $0.00 / merge $0.00, 1 child run, wall 0h 00m"


# lines are a rollout in this project's worktree (cwd "git": one whose branch only git knows; "root": the root checkout).
@pytest.mark.parametrize(
    "cwd, lines, bad, want",
    [
        # a relay puts the second request in build; a priced model gives dollars
        ("wt", [cx(T0, "user_message", message=BRANCH), TURN(OPUS), cx_tok(T0, 1_000_000), cx(T1, "user_message", message="CHIEF OF STAFF: the user approved the spec"), cx_tok(T1, 1_500_000)], False,
         "cost $6.00 API-equivalent, Codex $6.00, 1.5M tokens, spec $4.00 / build $2.00 / merge $0.00, 1 child run, wall 0h 30m"),
        ("git", [cx(T0, "user_message", message="go"), TURN(OPUS), cx_tok(T0, 1_000_000)], False,
         "cost $4.00 API-equivalent, Codex $4.00, 1.0M tokens, spec $4.00 / build $0.00 / merge $0.00, 1 child run, wall 0h 00m"),
        ("wt", [cx(T0, "user_message", message=[{"type": "input_text", "text": BRANCH}]), TURN(OPUS), cx_tok(T0, 1_000_000)], False,
         "cost $4.00 API-equivalent, Codex $4.00, 1.0M tokens, spec $4.00 / build $0.00 / merge $0.00, 1 child run, wall 0h 00m"),
        # GPT has no price: the cost is unknown, not zero
        ("wt", [cx(T0, "user_message", message=BRANCH), TURN(GPT), cx_tok(T0, 1_000_000)], False,
         f"cost unknown (no price for {GPT}; $0.00 priced), 1.0M tokens, spec $0.00 / build $0.00 / merge $0.00, 1 child run, wall 0h 00m"),
        # a rollout that cannot be read may hold this ticket's work
        ("wt", [cx(T0, "user_message", message=BRANCH), TURN(OPUS), cx_tok(T0, 1_000_000)], True, CODEX_UNREADABLE),
        # another ticket's branch, a root session and an unreadable rollout with no ticket session are not this ticket
        ("wt", [cx(T0, "user_message", message="Branch: feat/cw-570-x"), TURN(OPUS), cx_tok(T0, 1_000_000)], False, 2),
        ("root", [cx(T0, "user_message", message=BRANCH), TURN(OPUS), cx_tok(T0, 1_000_000)], True, 2),
    ],
)
def test_ticket_line_with_codex(tmp_path, capsys, monkeypatch, cwd, lines, bad, want):
    ws = tmp_path / "worktrees" / agent_usage.PROJECT / "ws"
    subprocess.run(["git", "init", "-q", "-b", "feat/cw-57-foo", str(ws)], check=True)
    home = cx_home(tmp_path, {"wt": CHILD, "git": str(ws), "root": ROOTDIR}[cwd], lines)
    if bad:
        (home / "sessions" / "2026" / "11" / "01" / "rollout-bad.jsonl").mkdir()  # opening a folder fails
    monkeypatch.setattr(sys, "argv", ["agent_usage", "--projects", str(tmp_path), "--codex-home", str(home), "--ticket", "CW-57"])
    if want == 2:
        with pytest.raises(SystemExit) as e:
            agent_usage.main()
        assert e.value.code == 2
        return
    agent_usage.main()
    out, err = capsys.readouterr()
    assert out.strip() == want
    assert ("cannot read" in err) == bad


def test_window_report_has_codex_rows_and_unpriced_lines(tmp_path, capsys, monkeypatch):
    home = cx_home(tmp_path, ROOTDIR, [cx(T0, "user_message", message="plan the week"), TURN(OPUS), cx_tok(T0, 1_000_000)], "11112222")
    cx_home(tmp_path, CHILD, [cx(T0, "user_message", message=BRANCH), TURN(GPT), cx_tok(T0, 2_000_000)], "33334444")
    argv = ["agent_usage", "--projects", str(tmp_path), "--cursor-projects", str(tmp_path / "none"), "--codex-home", str(home)]
    monkeypatch.setattr(sys, "argv", argv + ["--since", "2026-11-01T00:00:00Z", "--until", "2026-11-02T00:00:00Z"])
    agent_usage.main()
    out = capsys.readouterr().out
    assert next(ln for ln in out.splitlines() if ln.startswith("root codex")).split()[:5] == ["root", "codex", "11112222", "plan", "the"]
    assert "not priced: gpt-6-astra 1 runs, 2.0M tokens" in out


# (tokens, started) of the session's latest request: last_token_usage.input_tokens, not the running total
@pytest.mark.parametrize(
    "session, lines, want",
    [
        ("s1", [cx_tok(T0, 50_000, last=50_000), cx_tok(T1, 120_000, last=70_000)], (70_000, agent_usage.parse_ts(T0))),
        ("s1", [cx_tok(T0, 50_000, last=50_000), cx(T1, "token_count", info=None)], (50_000, agent_usage.parse_ts(T0))),
        ("s1", [cx(T0, "user_message", message="hi"), cx(T0, "token_count", info=None)], None),  # no usage yet
        ("s2", [cx_tok(T0, 50_000)], LookupError),  # no rollout of that session
        ("../s1", [cx_tok(T0, 50_000)], LookupError),
    ],
)
def test_codex_context(tmp_path, session, lines, want):
    home = cx_home(tmp_path, ROOTDIR, lines)
    if want is LookupError:
        with pytest.raises(LookupError):
            agent_usage.codex_context(home, session)
    else:
        assert agent_usage.codex_context(home, session) == want
