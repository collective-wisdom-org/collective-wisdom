import os
import subprocess
import sys
from pathlib import Path

import pytest

import project_config

TABLE = """| Key | Value |
|---|---|
| Issue identifier prefix (`<PREFIX>`) | `ABC` |
| Repo (`<owner>/<repo>`) | `me/thing` (<https://github.com/me/thing>) |
| Branch pattern | `work/<prefix>-N-short-title` |
| Migrations directory | none (TODO(owner): set a path) |
"""


def test_reads_values_and_treats_none_as_unset(tmp_path, monkeypatch):
    md = tmp_path / "project.md"
    md.write_text(TABLE)
    monkeypatch.setenv("PROJECT_MD", str(md))
    assert project_config.prefix() == "ABC"
    assert project_config.repo() == "me/thing"
    assert project_config.branch_head() == "work/"
    assert project_config.migrations_dir() is None
    assert project_config.ticket_re(anchored=True).match("ABC-12")
    assert not project_config.ticket_re(anchored=True).match("XYZ-12")


@pytest.mark.parametrize(
    "cell, expect",
    [("`on`", "on"), ("`on` (default)", "on"), ("on", "on"), ("  yes ", "yes"), ("", None), ("TODO(owner)", None)],
)
def test_setting_reads_a_cell_with_or_without_backticks(cell, expect):
    rows = project_config._parse(f"| Key | Value |\n|---|---|\n| Flag (on or off) | {cell} |\n")
    assert project_config.setting("Flag", rows) == expect
    assert project_config.setting("Missing", rows) is None


def _tracker(tmp_path, monkeypatch, row):
    md = tmp_path / "project.md"
    md.write_text("| Key | Value |\n|---|---|\n" + row)
    monkeypatch.setenv("PROJECT_MD", str(md))
    return project_config.tracker()


def test_tracker_defaults_to_linear(tmp_path, monkeypatch):
    assert _tracker(tmp_path, monkeypatch, "| Repo | `me/thing` |\n") == "linear"
    assert _tracker(tmp_path, monkeypatch, "| Tracker (`linear`, `github` or `jira`) | |\n") == "linear"
    assert _tracker(tmp_path, monkeypatch, "| Tracker (`linear`, `github` or `jira`) | TODO(owner) |\n") == "linear"


def test_tracker_reads_value_lowercased(tmp_path, monkeypatch):
    row = "| Tracker (`linear`, `github` or `jira`) | `{}` |\n"
    assert _tracker(tmp_path, monkeypatch, row.format("github")) == "github"
    assert _tracker(tmp_path, monkeypatch, row.format("GitHub")) == "github"
    assert _tracker(tmp_path, monkeypatch, row.format("jira")) == "jira"


def test_tracker_ignores_scope_row(tmp_path, monkeypatch):
    scope = "| Tracker scope (<TEAM>) | `engineering` |\n"
    assert _tracker(tmp_path, monkeypatch, scope) == "linear"
    row = "| Tracker (`linear`, `github` or `jira`) | `github` |\n"
    assert _tracker(tmp_path, monkeypatch, scope + row) == "github"


def test_tracker_rejects_unknown_value(tmp_path, monkeypatch):
    with pytest.raises(SystemExit) as e:
        _tracker(tmp_path, monkeypatch, "| Tracker (`linear`, `github` or `jira`) | `trello` |\n")
    assert "linear" in str(e.value)


def test_tracker_missing_file_is_linear(tmp_path, monkeypatch):
    monkeypatch.setenv("PROJECT_MD", str(tmp_path / "nope.md"))
    assert project_config.tracker() == "linear"


def test_approval_setting_ignores_a_local_branch_named_origin_main(tmp_path, monkeypatch):
    def git(*args, cwd=tmp_path / "work"):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True, capture_output=True)

    def commit(tolerance, msg):
        (tmp_path / "work" / "docs" / "agents").mkdir(parents=True, exist_ok=True)
        (tmp_path / "work" / "docs" / "agents" / "project.md").write_text(f"| Approval risk tolerance | `{tolerance}` |\n")
        git("add", "-A")
        git("commit", "-m", msg)

    git("init", "--bare", "-b", "main", str(tmp_path / "origin.git"), cwd=tmp_path)
    git("init", "-b", "main", str(tmp_path / "work"), cwd=tmp_path)
    git("remote", "add", "origin", str(tmp_path / "origin.git"))
    commit("strict", "strict")
    git("push", "origin", "main")
    git("checkout", "-b", "origin/main")  # a local branch that shadows the remote-tracking ref
    commit("permissive", "permissive")
    monkeypatch.setattr(project_config, "root", lambda: tmp_path / "work")
    assert project_config.approval_setting() == ("strict", "")


def _set_project_md(tmp_path, monkeypatch, row):
    md = tmp_path / "project.md"
    md.write_text("| Key | Value |\n|---|---|\n| Branch pattern | `feat/<prefix>-N-x` |\n" + row)
    monkeypatch.setenv("PROJECT_MD", str(md))


@pytest.mark.parametrize("row,want", [
    ("", "main"),
    ("| Merge target branch | none |\n", "main"),
    ("| Merge target branch | |\n", "main"),
    ("| Merge target branch | TODO(owner): pick one |\n", "main"),
    ("| Merge target branch | `dev` |\n", "dev"),
    ("| Merge target branch | `release/next` |\n", "release/next"),
    ("| Merge target branch | `-x` |\n", None),
    ("| Merge target branch | `a..b` |\n", None),
    ("| Merge target branch | `dev.lock` |\n", None),
    ("| Merge target branch | `a b` |\n", None),
    ("| Merge target branch | `feat//x` |\n", None),
    ("| Merge target branch | `dev/` |\n", None),
    ("| Merge target branch | `.dev` |\n", None),
])
def test_target_branch(tmp_path, monkeypatch, row, want):
    _set_project_md(tmp_path, monkeypatch, row)
    if want is None:
        with pytest.raises(SystemExit, match="Merge target branch"):
            project_config.target_branch()
    else:
        assert project_config.target_branch() == want


def _file(target, tolerance="permissive"):
    row = f"| Merge target branch | `{target}` |\n" if target else ""
    return f"{row}| Approval risk tolerance | `{tolerance}` |\n"


# target: what the root checkout's project.md names. tree: what the current worktree's project.md names (None: the same).
@pytest.mark.parametrize("target,committed,want,tree", [
    ("dev", _file("dev"), ("permissive", ""), None),
    ("main", _file(None, "balanced"), ("balanced", ""), None),
    ("feat/next", _file("feat/next"), "strict", None),
    ("dev", _file("main"), "strict", None),
    ("dev", _file(None), "strict", None),
    ("main", _file("dev"), "strict", None),
    ("dev", _file("-x"), "strict", None),
    ("-x", _file("-x"), "strict", None),
    # a worktree that names another target changes nothing: the root's row decides
    ("main", _file("x"), "strict", "x"),
    ("dev", _file("dev"), ("permissive", ""), "main"),
    ("feat/next", _file("dev"), "strict", "dev"),
])
def test_approval_setting_follows_the_target(tmp_path, monkeypatch, target, committed, want, tree):
    _set_project_md(tmp_path, monkeypatch, f"| Merge target branch | `{tree or target}` |\n")
    root = tmp_path / "root" / "docs" / "agents"
    root.mkdir(parents=True)
    (root / "project.md").write_text(f"| Branch pattern | `feat/<prefix>-N-x` |\n| Merge target branch | `{target}` |\n")
    calls = []

    def fake(cmd):
        calls.append(cmd)
        if cmd[1] == "worktree":
            return f"worktree {tmp_path / 'root'}\nHEAD x\n\nworktree {tmp_path}\nHEAD y\n"
        return committed

    got = project_config.approval_setting(fake)
    assert (got if isinstance(want, tuple) else got[0]) == want
    listing = ["git", "worktree", "list", "--porcelain"]
    if want != "strict":
        assert calls == [
            listing,
            ["git", "fetch", "origin", target],
            ["git", "show", f"refs/remotes/origin/{target}:docs/agents/project.md"],
        ]
    if target.startswith(("feat/", "-")):
        assert calls == [listing]


@pytest.mark.parametrize(
    "text, expect",
    [
        ("| Approver | x |\n", "off"),
        ("| Review after conflict resolution (`off` or `on`) | `off`. text |\n", "off"),
        ("| Review after conflict resolution (`off` or `on`) | `on`. text |\n", "on"),
        ("| Review after conflict resolution (`off` or `on`) | `ON`. text |\n", "on"),
        ("| Review after conflict resolution (`off` or `on`) | `maybe` |\n", "on"),
        ("| Review after conflict resolution (`off` or `on`) | TODO(x) |\n", "on"),
        (OSError("no git"), "on"),
    ],
)
def test_review_after_conflict(tmp_path, text, expect):
    root = tmp_path / "docs" / "agents"
    root.mkdir(parents=True)
    (root / "project.md").write_text("| Branch pattern | `feat/<prefix>-N-x` |\n")

    def run(cmd):
        if cmd[1] == "worktree":
            return f"worktree {tmp_path}\nHEAD x\n"
        if isinstance(text, OSError) and cmd[1] == "show":
            raise text
        return text if cmd[1] == "show" else ""

    assert project_config.review_after_conflict(run) == expect


@pytest.mark.parametrize("target", ["main", "dev"])
def test_review_after_conflict_reads_the_merge_target_branch(tmp_path, target):
    root = tmp_path / "docs" / "agents"
    root.mkdir(parents=True)
    (root / "project.md").write_text(f"| Branch pattern | `feat/<prefix>-N-x` |\n| Merge target branch | `{target}` |\n")
    calls = []

    def run(cmd):
        calls.append(cmd)
        if cmd[1] == "worktree":
            return f"worktree {tmp_path}\nHEAD x\n"
        if cmd[1] == "show":
            return f"| Merge target branch | `{target}` |\n| Review after conflict resolution | `on` |\n"
        return ""

    assert project_config.review_after_conflict(run) == "on"
    assert ["git", "show", f"refs/remotes/origin/{target}:docs/agents/project.md"] in calls


@pytest.mark.parametrize(
    "rows, mode, bot",
    [
        ("| Repo | `me/thing` |\n", "agents", None),
        ("| Review mode (`agents` or `ci`) | TODO(owner) |\n", "agents", None),
        ("| Review mode (`agents` or `ci`) | `agents`. `ci` uses the bot |\n", "agents", None),
        ("| Review mode (`agents` or `ci`) | `CI` |\n| CI review bot login (`ci` mode only) | `Some-Bot[bot]` |\n", "ci", "some-bot"),
        ("| Review mode | `ci` |\n| CI review bot login | none (or the login in backticks) |\n", "ci", None),
        ("| Review mode | `ci,agents` |\n", SystemExit, None),
    ],
)
def test_review_mode_and_bot(tmp_path, monkeypatch, rows, mode, bot):
    md = tmp_path / "project.md"
    md.write_text("| Key | Value |\n|---|---|\n" + rows)
    monkeypatch.setenv("PROJECT_MD", str(md))
    assert project_config.ci_bot() == bot
    if mode is SystemExit:
        with pytest.raises(SystemExit, match="Review mode"):
            project_config.review_mode()
    else:
        assert project_config.review_mode() == mode


def _hands(mode, ticket="`10`", cost="`200`"):
    return f"| No Hands (`off` or `on`) | {mode} |\n| No Hands ticket cap | {ticket} |\n| No Hands cost cap (USD) | {cost} |\n"


@pytest.mark.parametrize("text, want", [
    (_hands("`on`. Allowed"), (True, 10, 200)),
    (_hands("`ON`", "`3`", "`50`"), (True, 3, 50)),
    (_hands("`off`"), (False, 10, 200)),
    ("", (False, 0, 0)),
    (_hands("`maybe`"), (False, 0, 0)),
    (_hands("on"), (False, 0, 0)),
    (_hands("`on`", "`0`"), (False, 0, 0)),
    ("| No Hands (`off` or `on`) | `on` |\n| No Hands ticket cap | `5` |\n", (False, 0, 0)),
    (OSError("no git"), (False, 0, 0)),
])
def test_no_hands_setting(tmp_path, text, want):
    root = tmp_path / "docs" / "agents"
    root.mkdir(parents=True)
    (root / "project.md").write_text("| Branch pattern | `feat/<prefix>-N-x` |\n")

    def run(cmd):
        if cmd[1] == "worktree":
            return f"worktree {tmp_path}\nHEAD x\n"
        if isinstance(text, OSError) and cmd[1] == "show":
            raise text
        return text if cmd[1] == "show" else ""

    assert project_config.no_hands_setting(run)[:3] == want


@pytest.mark.parametrize(
    "cell, heads, warns",
    [
        ("`work/<prefix>-N-x`", ("work/",), False),
        ("`{feat,infra}/<prefix>-N-x`", ("feat/", "infra/"), False),
        ("`{infra,feat}/<prefix>-N-x` (first is the default)", ("infra/", "feat/"), False),
        ("`feat/cw-N-x`", ("feat/",), True),
        ("`{feat,Infra}/<prefix>-N-x`", ("feat/",), True),
        ("none", ("feat/",), True),
        ("feat or infra branches named after the ticket", ("feat/",), True),
        (None, ("feat/",), False),
        ("", ("feat/",), False),
        ("TODO(me)", ("feat/",), False),
    ],
)
def test_branch_heads(capsys, monkeypatch, cell, heads, warns):
    monkeypatch.setattr(project_config, "_warned", False)
    rows = [] if cell is None else project_config._parse(f"| Branch pattern | {cell} |\n")
    assert (project_config.branch_heads(rows), project_config.branch_heads(rows), project_config.branch_head(rows)) == (heads, heads, heads[0])
    assert capsys.readouterr().err.count("the Branch pattern row does not parse") == warns
    assert (project_config.branch_pattern_error(rows) is not None) == warns


def test_merge_target_on_any_listed_head_is_refused(tmp_path):
    (tmp_path / "docs" / "agents").mkdir(parents=True)
    (tmp_path / "docs" / "agents" / "project.md").write_text(
        "| Branch pattern | `{feat,infra}/<prefix>-N-x` |\n| Merge target branch | `infra/cw-1-x` |\n"
    )
    run = lambda cmd: f"worktree {tmp_path}\nHEAD x\n"
    assert project_config.approval_setting(run) == ("strict", "merge target branch `infra/cw-1-x` is a ticket branch")


PREFIX_ROW = "| Issue identifier prefix (`<PREFIX>`) | `CW` |\n"


@pytest.mark.parametrize(
    "committed, expect",
    [
        (PREFIX_ROW + "\n## Docs check\n\n- Living docs to search: `README.md`, `docs/`.\n- Extra checks: none.\n", ("CW", ["README.md", "docs/"])),
        # a line outside the Docs check section, a placeholder-only line, no prefix row and a failed read all fail
        (PREFIX_ROW + "\n## Other\n\n- Living docs to search: `README.md`.\n", None),
        (PREFIX_ROW + "\n## Docs check\n\n- Living docs to search: <add paths>.\n", None),
        ("\n## Docs check\n\n- Living docs to search: `README.md`.\n", None),
        (OSError("no git"), None),
    ],
)
def test_living_docs_reads_the_committed_project_md(tmp_path, committed, expect):
    root = tmp_path / "docs" / "agents"
    root.mkdir(parents=True)
    (root / "project.md").write_text("| Branch pattern | `feat/<prefix>-N-x` |\n")

    def run(cmd):
        if cmd[1] == "worktree":
            return f"worktree {tmp_path}\nHEAD x\n"
        if cmd[1] == "show":
            if isinstance(committed, OSError):
                raise committed
            return committed
        return ""

    assert project_config.living_docs(run) == expect


@pytest.mark.parametrize(
    "row, out, code",
    [
        ("| Issue identifier prefix (`<PREFIX>`) | `CW` |\n", "CW - Chief of Staff\n", 0),
        ("| Issue identifier prefix (`<PREFIX>`) | `GUY` |\n", "GUY - Chief of Staff\n", 0),
        ("| Issue identifier prefix (`<PREFIX>`) | `GORP` |\n", "GORP - Chief of Staff\n", 0),
        ("| Repo | `me/thing` |\n", "", 2),
        ("| Issue identifier prefix (`<PREFIX>`) | TODO(owner) |\n", "", 2),
        ("| Issue identifier prefix (`<PREFIX>`) | `cw` |\n", "", 2),
    ],
)
def test_chief_title_cli(tmp_path, row, out, code):
    md = tmp_path / "project.md"
    md.write_text("| Key | Value |\n|---|---|\n" + row)
    script = Path(project_config.__file__)
    p = subprocess.run(
        [sys.executable, "-I", str(script), "chief-title"],
        env={"PROJECT_MD": str(md)},
        capture_output=True,
        text=True,
    )
    assert (p.stdout, p.returncode) == (out, code)
    if code:
        assert "Issue identifier prefix" in p.stderr


STATES = ("Backlog", "Todo", "In Progress", "In Review", "Done", "Canceled")
PLAIN = "".join(f"| Jira status: {s} | `{n}` |\n" for s, n in zip(STATES, ("Backlog", "To Do", "Doing", "Review", "Done", "Dropped")))
DEF_MAP = "".join(f"| Jira status DEF: {s} | `{n}` |\n" for s, n in zip(STATES, ("To Do", "Selected", "Doing", "Review", "Done", "Discard")))


def _jira(keys, extra="", prefix="ABC", plain=PLAIN):
    return (
        f"| Key | Value |\n|---|---|\n| Tracker | `jira` |\n| Issue identifier prefix | `{prefix}` |\n"
        f"| Jira project key (one or more, comma separated; the first is the Issue identifier prefix) | `{keys}` |\n{plain}{extra}"
    )


@pytest.mark.parametrize("text, keys, def_todo, error", [
    (_jira("ABC"), ("ABC",), None, None),  # one key: today's file, the plain map
    (_jira("ABC, DEF", DEF_MAP), ("ABC", "DEF"), "Selected", None),  # a per-key map
    (_jira("ABC,DEF"), ("ABC", "DEF"), "To Do", None),  # both keys share the plain map
    (_jira("ABC, DEF", DEF_MAP.replace("`Selected`", "TODO(me)")), None, None, "Jira status DEF: Todo"),  # a half-filled map never falls back
    (_jira("DEF, ABC"), None, None, "first being the Issue identifier prefix"),
    (_jira("ABC, ABC"), None, None, "unique keys"),
    (_jira("ABC, def"), None, None, "unique keys"),
    (_jira("ABC, DEF", plain=PLAIN.replace("`To Do`", "`Backlog`")), None, None, "share a status name"),
    (_jira("ABC").replace("| Tracker | `jira` |\n", ""), None, None, "no Jira project key"),
    (_jira("ABC").replace("`jira`", "`gitlab`"), None, None, "no Jira project key"),  # a bad Tracker reads as not jira here, never raises
])
def test_jira_keys_and_map(text, keys, def_todo, error):
    rows = project_config._parse(text)
    if error:
        with pytest.raises(SystemExit, match=error):
            project_config.jira_map(rows)
        return
    assert project_config.jira_keys(rows) == keys
    got = {(k, st): n for k, st, n in project_config.jira_map(rows)}
    assert [k for k, _ in got if _ == "Backlog"] == list(keys)
    assert got[("ABC", "Todo")] == "To Do" and got[("ABC", "Canceled")] == "Dropped"
    assert got.get(("DEF", "Todo")) == def_todo


def test_bad_tracker_does_not_break_ticket_re(tmp_path, monkeypatch):
    md = tmp_path / "project.md"
    md.write_text(_jira("ABC").replace("`jira`", "`gitlab`"))
    monkeypatch.setenv("PROJECT_MD", str(md))
    assert project_config.ticket_re(anchored=True).match("ABC-1")


def test_jira_map_cli_and_ids(tmp_path, monkeypatch):
    md = tmp_path / "project.md"
    md.write_text(_jira("ABC, DEF", DEF_MAP) + "| Retired issue prefixes | `OLD<5` |\n")
    env = {**os.environ, "PROJECT_MD": str(md)}
    cli = subprocess.run([sys.executable, "-I", str(Path(project_config.__file__)), "jira-map"], env=env, capture_output=True, text=True)
    assert cli.returncode == 0 and cli.stdout.splitlines()[1] == "ABC\tTodo\tTo Do" and cli.stdout.splitlines()[-1] == "DEF\tCanceled\tDiscard"
    md.write_text(_jira("ABC, DEF", DEF_MAP.replace("`Review`", "TODO(me)")))
    assert subprocess.run([sys.executable, "-I", str(Path(project_config.__file__)), "jira-map"], env=env, capture_output=True).returncode == 2
    md.write_text(_jira("ABC, DEF") + "| Retired issue prefixes | `OLD<5` |\n")
    monkeypatch.setenv("PROJECT_MD", str(md))
    assert project_config.prefixes() == ("ABC", "DEF", "OLD")
    assert [bool(project_config.ticket_re(True).match(t)) for t in ("ABC-1", "DEF-1", "OLD-1", "XYZ-1")] == [True, True, True, False]
    assert [project_config.branch_ticket_id(p, n) for p, n in (("def", 12), ("abc", 12), ("old", 3), ("old", 7))] == ["DEF-12", "ABC-12", "OLD-3", "ABC-7"]
    assert [project_config.same_ticket_key(t) for t in ("DEF-12", "ABC-12", "OLD-12", "XYZ-1")] == [("DEF", 12), ("ABC", 12), ("ABC", 12), None]


def _board(repos="| Jira repo: a | `me/a` |\n| Jira repo: b | `me/b` |\n", default="none", tracker="jira"):
    return project_config._parse(
        f"| Key | Value |\n|---|---|\n| Tracker | `{tracker}` |\n{repos}| Jira default repo (a name from the Jira repo rows, or none) | {default} |\n"
    )


def _t(labels, parent=None, subtask=True):
    return {"key": "ABC-7", "labels": labels, "subtask": subtask, "parent": {"key": "ABC-1", "labels": parent or []}}


ONE = "| Jira repo: a | `me/a` |\n"
A, B = ("a", "me/a"), ("b", "me/b")


# (board rows, ticket, an answer, or the error text it must raise)
@pytest.mark.parametrize("board, ticket, want", [
    (_board(), _t(["x", "repo:a"], subtask=False), A),
    (_board(), _t(["Repo:B"], subtask=False), B),
    (_board(default="`b`"), _t([], subtask=False), B),
    (_board(), _t([], subtask=False), "ABC-7 has no .*a, b"),
    (_board(default="`a`"), _t(["repo:zzz"], subtask=False), "ABC-7 has a .* \\(zzz\\).*a, b"),  # never falls back to the default
    (_board(default="`a`"), _t(["repo:"], subtask=False), "ABC-7 has a .*naming no Jira repo row"),
    (_board(), _t(["repo:a", "repo:b"], subtask=False), "ABC-7 has .*two repos \\(a, b\\).*a, b"),
    (_board(), _t(["repo:a", "repo:A"], subtask=False), A),
    (_board(repos=""), _t(["repo:zzz"], subtask=False), None),  # no repo rows: this repo, as today
    (_board(tracker="github"), _t(["repo:zzz"], subtask=False), None),
    # subtasks, with a story labelled repo:a
    (_board(), _t([], ["repo:a"]), A),
    (_board(), _t(["repo:b"], ["repo:a"]), B),
    (_board(), _t(["repo:a"], ["repo:a"]), A),
    (_board(default="`b`"), _t([], []), B),
    (_board(), _t([], []), "ABC-7 has no"),
    (_board(), _t(["repo:a", "repo:b"], ["repo:a"]), "ABC-7 has .*two repos"),
    (_board(), _t([], ["repo:a", "repo:b"]), "ABC-7 \\(its story ABC-1\\) has .*two repos"),
    (_board(), _t([], ["repo:a"], subtask=False), "ABC-7 has no"),  # a non-subtask never reads its parent
    # config errors
    (_board(repos=ONE + "| Jira repo: a | `me/b` |\n"), _t([]), "repeats a Jira repo name"),
    (_board(repos=ONE + "| Jira repo: b | `ME/a` |\n"), _t([]), "repeats a Jira repo name"),
    (_board(repos=ONE + "| Jira repo: B | `me/b` |\n"), _t([]), "name must match"),
    (_board(repos=ONE + "| Jira repo: b | TODO(me) |\n"), _t([]), "no usable `<owner>/<repo>`"),
    (_board(default="`c`"), _t([]), "'Jira default repo' row names `c`"),
])
def test_ticket_repo(board, ticket, want):
    if isinstance(want, str):
        with pytest.raises(SystemExit, match=want):
            project_config.ticket_repo(ticket, board)
    else:
        assert project_config.ticket_repo(ticket, board) == want


def test_ticket_repo_cli(tmp_path):
    md = tmp_path / "project.md"
    run = lambda ticket: subprocess.run(
        [sys.executable, "-I", project_config.__file__, "ticket-repo"], env={"PROJECT_MD": str(md)}, input=ticket, capture_output=True, text=True
    )
    t = '{"key": "ABC-7", "labels": ["repo:B"], "subtask": false}'
    md.write_text("| Tracker | `jira` |\n| Jira repo: b | `me/b` |\n")
    assert (run(t).stdout, run(t).returncode) == ("b\tme/b\n", 0)
    md.write_text("| Tracker | `jira` |\n")
    assert run(t).stdout == "this-repo\n"
    md.write_text("| Tracker | `jira` |\n| Jira repo: a | `me/a` |\n")
    bad = run(t)
    assert bad.returncode == 2 and bad.stderr.startswith("repo: ABC-7 ")
    assert run("not json").returncode == 2


TARGET = "| Repo (`<owner>/<repo>`) | `me/a` |\n| Merge target branch | `dev` |\n| Branch pattern | `work/<prefix>-N-x` |\n| Test | `make t` |\n| Test database | `x` |\n| Lint | none |\n"


# the board's own project.md names main, feat/ and another Test; the target repo's file decides
@pytest.mark.parametrize("text, error", [
    (TARGET, None),
    (None, "cannot read"),
    (TARGET.replace("| Test | `make t` |", "| Test | TODO(me) |"), "no Test command"),  # the Test database row is no stand-in
    (TARGET.replace("`me/a`", "`me/other`"), "names Repo `me/other`"),
    (TARGET.replace("| Repo (`<owner>/<repo>`) | `me/a` |\n", ""), "no usable Repo row"),
    (TARGET.replace("`dev`", "`-x`"), "Merge target branch"),
])
def test_repo_facts_come_from_the_target_repo(tmp_path, monkeypatch, text, error):
    board = tmp_path / "board.md"
    board.write_text("| Repo | `me/board` |\n| Merge target branch | `main` |\n| Test | `board test` |\n")
    monkeypatch.setenv("PROJECT_MD", str(board))
    (tmp_path / "docs" / "agents").mkdir(parents=True)
    if text:
        (tmp_path / "docs" / "agents" / "project.md").write_text(text)

    def run(cmd):
        return f"worktree {tmp_path}\nHEAD x\n" if cmd[1] == "worktree" else "| Merge target branch | `dev` |\n| Approval risk tolerance | `balanced` |\n"

    if error:
        with pytest.raises(SystemExit, match=f"^BLOCKED: ABC-7 lands in me/a, but .*{error}"):
            project_config.repo_facts(tmp_path, "me/a", "ABC-7", run)
        return
    assert project_config.repo_facts(tmp_path, "me/a", "ABC-7", run) == {
        "repo": "me/a", "target": "dev", "branch_head": "work/", "test": "make t", "lint": "none", "approval": "balanced",
    }


def test_ticket_scope_is_the_ticket_repo_or_the_board_home(tmp_path):
    (tmp_path / "docs" / "agents").mkdir(parents=True)
    (tmp_path / "docs" / "agents" / "project.md").write_text(TARGET)
    entry = {"repo": {"name": "a", "repo": "me/a", "root": str(tmp_path), "projectId": "p"}}
    rows, run, where = project_config.ticket_scope(entry)
    assert (project_config.repo(rows), project_config.target_branch(rows), where) == ("me/a", "dev", tmp_path)
    assert run(["pwd"]).strip() == str(tmp_path.resolve())  # git_at: runs in the ticket's root
    for no_repo in ({}, {"repo": None}):  # no repo (or None): the board home, which every reader already defaults to
        assert project_config.ticket_scope(no_repo) == (None, project_config._git, project_config.root())
