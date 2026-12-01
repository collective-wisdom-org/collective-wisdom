import json
import os
import re
import signal
import subprocess

import pytest

import setup_repo as sr
import user_config as uc

TEMPLATE = (sr.TEMPLATES / "project.md").read_text()
FILLED = """| Key | Value |
|---|---|
| Tracker (`linear`, `github` or `jira`) | `github` |
| Tracker scope (`<TEAM>`) | `a/b` |
| Issue identifier prefix (`<PREFIX>`) | `AB` |
| Repo (`<owner>/<repo>`) | `a/b` (<https://github.com/a/b>) |
| Test | `pytest` |
| Lint | TODO(me) |
"""
TEAM = "| Linear team name (Linear only) | `Acme` |\n"
GITHUB = dict(product="My App", tracker="github", prefix="MA", repo="Foo/my-app", test="pytest", approver="David Q", login="dq")
LINEAR = {**GITHUB, "tracker": "linear", "tracker_scope": "Acme"}

STATUS = [
    (FILLED, "set"),
    (FILLED.replace("`pytest`", "TODO(me)"), "placeholders: Test"),
    (FILLED.replace("`AB`", "`<PREFIX>`"), "placeholders: Issue identifier prefix"),
    (FILLED.replace("`a/b` (", "`<owner>/<repo>` ("), "placeholders: Repo"),
    (FILLED.replace("| Test | `pytest` |\n", ""), "placeholders: Test"),
    (FILLED.replace("`github`", "`linear`"), "placeholders: Linear team name"),
    (FILLED.replace("`github`", "`linear`") + TEAM, "set"),
    (FILLED.replace("| Tracker (`linear`, `github` or `jira`) | `github` |\n", "") + TEAM, "set"),
    (FILLED.replace("| Tracker (`linear`, `github` or `jira`) | `github` |\n| Tracker scope (`<TEAM>`) | `a/b` |\n", "") + TEAM, "set"),
    (FILLED.replace("| Tracker (`linear`, `github` or `jira`) | `github` |\n", ""), "placeholders: Linear team name"),
    (FILLED + "| Branch pattern | feat or infra branches named after the ticket |\n", "placeholders: Branch pattern"),
    (FILLED + "| Branch pattern | `{feat,infra}/<prefix>-N-short-title` |\n", "set"),
    (TEMPLATE, "placeholders: Tracker scope, Issue identifier prefix, Repo, Test, Linear team name"),
]


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(sr, "_gh_logins", lambda host: [])


@pytest.fixture
def no_hang():
    signal.signal(signal.SIGALRM, lambda *_: pytest.fail("read hung"))
    signal.alarm(5)
    yield
    signal.alarm(0)


def special(path, kind):
    """Put a file at `path` that must not be read: a fifo, a link to /dev/zero, or a regular file over 1 MB."""
    if kind == "fifo":
        os.mkfifo(path)
    elif kind == "zero":
        path.symlink_to("/dev/zero")
    else:
        path.write_bytes(b"x" * (sr.MAX_READ + 1))


def git(cwd, *args):
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for k in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{k}_NAME", "t")
        monkeypatch.setenv(f"GIT_{k}_EMAIL", "t@t")
    root, wt = tmp_path / "root", tmp_path / "wt"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "commit", "-q", "--allow-empty", "-m", "i")
    git(root, "worktree", "add", "-q", "-b", "agent-team-setup", str(wt))
    return root, wt


def run(capsys, *argv):
    code = sr.main([str(a) for a in argv])
    out = capsys.readouterr()
    return code, out.out, out.err


def write(capsys, repo, answers, wt=None):
    return run(capsys, "write", "--root", repo[0], "--dir", wt or repo[1], "--answers", json.dumps(answers))


def md(wt):
    return (wt / "docs" / "agents" / "project.md").read_text()


@pytest.mark.parametrize("text, want", STATUS)
def test_status(tmp_path, capsys, text, want):
    (tmp_path / "docs" / "agents").mkdir(parents=True)
    (tmp_path / "docs" / "agents" / "project.md").write_text(text)
    code, out, _ = run(capsys, "status", "--root", tmp_path)
    assert (code, out.splitlines()[0]) == (0, want)
    assert {"prefix_guess", "test_guess", "has_workflows"} <= set(json.loads(out.splitlines()[1]))


@pytest.mark.parametrize("file, want", [
    (None, "no-file"),
    ("other", "no-row"),
    ("me", "ok"),
    ("a b", "error"),
])
def test_status_user_md(tmp_path, capsys, user_md, file, want):
    uc.path().unlink()
    if file == "other":
        user_md({"github.com/other/repo": "bob"})
    elif file:
        user_md(file)
    out = run(capsys, "status", "--root", tmp_path)[1]
    assert json.loads(out.splitlines()[1])["user_md"] == want


def test_status_missing_and_unreadable(tmp_path, capsys):
    assert run(capsys, "status", "--root", tmp_path)[1].splitlines()[0] == "missing"
    (tmp_path / "docs" / "agents" / "project.md").mkdir(parents=True)
    code, _, err = run(capsys, "status", "--root", tmp_path)
    assert code == 2 and "cannot read" in err


@pytest.mark.parametrize("kind", ["fifo", "zero", "big"])
def test_status_and_guess_skip_files_that_are_not_small_regular_files(tmp_path, capsys, no_hang, kind):
    (tmp_path / "docs" / "agents").mkdir(parents=True)
    special(tmp_path / "docs" / "agents" / "project.md", kind)
    code, out, err = run(capsys, "status", "--root", tmp_path)
    assert code == 2 and "cannot read project.md" in err and not out
    special(tmp_path / "package.json", kind)
    (tmp_path / "go.mod").write_text("")
    assert sr.guess_test(tmp_path) == "go test ./..."


def test_status_facts(tmp_path, capsys):
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / ".github" / "workflows" / "ci.yml").write_text("on: push\n")
    (tmp_path / "pyproject.toml").write_text("")
    facts = json.loads(run(capsys, "status", "--root", tmp_path)[1].splitlines()[1])
    assert (facts["has_workflows"], facts["test_guess"], facts["target"]) == (True, "pytest", "main")


GUESS = [
    ({"package.json": '{"scripts": {"test": "jest"}}'}, "npm test"),
    ({"package.json": '{"scripts": {"test": "jest"}}', "pnpm-lock.yaml": ""}, "pnpm test"),
    ({"package.json": '{"scripts": {"test": "jest"}}', "yarn.lock": ""}, "yarn test"),
    ({"package.json": '{"scripts": {"test": "jest"}}', "pyproject.toml": ""}, "npm test"),
    ({"package.json": '{"scripts": {}}', "go.mod": ""}, "go test ./..."),
    ({"package.json": "{not json", "pytest.ini": ""}, "pytest"),
    ({"package.json": "[]", "Cargo.toml": ""}, "cargo test"),
    ({"pyproject.toml": ""}, "pytest"),
    ({}, None),
]


@pytest.mark.parametrize("files, want", GUESS)
def test_guess_test(tmp_path, files, want):
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    assert sr.guess_test(tmp_path) == want


@pytest.mark.parametrize("name, want", [("collective-wisdom", "CW"), ("my_cool.app", "MCA"), ("a-b-c-d-e", "ABCD"), ("billing", "BIL"), ("x", None), ("-", None)])
def test_guess_prefix(name, want):
    assert sr.guess_prefix(name) == want


@pytest.mark.parametrize("answers, has, lacks", [
    (GITHUB, ["`Foo/my-app` (<https://github.com/Foo/my-app>)", "| Branch pattern | `{feat,infra}/<prefix>-N-short-title` (`<prefix>` is", "TODO(dq)"], ["Linear team name", "Linear project"]),
    ({**GITHUB, "ci": "none", "rules": ["Never delete data/"]}, ["none (no CI yet)", "- Repo rules: Never delete data/."], ["TODO(dq) |\n| Agent"]),
    ({**GITHUB, "approver": "dq."}, ["| Approver | dq. Approves specs and merges only |"], ["dq.."]),
    (LINEAR, ["| Linear team name (Linear only) | `Acme` |", "none (the team is the scope)", "| Tracker scope (`<TEAM>`) | `Acme` |"], []),
    ({**GITHUB, "tracker": "jira", "tracker_scope": "KEY", "prefix": "KEY"}, ["| Tracker scope (`<TEAM>`) | `KEY` |", "| Jira project key (one or more, comma separated; the first is the Issue identifier prefix) | `KEY` |"], ["Linear team name", "Jira status KEY"]),
    ({**GITHUB, "tracker": "jira", "tracker_scope": "KEY,DEF", "prefix": "KEY"}, ["| Tracker scope (`<TEAM>`) | `KEY, DEF` |", "| Jira project key (one or more, comma separated; the first is the Issue identifier prefix) | `KEY, DEF` |", "| Jira status DEF: Backlog | TODO(dq) |", "| Jira status DEF: Canceled | TODO(dq) |", "| Jira status: Canceled | TODO(dq) |"], ["Jira status KEY"]),
])
def test_write_fresh(repo, capsys, answers, has, lacks):
    code, out, _ = write(capsys, repo, answers)
    text = md(repo[1])
    assert code == 0 and out.count("\n") == 2
    assert run(capsys, "status", "--root", repo[1])[1].splitlines()[0] == "set"
    assert "Owner login" not in text and "Subscription" not in text
    assert all(h in text for h in has) and not any(x in text for x in lacks)
    assert "| Tracker scope (`<TEAM>`) |" in text and "(`<PREFIX>`)" in text
    assert (repo[1] / ".gitignore").read_text() == ".agent-team/\n"


def test_write_rerun_changes_only_given_rows(repo, capsys):
    write(capsys, repo, GITHUB)
    before = md(repo[1]).splitlines()
    code, out, _ = write(capsys, repo, {"test": "npm test", "prefix": "ZZ"})
    after = md(repo[1]).splitlines()
    changed = [(a, b) for a, b in zip(before, after) if a != b]
    assert code == 0 and len(before) == len(after) and len(changed) == 2
    assert {b.split(" | ")[0] for _, b in changed} == {"| Test", "| Issue identifier prefix (`<PREFIX>`)"}
    assert out.count("unchanged: ") == 1
    assert write(capsys, repo, {"test": "npm test"})[1].count("unchanged: ") == 2


def test_write_rerun_missing_row_is_an_error(repo, capsys):
    write(capsys, repo, GITHUB)
    path = repo[1] / "docs" / "agents" / "project.md"
    path.write_text(re.sub(r"\| Required CI checks.*\n", "", path.read_text()))
    code, _, err = write(capsys, repo, {"ci": "none"})
    assert code == 2 and "'Required CI checks'" in err


@pytest.mark.parametrize("had, want", [
    (None, ".agent-team/\n"),
    ("node_modules\n", "node_modules\n.agent-team/\n"),
    ("node_modules", "node_modules\n.agent-team/\n"),
    (".agent-team/\n", ".agent-team/\n"),
    ("a\n /.agent-team/ \nb\n", "a\n /.agent-team/ \nb\n"),
    ("/.agent-team\n", "/.agent-team\n"),
])
def test_write_gitignore(repo, capsys, had, want):
    if had is not None:
        (repo[1] / ".gitignore").write_text(had)
    write(capsys, repo, GITHUB)
    assert (repo[1] / ".gitignore").read_text() == want


def refusal(tmp_path, repo):
    root, wt = repo
    git(wt, "checkout", "-q", "--detach")
    other = tmp_path / "other"
    git(root, "worktree", "add", "-q", "-b", "feat/x", str(other))
    return {
        "root checkout": (root, {}, "is not a linked worktree"), "not a worktree": (tmp_path, {}, f"{tmp_path.resolve()} is not a linked worktree of the repo at {root}"),
        "detached": (wt, {}, "detached HEAD"), "branch is the target": (other, {"target": "feat/x"}, "merge target"),
    }


@pytest.mark.parametrize("case", ["root checkout", "not a worktree", "detached", "branch is the target"])
def test_write_refuses(repo, capsys, tmp_path, case):
    wt, extra, message = refusal(tmp_path, repo)[case]
    code, _, err = write(capsys, repo, {**GITHUB, **extra}, wt=wt)
    assert code == 1 and message in err
    assert not (wt / "docs").exists() and not (wt / ".gitignore").exists()


def test_write_refuses_symlink_out_of_worktree(repo, capsys, tmp_path):
    outside = tmp_path / "outside"
    (outside / "agents").mkdir(parents=True)
    (repo[1] / "docs").symlink_to(outside)
    code, _, err = write(capsys, repo, GITHUB)
    assert code == 1 and "outside" in err
    assert list((outside / "agents").iterdir()) == [] and not (repo[1] / ".gitignore").exists()


def test_write_refuses_linked_project_md_before_reading_it(repo, capsys, tmp_path):
    outside = tmp_path / "outside.md"
    outside.write_text("| Merge target branch | `secret value` |\n")
    (repo[1] / "docs" / "agents").mkdir(parents=True)
    (repo[1] / "docs" / "agents" / "project.md").symlink_to(outside)
    code, _, err = write(capsys, repo, {k: v for k, v in GITHUB.items() if k != "target"})
    assert code == 1 and "outside" in err and "secret" not in err
    assert outside.read_text() == "| Merge target branch | `secret value` |\n"


def test_write_does_not_hang_on_a_fifo_project_md(repo, capsys, no_hang):
    (repo[1] / "docs" / "agents").mkdir(parents=True)
    special(repo[1] / "docs" / "agents" / "project.md", "fifo")
    assert write(capsys, repo, GITHUB)[0] == 2


@pytest.mark.parametrize("repo_dir, want", [("my app; rm -rf ~", "myapprm-rf"), ("$(x)", "x"), ("!!!", "repo")])
def test_product_guess_is_shell_safe(tmp_path, repo_dir, want):
    d = tmp_path / repo_dir
    d.mkdir()
    assert sr.facts(d)["product_guess"] == want


BAD = [
    {"prefix": "ab"}, {"prefix": "A-B"}, {"repo": "a b"}, {"repo": "solo"}, {"login": "-x"}, {"tracker": "trello"},
    {"target": "../x"}, {"test": "pytest `x`"}, {"test": "a | b"}, {"product": "a\nb"}, {"product": "x" * 301},
    {"rules": ["ok", "bad `x`"]}, {"rules": "no"}, {"nope": "x"},
    {"test": "make test ARGS=<all>"}, {"product": "a>b"}, {"tracker_scope": "T<1"}, {"linear_team": "<x>"},
]


@pytest.mark.parametrize("bad", BAD)
def test_write_rejects_bad_answers_and_writes_nothing(repo, capsys, bad):
    code, _, err = write(capsys, repo, {**GITHUB, **bad})
    assert code == 2 and err
    assert not (repo[1] / "docs").exists() and not (repo[1] / ".gitignore").exists()


@pytest.mark.parametrize("head, extra, github, code, target, repo_row", [
    ("dev", {}, True, 0, "dev", "`Foo/my-app`"),
    ("dev", {"target": "main"}, True, 0, "main", "`Foo/my-app`"),
    ("dev", {"repo": "Bar/other"}, True, 0, "dev", "`Bar/other`"),
    ("dev", {"repo": None}, False, 2, None, None),
])
def test_write_fills_repo_and_target_from_the_origin(repo, capsys, tmp_path, monkeypatch, head, extra, github, code, target, repo_row):
    bare = tmp_path / "origin.git"
    git(tmp_path, "init", "-q", "--bare", "-b", head, str(bare))
    git(repo[0], "remote", "add", "origin", str(bare))
    git(repo[0], "push", "-q", "origin", f"main:{head}")
    if github:  # `remote get-url` expands insteadOf, so fake the GitHub URL and keep the real ls-remote
        real = sr._git
        monkeypatch.setattr(sr, "_git", lambda a, cwd, **kw: "https://github.com/Foo/my-app.git" if a[:2] == ["remote", "get-url"] else real(a, cwd, **kw))
    answers = {k: v for k, v in GITHUB.items() if k != "repo"}
    answers.update({k: v for k, v in extra.items() if v})
    got, out, err = run(capsys, "write", "--root", repo[0], "--dir", repo[1], "--answers", json.dumps(answers), "--next")
    assert got == code
    if code:
        assert "a first setup needs: repo" in err and not (repo[1] / "docs").exists()
    else:
        assert f"`{target}`" in next(l for l in md(repo[1]).splitlines() if l.startswith("| Merge target branch"))
        assert repo_row in next(l for l in md(repo[1]).splitlines() if l.startswith("| Repo"))
        assert f"--base {target} " in out


def test_write_fresh_needs_every_answer(repo, capsys):
    code, _, err = write(capsys, repo, {k: v for k, v in GITHUB.items() if k != "test"})
    assert code == 2 and "test" in err and not (repo[1] / "docs").exists()


def rerun(capsys, repo, start, answers):
    """Write `start` fresh, then re-run `answers`; returns (code, err, project.md text, status line)."""
    write(capsys, repo, start)
    code, _, err = write(capsys, repo, answers)
    return code, err, md(repo[1]), run(capsys, "status", "--root", repo[1])[1].splitlines()[0]


@pytest.mark.parametrize("start, answers, code, has, lacks", [
    (GITHUB, {"tracker": "linear", "tracker_scope": "Acme"}, 0, ["| Tracker scope (`<TEAM>`) | `Acme` |", "| Linear team name (Linear only) | `Acme` |", "| Linear project (Linear only) | none (the team is the scope) |", "| Tracker (`linear`, `github` or `jira`) | `linear` |"], []),
    (GITHUB, {"tracker": "linear"}, 2, [], []),
    (LINEAR, {"tracker": "github"}, 0, ["| Tracker scope (`<TEAM>`) | `Foo/my-app` |"], ["Linear team name", "Linear project", "Acme"]),
    (GITHUB, {"tracker": "jira", "tracker_scope": "KEY", "prefix": "KEY", "login": "dq"}, 0, ["| Tracker scope (`<TEAM>`) | `KEY` |", "| Jira site | TODO(dq) |", "| Jira status: Canceled | TODO(dq) |"], []),
    (GITHUB, {"tracker": "jira", "tracker_scope": "KEY, DEF", "login": "dq"}, 2, [], []),  # the prefix MA is not the first key
    (GITHUB, {"tracker": "jira", "tracker_scope": "KEY, KEY", "prefix": "KEY", "login": "dq"}, 2, [], []),
    ({**GITHUB, "tracker": "jira", "tracker_scope": "KEY, DEF", "prefix": "KEY"}, {"prefix": "NEW"}, 2, [], []),  # prefix alone must match the first key
])
def test_write_rerun_tracker_change(repo, capsys, start, answers, code, has, lacks):
    got, err, text, status = rerun(capsys, repo, start, answers)
    assert got == code and (status == "set" or code == 2)
    assert all(h in text for h in has) and not any(x in text for x in lacks)
    assert not (code == 0 and "TODO(dq)" not in text and "jira" in answers.values())


def test_write_rerun_rules_replace_only_the_rules_bullet(repo, capsys):
    def bullets():
        text = md(repo[1])
        return [x for x in text.split("## Repo invariants")[1].split("## Areas")[0].splitlines() if x.startswith("- ")][3:]

    write(capsys, repo, GITHUB)
    assert bullets() == ["- none yet"]
    for rules, want in ((["A"], ["- Repo rules: A."]), (["B", "C"], ["- Repo rules: B. C."])):
        write(capsys, repo, {"rules": rules})
        assert bullets() == want
    path = repo[1] / "docs" / "agents" / "project.md"
    path.write_text(path.read_text().replace("- Repo rules: B. C.", "- Mine."))
    assert write(capsys, repo, {"rules": ["D"]})[0] == 0
    assert bullets() == ["- Mine.", "- Repo rules: D."]
    write(capsys, repo, {"rules": ["E"]})
    assert bullets() == ["- Mine.", "- Repo rules: E."]


def commit(repo, text):
    (repo[1] / "docs" / "agents").mkdir(parents=True, exist_ok=True)
    (repo[1] / "docs" / "agents" / "project.md").write_text(text)


def drop_rows(text, *keys):
    return "".join(line for line in text.splitlines(keepends=True) if not any(line.startswith(f"| {k}") for k in keys))


@pytest.mark.parametrize("cell, kept", [
    ("feat or infra branches named after the ticket", False),
    ("`work/<prefix>-N-x` (one head)", True),
])
def test_repair_replaces_a_branch_pattern_row_that_does_not_parse(repo, capsys, cell, kept):
    write(capsys, repo, GITHUB)
    template_row = next(x for x in md(repo[1]).splitlines() if x.startswith("| Branch pattern |"))
    old = md(repo[1]).replace(template_row, f"| Branch pattern | {cell} |").replace("| Test | `pytest` |", "| Test | TODO(a) |")
    commit(repo, old)
    assert write(capsys, repo, {"test": "pytest"})[0] == 0
    want = old.replace("| Test | TODO(a) |", "| Test | `pytest` |")
    assert md(repo[1]) == (want if kept else want.replace(f"| Branch pattern | {cell} |", template_row))
    assert run(capsys, "status", "--root", repo[1])[1].splitlines()[0] == "set"


@pytest.mark.parametrize("answers, has, lacks", [
    (GITHUB, ["| Tracker scope (`<TEAM>`) | `Foo/my-app` |", "| Product name | My App |", "# Project config (My App)", "| Lint | TODO(dq) |", "- none yet"], ["Linear team name", "<product name"]),
    ({**LINEAR, "rules": ["No x"]}, ["| Linear team name (Linear only) | `Acme` |", "- Repo rules: No x."], ["<Name the local"]),
])
def test_write_on_the_committed_template_ends_set(repo, capsys, answers, has, lacks):
    commit(repo, TEMPLATE)
    assert run(capsys, "status", "--root", repo[1])[1].startswith("placeholders")
    assert write(capsys, repo, answers)[0] == 0
    text = md(repo[1])
    assert run(capsys, "status", "--root", repo[1])[1].splitlines()[0] == "set"
    assert all(h in text for h in has) and not any(x in text for x in lacks)


@pytest.mark.parametrize("drop, answers, has", [
    (("Tracker (",), {"test": "npm test"}, ["| Test | `npm test` |"]),
    (("Tracker (", "Test |"), {"test": "pytest"}, ["| Test | `pytest` |"]),
    (("Tracker (", "Linear project"), {"tracker": "github"}, ["| Tracker (`linear`, `github` or `jira`) | `github` |", "| Tracker scope (`<TEAM>`) | `Foo/my-app` |"]),
])
def test_write_when_the_tracker_row_is_missing_it_reads_as_linear(repo, capsys, drop, answers, has):
    write(capsys, repo, LINEAR)
    commit(repo, drop_rows(md(repo[1]), *drop))
    code, _, err = write(capsys, repo, answers)
    assert code == 0, err
    assert run(capsys, "status", "--root", repo[1])[1].splitlines()[0] == "set"
    assert all(h in md(repo[1]) for h in has)


OLD = {**LINEAR, "product": "Old App", "approver": "al", "prefix": "AB", "target": "develop", "repo": "Old/app", "tracker_scope": "Acme"}
BARE = dict(GITHUB, product="my-app", approver="dq", target="main", host="github.com", rules=["x"])


@pytest.mark.parametrize("drop, edit", [
    ((), lambda t: t),
    (("Publish release notes",), lambda t: t),
    (("Tracker scope",), lambda t: t.replace("| Linear team name (Linear only) | `Acme` |", "| Linear team name (Linear only) | Acme (key `AB`, <https://linear.app/w/team/AB/overview>) |")),
    ((), lambda t: t.replace("- none yet", "- Repo rules: Mine.", 1)),
])
def test_repair_of_a_one_gap_file_changes_only_the_gap(repo, capsys, drop, edit):
    write(capsys, repo, OLD)
    old = edit(drop_rows(md(repo[1]), *drop)).replace("| Test | `pytest` |", "| Test | TODO(alice) |")
    commit(repo, old)
    assert run(capsys, "status", "--root", repo[1])[1].splitlines()[0] == "placeholders: Test"
    assert write(capsys, repo, BARE)[0] == 0
    new = md(repo[1])
    assert run(capsys, "status", "--root", repo[1])[1].splitlines()[0] == "set"
    want = old.replace("| Test | TODO(alice) |", "| Test | `pytest` |")
    if "- Repo rules:" not in old:
        want = want.replace("- none yet", "- Repo rules: x.", 1)
    if "Tracker scope" in drop:
        want = want.replace("| Linear team name", "| Tracker scope (`<TEAM>`) | `Acme` |\n| Linear team name", 1)
    assert new == want


def run_user(capsys, *args, key="github.com/Example/App"):
    return run(capsys, "user", "--repo-key", key, *args)


def rows(text):
    return re.findall(r"^\| `([^`]+)` \| `([^`]+)` \|$", text, re.M)


def test_user_creates_file_from_template(capsys):
    uc.path().unlink()
    assert run_user(capsys, "--login", "dq", "--subscription", "20")[0] == 0
    text = uc.path().read_text()
    assert rows(text) == [("github.com/example/app", "dq")]
    assert uc.subscription_usage("Claude") == 20 and "example-login" not in text and "## Settings" in text
    assert uc.path().stat().st_mode & 0o777 == 0o600


def test_user_keeps_template_subscription_none_without_flag(capsys):
    uc.path().unlink()
    run_user(capsys, "--login", "dq")
    assert uc.subscription_usage("Claude") is None and "`none`" in uc.path().read_text()


def test_user_adds_and_replaces_rows_and_keeps_the_rest(capsys):
    uc.path().unlink()
    run_user(capsys, "--login", "bob", "--subscription", "15", key="github.com/other/repo")
    before = uc.path().read_text()
    run_user(capsys, "--login", "dq", "--subscription", "99")
    added = uc.path().read_text()
    assert rows(added) == [("github.com/other/repo", "bob"), ("github.com/example/app", "dq")]
    run_user(capsys, "--login", "alice", key="GitHub.com/Example/App")
    assert uc.path().read_text() == added.replace("`dq`", "`alice`")
    assert added.replace("| `github.com/example/app` | `dq` |\n", "") == before and uc.subscription_usage("Claude") == 15


def test_user_replaces_the_row_of_a_file_without_headings(capsys):
    assert run_user(capsys, "--login", "dq")[0] == 0
    assert rows(uc.path().read_text()) == [("github.com/example/app", "dq")]


def test_user_writes_through_a_link(user_md, capsys, tmp_path):
    user_md("me")
    real = tmp_path / "real.md"
    real.write_text(uc.path().read_text())
    uc.path().unlink()
    uc.path().symlink_to(real)
    run_user(capsys, "--login", "dq")
    assert uc.path().is_symlink() and ("github.com/example/app", "dq") in rows(real.read_text())


@pytest.mark.parametrize("start", [None, "| Repo | Login |\n|---|---|\n| `github.com/other/repo` | `bob` |\n"])
def test_user_dry_run_prints_what_a_real_run_writes_and_writes_nothing(capsys, start):
    uc.path().unlink()
    if start:
        uc.path().write_text(start)
    else:
        uc.path().parent.rmdir()
    code, out, _ = run_user(capsys, "--login", "dq", "--dry-run")
    first, _, text = out.partition("\n")
    assert code == 0 and first == f"would write {uc.path().resolve()}"
    if start:
        assert uc.path().read_text() == start
    else:
        assert not uc.path().parent.exists()
    run_user(capsys, "--login", "dq")
    assert uc.path().read_text() == text


@pytest.mark.parametrize("args", [["--login=-x"], ["--login", "a b"], *[["--login", "dq", "--subscription", s] for s in ("0", "-5", "nan", "inf", "abc", "1_0")]])
def test_user_rejects_bad_input(capsys, args):
    before = uc.path().read_text()
    assert run_user(capsys, *args)[0] == 2
    assert uc.path().read_text() == before


def test_user_needs_a_repo_key(capsys, monkeypatch):
    monkeypatch.setattr(uc, "repo_key", lambda root: None)
    assert run(capsys, "user", "--login", "dq")[0] == 2


def test_write_rerun_jira_keys_change(repo, capsys):
    two = {**GITHUB, "tracker": "jira", "tracker_scope": "KEY, DEF", "prefix": "KEY"}
    write(capsys, repo, two)
    text = md(repo[1])
    assert "| Jira status DEF: Todo | TODO(dq) |" in text
    code, _, _ = write(capsys, repo, {"tracker_scope": "KEY, OTH", "login": "dq"})
    text = md(repo[1])
    assert code == 0 and "| Jira status OTH: Todo | TODO(dq) |" in text and "Jira status DEF" not in text and "`KEY, OTH`" in text
    write(capsys, repo, {"tracker": "github", "login": "dq"})
    assert "| Jira " not in md(repo[1])
