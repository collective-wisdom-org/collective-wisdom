"""A Chief of Staff on a Jira board reads each ticket's own repo: its root is the cwd of gh.sh and its merge target is the one read.

One state, a ticket in each of two repos (different `Merge target branch`) and one with no `repo`, which reads the board home as before.
"""

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

import ci_review
import project_config
from app_root import root as board_root


def load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cos_head_check, cos_approve_pr, cos_merged_check, cos_review_check = (
    load(n) for n in ("cos_head_check", "cos_approve_pr", "cos_merged_check", "cos_review_check")
)

HEAD = "a" * 40
BOARD = board_root()
# ticket, its repo name (None: no `repo` in state), that repo's merge target; the board home has no `Merge target branch` row, so `main`
TICKETS = [("ABC-1", "app", "develop"), ("ABC-2", "api", "trunk"), ("ABC-3", None, "main")]
# the rows the board home has none of: app reviews in ci mode, api needs a teammate's approval
EXTRA = {"app": "| Review mode | `ci` |\n| CI review bot login | `app-bot[bot]` |\n", "api": "| Require teammate approval | `on` |\n"}


@pytest.fixture
def board(tmp_path):
    """(roots, state): a checkout per repo with its own project.md, and the state with one ticket in each repo and one with none."""
    roots, tickets = {None: BOARD}, {}
    for tid, name, target in TICKETS:
        entry = {"stage": "awaiting-merge", "pr": 7, "headSha": HEAD, "status": "Risk: Low (x).", "branch": f"feat/{tid.lower()}-x"}
        if name:
            roots[name] = tmp_path / name
            (roots[name] / "docs" / "agents").mkdir(parents=True)
            (roots[name] / "docs" / "agents" / "project.md").write_text(
                f"| Key | Value |\n|---|---|\n| Repo | `acme/{name}` |\n| Merge target branch | `{target}` |\n| Branch pattern | `feat/<prefix>-N-x` |\n{EXTRA[name]}"
            )
            entry["repo"] = {"name": name, "repo": f"acme/{name}", "root": str(roots[name]), "projectId": f"p-{name}"}
        tickets[tid] = entry
    (tmp_path / "state.json").write_text(json.dumps({"tickets": tickets}))
    return roots, tmp_path / "state.json"


def no_git(log):
    """A project_config._git_in that records the cwd and fails, so a read of the committed project.md gives up."""
    def fail(cwd, cmd):
        log.append(Path(cwd))
        raise OSError("no git")
    return fail


def done(out):
    return subprocess.CompletedProcess([], 0, stdout=json.dumps(out), stderr="")


@pytest.mark.parametrize("tid, name, target", TICKETS)
def test_head_check(board, monkeypatch, capsys, tid, name, target):
    roots, state = board
    cwds, git_cwds = [], []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: cwds.append(kw["cwd"]) or done({"headRefOid": HEAD, "mergeable": "CONFLICTING"}))
    # the committed `Review after conflict resolution` read runs in the ticket's root; a failed read counts as `on`
    monkeypatch.setattr(cos_head_check.project_config, "_git_in", no_git(git_cwds))
    assert cos_head_check.main([tid, "--file", str(state)]) == 0
    out = capsys.readouterr().out.splitlines()
    assert [Path(c) for c in cwds] == [roots[name]]
    assert set(git_cwds) == {roots[name]}
    assert out == [cos_head_check.CONFLICT.format(target=target), "head-check: conflict withdraw"]


@pytest.mark.parametrize("tid, name, target", TICKETS)
def test_approve_pr(board, monkeypatch, capsys, user_md, tid, name, target):
    roots, state = board
    user_md("owner")
    calls, git_cwds, settings = [], [], []

    def run(cmd, cwd=None):
        calls.append((cmd, cwd))
        if cmd[0] == "git":
            if "worktree" in cmd:
                return f"worktree {cos_approve_pr.ROOT}\nHEAD x\n\n"
            raise cos_approve_pr.merge_pr.CmdError("no CODEOWNERS")
        pr = {"state": "OPEN", "isDraft": False, "baseRefName": target, "isCrossRepository": False, "headRefOid": HEAD, "files": [], "comments": []}
        return "owner" if "user" in cmd else json.dumps(pr)

    monkeypatch.setattr(cos_approve_pr.cos_state, "DEFAULT_FILE", state)
    monkeypatch.setattr(cos_approve_pr.project_config, "_git_in", lambda cwd, cmd: git_cwds.append(Path(cwd)) or "")
    monkeypatch.setattr(cos_approve_pr.project_config, "approval_setting", lambda run=None: settings.append(run) or ("permissive", ""))
    assert cos_approve_pr.main([tid, "--auto"], run) == 0, capsys.readouterr().out
    assert f"auto-approved #7 at {HEAD} under permissive" in capsys.readouterr().out
    gh_cwds = [cwd for cmd, cwd in calls if cmd[0] == cos_approve_pr.GH]
    assert [c if c is None else Path(c) for c in gh_cwds] == [roots[name] if name else None] * 2
    assert [Path(cmd[cmd.index("-C") + 1]) for cmd, _ in calls if "show" in cmd] == [roots[name]]  # CODEOWNERS, from the ticket's root
    if name:  # the tolerance is read on the ticket's repo
        settings[0](["git"])
        assert git_cwds == [roots[name]]
    else:
        assert settings == [None]


def test_merged_check_lists_each_root_once(board, monkeypatch, capsys):
    roots, state = board
    data = json.loads(state.read_text())
    data["tickets"]["ABC-4"] = {**data["tickets"]["ABC-1"], "pr": 8, "branch": "feat/abc-4-x"}  # a second ticket in the first repo
    state.write_text(json.dumps(data))
    prs = {  # PR numbers are per repo: #7 is a different PR in each
        roots["app"]: [(7, "feat/abc-1-x"), (8, "feat/abc-4-x")], roots["api"]: [(7, "feat/abc-2-x")], BOARD: [(7, "feat/abc-3-x")],
    }
    seen = []

    def gh(cmd, cwd=None, **kw):
        seen.append(Path(cwd))
        return done([{"number": n, "headRefName": b, "mergedAt": "2026-11-03T02:40:00Z"} for n, b in prs[Path(cwd)]])

    monkeypatch.setattr(cos_merged_check.subprocess, "run", gh)
    monkeypatch.setattr("sys.argv", ["cos_merged_check", "--file", str(state)])
    with pytest.raises(SystemExit) as e:
        cos_merged_check.main()
    assert e.value.code == 1
    assert seen == [roots["app"], roots["api"], BOARD]
    assert capsys.readouterr().out.splitlines()[:-1] == [f"merged ABC-{n} #{pr} at 2026-11-03T02:40:00Z" for n, pr in ((1, 7), (2, 7), (3, 7), (4, 8))]


@pytest.mark.parametrize(
    "tid, name, mode, rule, bot",
    [("ABC-1", "app", "ci", None, "app-bot"), ("ABC-2", "api", "agents", "on", None), ("ABC-3", None, "agents", None, None)],
)
def test_review_mode_and_teammate_rule_come_from_the_ticket_repo(board, tid, name, mode, rule, bot):
    rows = project_config.ticket_scope(json.loads(board[1].read_text())["tickets"][tid])[0]
    assert (project_config.review_mode(rows), cos_review_check.rule_row(rows)) == (mode, rule)
    if bot:  # the ci review path reads the ticket's rows: its bot, and its repo's threads
        calls = []
        assert ci_review.setup(rows) == bot
        ci_review.fetch(7, lambda *a: calls.append(a) or '{"data": {"repository": {"pullRequest": {"reviewThreads": {"pageInfo": {"hasNextPage": false}, "nodes": []}}}}}', rows=rows)
        assert "owner=acme" in calls[0] and f"name={name}" in calls[0]
    else:
        with pytest.raises(ci_review.CiError):
            ci_review.setup(rows)


@pytest.mark.parametrize("tid, home_repo, no_hands", [("ABC-1", False, False), ("ABC-3", False, True), ("ABC-1", True, True)])
def test_no_hands_never_covers_another_checkout(board, monkeypatch, capsys, user_md, tid, home_repo, no_hands):
    """A run is active. Another repo's ticket keeps its tolerance and the approval path; no `repo`, or the board home as root, is No Hands."""
    state = board[1]
    user_md("owner")
    data = json.loads(state.read_text())
    if home_repo:
        data["tickets"][tid]["repo"]["root"] = str(BOARD)
    target = next(t for i, name, t in TICKETS if i == tid)
    pr = {"state": "OPEN", "isDraft": False, "baseRefName": "main" if home_repo else target, "isCrossRepository": False, "headRefOid": HEAD,
          "files": [{"path": "docs/agents/org-chart.md", "changeType": "MODIFIED"}], "comments": []}  # approval path, not hands path

    def run(cmd, cwd=None):
        if cmd[0] == "git":
            if "worktree" in cmd:
                return f"worktree {cos_approve_pr.ROOT}\nHEAD x\n\n"
            raise cos_approve_pr.merge_pr.CmdError("no CODEOWNERS")
        return "owner" if "user" in cmd else json.dumps(pr)

    policy = cos_approve_pr.approval_policy
    monkeypatch.setattr(policy.no_hands, "active", lambda **kw: True)
    monkeypatch.setattr(policy.cos_state, "DEFAULT_FILE", state)
    monkeypatch.setattr(cos_approve_pr.cos_state, "DEFAULT_FILE", state)
    monkeypatch.setattr(cos_approve_pr.project_config, "rows_at", lambda where, real=project_config.rows_at: [] if Path(where) == BOARD else real(where))
    monkeypatch.setattr(cos_approve_pr.project_config, "approval_setting", lambda run=None: ("permissive", ""))
    under = "No Hands" if no_hands else "permissive"

    state.write_text(json.dumps(data))
    assert cos_approve_pr.main([tid, "--auto"], run) == (0 if no_hands else 1)
    assert (f"under {under}" if no_hands else "PR changes the approval path") in capsys.readouterr().out

    data["tickets"][tid]["stage"] = "awaiting-build"
    state.write_text(json.dumps(data))
    assert policy.main(["auto", tid, "spec"], lambda run=None: ("permissive", "")) == 0
    assert capsys.readouterr().out == f"approval: auto spec {tid} under {under} (Risk: Low)\n"

