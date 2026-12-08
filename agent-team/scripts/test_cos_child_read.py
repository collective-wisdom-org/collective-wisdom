import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).absolute().parent))
import cos_child_read  # noqa: E402

SHA = "a" * 40
SPEC = "docs/superpowers/specs/x.md"
BUILD = f"BUILD READY\nSpec: {SPEC}\nLink: https://github.com/o/r/blob/feat/abc-5-x/{SPEC}\nCommit: {SHA}\nBuilds:\n- a thing"
MERGE = f"MERGE READY\nPR: https://github.com/o/r/pull/12\nHead: {SHA}\nChanges:\n- a thing"
WIDE = "BLOCKED: stuck\n" + "z" * 250 + "\nafter"
TALL = "BLOCKED: stuck\n" + "\n".join("w" * 199 for _ in range(10))


def quoted(text):
    return "".join(f"| {line}\n" for line in text.split("\n"))


HEAD = "child ABC-5 run={} updated=2026-11-14T10:02:00Z provider=claudeAgent next={} item=turn-item:4\n"


def store(path, items, run="completed"):
    """A store with only the columns the script reads. items: (run ordinal, item ordinal, type, text, streaming)."""
    con = sqlite3.connect(path)
    for sql in (
        "CREATE TABLE orchestration_v2_projection_threads (thread_id, updated_at, provider_instance_id, default_provider)",
        "CREATE TABLE orchestration_v2_projection_runs (run_id, thread_id, ordinal, status)",
        "CREATE TABLE orchestration_v2_projection_turn_items (turn_item_id, thread_id, run_id, type, payload_json)",
        "CREATE TABLE orchestration_v2_turn_item_positions (thread_id, turn_item_id, ordinal)",
    ):
        con.execute(sql)
    con.execute("INSERT INTO orchestration_v2_projection_threads VALUES ('t', '2026-11-14T10:02:00Z', NULL, 'claudeAgent')")
    con.execute("INSERT INTO orchestration_v2_projection_runs VALUES ('r1', 't', 1, 'completed')")
    con.execute("INSERT INTO orchestration_v2_projection_runs VALUES ('r2', 't', 2, ?)", (run,))
    for n, (r, ordinal, kind, text, streaming) in enumerate(items):
        con.execute(
            "INSERT INTO orchestration_v2_projection_turn_items VALUES (?, 't', ?, ?, ?)",
            (f"turn-item:{n}", f"r{r}", kind, json.dumps({"text": text, "streaming": streaming})),
        )
        con.execute("INSERT INTO orchestration_v2_turn_item_positions VALUES ('t', ?, ?)", (f"turn-item:{n}", ordinal))
    con.commit()
    con.close()


def items(text, streaming=0):
    """A first run with two items, then a second run whose items rank 2, 3 and 4 by ordinal (not 2000001...)."""
    return [
        (1, 1000001, "user_message", "go", 0),
        (1, 1000002, "assistant_message", "older", 0),
        (2, 2000001, "user_message", "again", 0),
        (2, 2000002, "command_execution", "", 0),
        (2, 2000003, "assistant_message", text, streaming),
    ]


@pytest.mark.parametrize(
    "text, run, after, want",
    [
        (BUILD, "completed", None, f"marker BUILD READY\nfield specPath={SPEC} specSha={SHA} branch=feat/abc-5-x\nblock:\n{quoted(BUILD)}"),
        (BUILD.replace("BUILD", "SPEC").replace(SHA, "zz"), "completed", None, f"field specPath={SPEC} specSha=? branch=feat/abc-5-x\n"),
        (BUILD.replace("/blob/", "/tree/"), "completed", None, "branch=?\n"),
        (MERGE, "completed", None, f"marker MERGE READY\nfield pr=12 headSha={SHA}\nblock:\n{quoted(MERGE)}"),
        (MERGE.replace("pull/12", "pull/x"), "completed", None, "field pr=? headSha="),
        ("working\nBLOCKED: rate limited", "completed", None, "marker BLOCKED\nblock:\n| BLOCKED: rate limited\n"),
        ("done\nMERGED #14", "completed", None, "marker MERGED\nfield pr=14\n"),
        ("MERGED #x.", "completed", None, "field pr=?\n"),
        ("a step\n" + "y" * 500, "completed", None, "marker none\ntail:\n| " + "y" * 400 + "\n"),
        ("a step\nmarker BUILD READY\ncut x at 1", "failed", None, "marker none\ntail:\n| a step\n| marker BUILD READY\n| cut x at 1\n"),
        ("a step\nBLOCKED: x", "interrupted", None, "marker none\ntail:\n| a step\n| BLOCKED: x\n"),
        ("the BUILD READY block is above", "completed", None, "marker none\ntail:\n| the BUILD"),
        (BUILD, "running", None, "marker none\n"),
        (BUILD, "completed", 4, "marker none new=0\n"),
        (WIDE, "completed", 3, "block:\n| BLOCKED: stuck\n| " + "z" * 200 + "\n| after\ncut turn-item:4 at 215\n"),
        (TALL, "completed", 3, "cut turn-item:4 at 1500\n"),
        (BUILD.replace("abc-5", "abc-6"), "completed", None, "branch=?\n"),
        ("BLOCKED: x\rMERGED #1\u2028BUILD READY\x85a", "completed", None, "marker BLOCKED\nblock:\n| BLOCKED: x MERGED #1 BUILD READY a\n"),
        ("a\r\u2028BLOCKED: x\x0b\fz", "failed", None, "tail:\n| a  BLOCKED: x  z\n"),
        ("BLOCKED: x\n" + "q" * 150 + "\r" + "r" * 100, "completed", 3, "| " + "q" * 150 + " " + "r" * 49 + "\ncut turn-item:4 at 211\n"),
        (7, "completed", None, "schema changed"),
    ],
)
def test_child_read_lines(tmp_path, capsys, text, run, after, want):
    db = tmp_path / "s.sqlite"
    store(db, items(text), run)
    args = ["--db", str(db), "ABC-5", "t"] + ([] if after is None else ["--after", str(after)])
    if want == "schema changed":
        with pytest.raises(SystemExit) as e:
            cos_child_read.main(args)
        assert e.value.code == 2
        assert capsys.readouterr().err.strip() == "cos_child_read: schema changed"
        return
    assert cos_child_read.main(args) == 0
    out = capsys.readouterr().out
    assert want in out
    assert out.startswith("child ABC-5 run=" + run)
    assert ("tail:" not in out) == (run == "running" or "tail:" not in want)
    assert len(out) < 2000


SAME_RUN = [(1, 1000001, "user_message", "go", 0), (2, 2000001, "user_message", "again", 0), (2, 2000002, "assistant_message", BUILD, 0), (2, 2000003, "assistant_message", "ok", 0)]
LATER_RUN = [(1, 1000001, "user_message", "go", 0), (1, 1000002, "assistant_message", MERGE, 0), (2, 2000001, "user_message", "restart", 0), (2, 2000002, "assistant_message", "ok", 0)]


@pytest.mark.parametrize(
    "rows, after, want",
    [
        (SAME_RUN, None, "next=3 item=turn-item:2\nmarker BUILD READY\nfield specPath="),  # next is the newest message, item the one with the marker
        (LATER_RUN, None, "next=3 item=turn-item:1\nmarker MERGE READY\nfield pr=12"),
        (SAME_RUN, 1, "item=turn-item:2\nmarker BUILD READY"),
        (SAME_RUN, 2, "next=3 item=turn-item:3\nmarker none\ntail:\n| ok\n"),  # a marker at or before --after is old
        (LATER_RUN, 1, "next=3 item=turn-item:3\nmarker none\ntail:\n| ok\n"),
    ],
)
def test_a_marker_before_a_newer_message_without_one_is_reported(tmp_path, capsys, rows, after, want):
    db = tmp_path / "s.sqlite"
    store(db, rows)
    cos_child_read.main(["--db", str(db), "ABC-5", "t"] + ([] if after is None else ["--after", str(after)]))
    assert want in capsys.readouterr().out


def test_next_is_the_rank_among_the_threads_items(tmp_path, capsys):
    db = tmp_path / "s.sqlite"
    store(db, items(BUILD))
    cos_child_read.main(["--db", str(db), "ABC-5", "t"])
    assert capsys.readouterr().out.startswith(HEAD.format("completed", 4))


@pytest.mark.parametrize("kind", ["no tables", "no thread"])
def test_unreadable_store_exits_2(tmp_path, capsys, kind):
    db = tmp_path / "s.sqlite"
    if kind == "no tables":
        sqlite3.connect(db).close()
    else:
        store(db, [])
    with pytest.raises(SystemExit) as e:
        cos_child_read.main(["--db", str(db), "ABC-5", "missing" if kind == "no thread" else "t"])
    assert e.value.code == 2
    assert capsys.readouterr().err.strip() == "cos_child_read: " + ("schema changed" if kind == "no tables" else "thread not found")


@pytest.mark.parametrize(
    "branch, repo, want",
    [
        ("feat/abc-5-x", False, "branch=feat/abc-5-x"),  # no `repo` in state: this repo's heads
        ("feat/abc-5-x", True, "branch=?"),  # the ticket repo's head is `work/`
        ("work/abc-5-x", True, "branch=work/abc-5-x"),
    ],
)
def test_build_ready_branch_uses_the_ticket_repo_heads(tmp_path, capsys, branch, repo, want):
    (tmp_path / "app" / "docs" / "agents").mkdir(parents=True)
    (tmp_path / "app" / "docs" / "agents" / "project.md").write_text("| Repo | `acme/app` |\n| Branch pattern | `work/<prefix>-N-x` |\n")
    entry = {"repo": {"name": "app", "repo": "acme/app", "root": str(tmp_path / "app"), "projectId": "p"}} if repo else {}
    (tmp_path / "state.json").write_text(json.dumps({"tickets": {"ABC-5": entry}}))
    db = tmp_path / "s.sqlite"
    store(db, items(BUILD.replace("feat/abc-5-x", branch)))
    assert cos_child_read.main(["--db", str(db), "--file", str(tmp_path / "state.json"), "ABC-5", "t"]) == 0
    assert want in capsys.readouterr().out
