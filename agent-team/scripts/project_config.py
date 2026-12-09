"""Read repo-specific facts from docs/agents/project.md so the agent-team scripts hardcode none.

project.md holds markdown tables of `| Key | Value |` rows. A value is the first backticked token in
the Value cell. `none`, an empty cell and `TODO(...)` text have no backticked token, so they read as unset.
Set PROJECT_MD to read another file (tests do).
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).absolute().parent))
from app_root import root  # noqa: E402

DEFAULT = root() / "docs" / "agents" / "project.md"
FALLBACK_BRANCH_HEAD = "feat/"


def _rows():
    path = Path(os.environ.get("PROJECT_MD") or DEFAULT)
    try:
        text = path.read_text()
    except OSError:
        return []
    return _parse(text)


def _parse(text):
    rows = []
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.lstrip().startswith("|") and len(cells) >= 2:
            rows.append((cells[0], cells[1]))
    return rows


def value(key_prefix, rows=None):
    """First backticked token in the Value cell of the row whose Key starts with key_prefix, or None."""
    for key, val in _rows() if rows is None else rows:
        if key.startswith(key_prefix):
            m = re.search(r"`([^`]+)`", val)
            return m.group(1) if m else None
    return None


def setting(key_prefix, rows=None):
    """Like value, but a Value cell without backticks reads as its bare text: `on` and "on" both give "on".

    None when the row is missing, the cell is empty or the cell starts with TODO(.
    """
    for key, val in _rows() if rows is None else rows:
        if key.startswith(key_prefix):
            m = re.search(r"`([^`]+)`", val)
            if m:
                return m.group(1)
            return None if not val or val.startswith("TODO(") else val
    return None


def no_ci():
    """True when the `Required CI checks` row declares no CI: the cell starts with `none`, in backticks or not."""
    cell = next((v for k, v in _rows() if k.startswith("Required CI checks")), "")
    return bool(re.match(r"`?none\b", cell, re.I))


def release_notes_enabled():
    """False only when the `Publish release notes` row says `off` (any case). A missing row or any other value is True."""
    return (value("Publish release notes") or "").lower() != "off"


def prefix():
    """Issue identifier prefix, e.g. GORP. Raises if project.md doesn't give one."""
    p = value("Issue identifier prefix")
    if not p or not re.fullmatch(r"[A-Z][A-Z0-9]*", p):
        raise SystemExit("project.md: 'Issue identifier prefix' row has no usable `PREFIX` value")
    return p


def chief_thread_title():
    """The Chief of Staff thread title, e.g. `CW - Chief of Staff`. Raises SystemExit like prefix()."""
    return f"{prefix()} - Chief of Staff"


def retired_prefixes(rows=None):
    """The `Retired issue prefixes` row as ((prefix, below), ...), oldest first. Empty when unset.

    One backticked token of comma-separated `PREFIX<N` pairs: issues numbered below N keep PREFIX. A missing row, `none`
    or an empty cell is (). A row that is set but bad (bad prefix, the current prefix, a repeat, numbers that do not rise)
    raises SystemExit, so a script never guesses an id.
    """
    v = value("Retired issue prefixes") if rows is None else value("Retired issue prefixes", rows)
    if v is None or v.lower() == "none":
        return ()
    current = value("Issue identifier prefix") if rows is None else value("Issue identifier prefix", rows)
    pairs = []
    for part in v.split(","):
        m = re.fullmatch(r"([A-Z][A-Z0-9]*)<([0-9]+)", part.strip())
        if not m or m[1] == current or m[1] in [p for p, _ in pairs] or (pairs and int(m[2]) <= pairs[-1][1]):
            raise SystemExit(f"project.md: 'Retired issue prefixes' row has no usable `PREFIX<N` list, got `{v}`")
        pairs.append((m[1], int(m[2])))
    return tuple(pairs)


JIRA_STATES = ("Backlog", "Todo", "In Progress", "In Review", "Done", "Canceled")
JIRA_KEY = re.compile(r"[A-Z][A-Z0-9]*")


def _is_jira(rows):
    """True when the Tracker row says `jira`. Read loosely: a missing row or a bad value reads as not jira."""
    cell = next((v for k, v in rows if k == "Tracker" or k.startswith("Tracker (")), "")
    return ((re.search(r"`([^`]+)`", cell) or [None, ""])[1]).lower() == "jira"


def jira_keys(rows=None):
    """The Jira project keys of the `Jira project key` row, in row order, as a tuple.

    One backticked token of comma-separated keys. () when the tracker is not jira or the row is unset. A bad key, a repeated
    key or a first key that is not `Issue identifier prefix` raises SystemExit, so a script never guesses a project.
    The Tracker row is read loosely (a bad value reads as not jira), so prefixes() and ticket_re() survive it.
    """
    rows = _rows() if rows is None else rows
    if not _is_jira(rows):
        return ()
    v = value("Jira project key", rows)
    if v is None:
        return ()
    keys = tuple(k.strip() for k in v.split(","))
    bad = any(not JIRA_KEY.fullmatch(k) for k in keys) or len(set(keys)) != len(keys)
    if bad or keys[0] != value("Issue identifier prefix", rows):
        raise SystemExit(f"project.md: 'Jira project key' row must list unique keys, the first being the Issue identifier prefix, got `{v}`")
    return keys


def _jira_cell(name, rows):
    """(found, token) of the row whose Key is `name` or starts with `name (`: the first backticked token, None when unset."""
    for key, val in rows:
        if key == name or key.startswith(name + " ("):
            m = re.search(r"`([^`]+)`", val)
            return True, m.group(1) if m else None
    return False, None


def jira_status(key, state, rows=None):
    """The Jira status name for `state` of project `key`: the row `Jira status <key>: <state>`, else `Jira status: <state>`.

    A per-key row that is unset is an error, never a fallback to the plain map. Raises SystemExit for a key not in jira_keys(),
    a state not in JIRA_STATES and a missing or unset row.
    """
    rows = _rows() if rows is None else rows
    if key not in jira_keys(rows):
        raise SystemExit(f"project.md: '{key}' is not in the 'Jira project key' row")
    if state not in JIRA_STATES:
        raise SystemExit(f"project.md: '{state}' is not one of {', '.join(JIRA_STATES)}")
    own, name = _jira_cell(f"Jira status {key}: {state}", rows)
    if not own:
        own, name = _jira_cell(f"Jira status: {state}", rows)
    if not name:
        raise SystemExit(f"project.md: no usable `Jira status {key}: {state}` or `Jira status: {state}` row")
    return name


def jira_map(rows=None):
    """[(key, state, name)] for every key and state, keys in row order. SystemExit when a lookup fails or two states of a key share a name."""
    rows = _rows() if rows is None else rows
    keys = jira_keys(rows)
    if not keys:
        raise SystemExit("project.md: no Jira project key (the tracker is not jira, or the row is unset)")
    out = []
    for key in keys:
        names = [jira_status(key, s, rows) for s in JIRA_STATES]
        if len(set(names)) != len(names):
            raise SystemExit(f"project.md: two Jira states of {key} share a status name; map each state to its own Jira status")
        out += [(key, s, n) for s, n in zip(JIRA_STATES, names)]
    return out


REPO_NAME = re.compile(r"[a-z0-9][a-z0-9._-]*")
OWNER_REPO = re.compile(r"[\w.-]+/[\w.-]+")


def jira_repos(rows=None):
    """(repos, default): the `Jira repo: <name>` rows as ((name, owner_repo), ...) in row order, and the default name or None.

    ((), None) when the tracker is not jira or there are no repo rows, so a repo with no list reads as today. A bad name or
    `<owner>/<repo>`, a repeated name or repo (compared case folded), and a `Jira default repo` that names no row raise SystemExit.
    """
    rows = _rows() if rows is None else rows
    if not _is_jira(rows):
        return (), None
    repos = []
    for key, val in rows:
        if not key.startswith("Jira repo: "):
            continue
        name = key[len("Jira repo: "):].strip()
        owner_repo = (re.search(r"`([^`]+)`", val) or [None, ""])[1]
        if not REPO_NAME.fullmatch(name):
            raise SystemExit(f"project.md: '{key}' row name must match [a-z0-9][a-z0-9._-]*")
        if not OWNER_REPO.fullmatch(owner_repo):
            raise SystemExit(f"project.md: '{key}' row has no usable `<owner>/<repo>` value")
        if name in [n for n, _ in repos] or owner_repo.lower() in [r.lower() for _, r in repos]:
            raise SystemExit(f"project.md: '{key}' row repeats a Jira repo name or repo; each must be listed once")
        repos.append((name, owner_repo))
    if not repos:
        return (), None
    default = _jira_cell("Jira default repo", rows)[1]
    if default is None or default.lower() == "none":
        return tuple(repos), None
    if default.lower() not in [n for n, _ in repos]:
        raise SystemExit(f"project.md: 'Jira default repo' row names `{default}`, which is not a Jira repo row")
    return tuple(repos), default.lower()


def _repo_labels(labels):
    """The names of the `repo:<name>` labels, case folded, as a sorted list without repeats."""
    return sorted({l.lower()[5:] for l in labels or () if isinstance(l, str) and l.lower().startswith("repo:")})


def ticket_repo(ticket, rows=None):
    """(name, owner_repo) of the Jira repo a ticket's work lands in, or None when project.md has no `Jira repo:` rows.

    `ticket` is {"key", "labels", "subtask", "parent": {"key", "labels"}}. Order: the ticket's own `repo:<name>` label, the
    parent's when `subtask` is true (the parent is never read otherwise), the `Jira default repo` row. A ticket is blocked, never
    guessed: SystemExit with a `repo: <KEY> ...` line when no step answers, a label names no row, or the labels name two repos.
    """
    repos, default = jira_repos(rows)
    if not repos:
        return None
    key = ticket.get("key") or "?"
    parent = (ticket.get("parent") or {}) if ticket.get("subtask") else {}
    names = ", ".join(n for n, _ in repos)
    for who, labels in ((key, ticket.get("labels")), (f"{key} (its story {parent.get('key') or '?'})", parent.get("labels"))):
        picked = _repo_labels(labels)
        if not picked:
            continue
        unknown = [n for n in picked if n not in dict(repos)]
        if unknown:
            raise SystemExit(f"repo: {who} has a `repo:` label naming no Jira repo row ({', '.join(unknown)}); the rows are {names}")
        if len(picked) > 1:
            raise SystemExit(f"repo: {who} has `repo:` labels naming two repos ({', '.join(picked)}); keep one of {names}")
        return picked[0], dict(repos)[picked[0]]
    if default is None:
        raise SystemExit(f"repo: {key} has no `repo:<name>` label and the board has no Jira default repo; add one of {names}")
    return default, dict(repos)[default]


def prefixes():
    """The current prefix, then the other Jira keys in row order, then the retired prefixes, oldest first."""
    return (prefix(), *jira_keys()[1:], *(p for p, _ in retired_prefixes()))


def ticket_id(number):
    """The id of issue `number`: the first retired pair whose cutover is above it gives its prefix, else the current one."""
    return f"{next((p for p, below in retired_prefixes() if number < below), prefix())}-{number}"


def _alternation(names):
    return "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))


def ticket_re(anchored=False):
    body = f"(?:{_alternation(prefixes())})-\\d+"
    return re.compile(f"^{body}$" if anchored else body)


def ticket_number(tid):
    """The issue number of an id with any known prefix, or None."""
    m = ticket_re(anchored=True).match(tid) if isinstance(tid, str) else None
    return int(tid.rsplit("-", 1)[1]) if m else None


def branch_ticket_id(pre, number):
    """The id for a branch or title match: a Jira key other than the home one gives `KEY-N`, anything else `ticket_id(number)`."""
    other = pre.upper()
    return f"{other}-{number}" if other in jira_keys()[1:] else ticket_id(number)


def same_ticket_key(tid):
    """(group, number) of an id, or None. The current and retired prefixes share one group; each other Jira key is its own."""
    if not (isinstance(tid, str) and ticket_re(anchored=True).match(tid)):
        return None
    pre, number = tid.rsplit("-", 1)
    return (pre if pre in jira_keys()[1:] else prefix(), int(number))


def branch_ticket_re():
    """Regex source for a ticket branch: `<heads>(<lower-case prefixes>)-(\\d+)`. Group 1 is the prefix, group 2 the number."""
    return f"{branch_heads_re()}({_alternation(p.lower() for p in prefixes())})-(\\d+)"


def branch_search_re():
    """Regex source that finds a ticket anywhere in a lower-cased branch name: `(?<![a-z0-9])(<lower-case prefixes>)-(\\d+)(?!\\d)`.

    Unlike branch_ticket_re it is not tied to the branch heads, so `claude/abc-12-x` matches. Group 1 is the prefix, group 2 the number.
    """
    return f"(?<![a-z0-9])({_alternation(p.lower() for p in prefixes())})-(\\d+)(?!\\d)"


def repo(rows=None):
    """`<owner>/<repo>` from project.md, or None."""
    r = value("Repo", rows)
    return r if r and re.fullmatch(r"[\w.-]+/[\w.-]+", r) else None


_warned = False


def _pattern_heads(rows):
    """The heads the Branch pattern row parses to, or None when nothing parsed."""
    pat = value("Branch pattern", rows) or ""
    head = pat.split("<prefix>")[0] if "<prefix>" in pat else ""
    m = re.fullmatch(r"\{([a-z0-9-]+(?:,[a-z0-9-]+)*)\}/", head)
    if m:
        return tuple(f"{name}/" for name in m.group(1).split(","))
    return (head,) if head and not re.search(r"[{},]", head) else None


def branch_pattern_error(rows=None):
    """A one-line message when the Branch pattern row is set but does not parse, else None.

    A missing, empty or TODO( row is None: that reads as the default feat/, as meant.
    """
    rows = _rows() if rows is None else rows
    cell = setting("Branch pattern", rows)
    if cell is None or _pattern_heads(rows):
        return None
    return (
        f"project.md: the Branch pattern row does not parse ({cell}), so the scripts use {FALLBACK_BRANCH_HEAD}. "
        "Write it as {feat,infra}/<prefix>-N-short-title, or a plain head such as work/<prefix>-N-short-title."
    )


def branch_heads(rows=None):
    """Heads before `<prefix>` in the branch pattern, in row order: `{feat,infra}/<prefix>-N` gives ("feat/", "infra/").

    A plain head (`work/<prefix>-N`) gives that one head. No row, no `<prefix>` or a brace list that does not parse gives ("feat/",);
    a row that is set but does not parse also prints branch_pattern_error() to stderr, once per process.
    """
    global _warned
    rows = _rows() if rows is None else rows
    heads = _pattern_heads(rows)
    if heads:
        return heads
    err = branch_pattern_error(rows)
    if err and not _warned:
        _warned = True
        print(err, file=sys.stderr)
    return (FALLBACK_BRANCH_HEAD,)


def branch_head(rows=None):
    """The first head of the branch pattern, the one a new branch uses (e.g. `feat/`)."""
    return branch_heads(rows)[0]


def branch_heads_re(rows=None):
    """The heads as one escaped regex group, e.g. `(?:feat/|infra/)`."""
    return "(?:" + "|".join(re.escape(h) for h in branch_heads(rows)) + ")"


def migrations_dir():
    """Migrations directory without a trailing slash, or None when the repo has none."""
    d = value("Migrations directory")
    return d.strip("/") if d else None


TRACKERS = ("linear", "github", "jira")


def tracker(rows=None):
    """Ticket tracker named in the `Tracker` row: linear, github or jira. Unset reads as linear."""
    t = "linear"
    for key, val in _rows() if rows is None else rows:
        if key == "Tracker" or key.startswith("Tracker ("):  # not the `Tracker scope` row
            m = re.search(r"`([^`]+)`", val)
            t = m.group(1).lower() if m else "linear"
            break
    if t not in TRACKERS:
        raise SystemExit(f"project.md: 'Tracker' row must be one of {', '.join(TRACKERS)}, got `{t}`")
    return t


DEFAULT_TARGET = "main"


def _plain_branch(t):
    """t when it is a plain branch name; SystemExit for anything else."""
    bad = (
        not re.fullmatch(r"[A-Za-z0-9._/-]+", t)
        or t[0] in "-/."
        or t[-1] in "/."
        or t.endswith(".lock")
        or ".." in t
        or "//" in t
    )
    if bad:
        raise SystemExit(f"project.md: 'Merge target branch' row has no usable branch name, got `{t}`")
    return t


def target_branch(rows=None):
    """The branch every PR merges into: the `Merge target branch` row, `main` when unset."""
    return _plain_branch(value("Merge target branch", rows) or DEFAULT_TARGET)


def target_ref():
    """The merge target branch as a full remote-tracking ref name, so a tag named origin/<branch> cannot win."""
    return f"refs/remotes/origin/{target_branch()}"


REVIEW_MODES = ("agents", "ci")


def review_mode(rows=None):
    """`agents` or `ci` from the `Review mode` row (of `rows` when given, else this repo's). A missing or unset row reads as agents.

    Any other value raises SystemExit, so a typo cannot quietly drop a review gate. Callers treat that as a failed read.
    """
    v = value("Review mode", rows)
    if v is None:
        return "agents"
    if v.lower() not in REVIEW_MODES:
        raise SystemExit(f"project.md: 'Review mode' row must be one of {', '.join(REVIEW_MODES)}, got `{v}`")
    return v.lower()


def bot_name(login):
    """A GitHub login without a `[bot]` suffix, lower case."""
    return re.sub(r"\[bot\]$", "", login.strip(), flags=re.I).lower()


def ci_bot(rows=None):
    """The `CI review bot login` row (of `rows` when given, else this repo's) as bot_name() gives it, or None when unset."""
    v = value("CI review bot login", rows)
    return (bot_name(v) or None) if v else None


TOLERANCES = ("strict", "balanced", "permissive")


def _git_in(cwd, cmd):
    """Run a git command in `cwd` and return stdout; raise OSError on any failure."""
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=60)
    except subprocess.SubprocessError as e:
        raise OSError(type(e).__name__)
    if p.returncode:
        raise OSError((p.stderr or p.stdout).strip() or f"exit {p.returncode}")
    return p.stdout


def _git(cmd):
    """Run a git command in the app's checkout and return stdout; raise OSError on any failure."""
    return _git_in(root(), cmd)


def git_at(root):
    """A `run` callable like _git that runs in `root`, so approval_setting(git_at(root)) reads that repo's committed config."""
    return lambda cmd: _git_in(root, cmd)


def _root_rows(run):
    """Rows of project.md in the root checkout, the first entry of `git worktree list`. Raises OSError."""
    first = run(["git", "worktree", "list", "--porcelain"]).strip().split("\n\n")[0].splitlines()
    if not first or not first[0].startswith("worktree "):
        raise OSError("no root checkout in git worktree list")
    try:
        return _parse((Path(first[0].removeprefix("worktree ")) / "docs" / "agents" / "project.md").read_text())
    except ValueError as e:  # undecodable bytes
        raise OSError(type(e).__name__)


def _committed_rows(run):
    """(rows, why): project.md as committed on origin/<target>; rows is None and why says so on any failure. See _committed_text."""
    text, why = _committed_text(run)
    return (None, why) if text is None else (_parse(text), "")


def _committed_text(run):
    """(text, why): the text of project.md as committed on origin/<target>; text is None and why says so on any failure.

    <target> is the `Merge target branch` row of the root checkout's project.md (the first entry of `git worktree list`,
    so a feature worktree's own edit of that row changes nothing), read as refs/remotes/origin/<target>. Never read from a
    working tree. A target that starts with a branch pattern head (from the root checkout's project.md too; an agent can
    push such a branch) or a committed project.md that names another target is a failure too.
    """
    try:
        rows = _root_rows(run)
        target = _plain_branch(value("Merge target branch", rows) or DEFAULT_TARGET)
    except OSError as e:
        return None, f"could not read project.md in the root checkout: {e}"
    except SystemExit as e:
        return None, str(e)
    if target.startswith(branch_heads(rows)):
        return None, f"merge target branch `{target}` is a ticket branch"
    try:
        run(["git", "fetch", "origin", target])
        text = run(["git", "show", f"refs/remotes/origin/{target}:docs/agents/project.md"])
        committed = _plain_branch(value("Merge target branch", _parse(text)) or DEFAULT_TARGET)
    except OSError as e:
        return None, f"could not read project.md on origin/{target}: {e}"
    except SystemExit as e:
        return None, str(e)
    if committed != target:
        return None, f"project.md on origin/{target} names merge target branch `{committed}`, not `{target}`"
    return text, ""


def living_docs(run=_git):
    """(prefix, entries) from project.md as committed on origin/<target>, or None on any failure to read or parse it.

    entries are the backticked paths on the `Living docs to search:` line of the `## Docs check` section. A line with no
    backticked path, a missing line and a missing or malformed `Issue identifier prefix` row are failures. Never read from a working tree.
    """
    text, _ = _committed_text(run)
    if text is None:
        return None
    pre = value("Issue identifier prefix", _parse(text))
    if not pre or not re.fullmatch(r"[A-Z][A-Z0-9]*", pre):
        return None
    section = re.search(r"^## Docs check[ \t]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    line = next((l for l in (section.group(1) if section else "").splitlines() if l.lstrip("- ").startswith("Living docs to search:")), None)
    entries = re.findall(r"`([^`]+)`", line.split(":", 1)[1]) if line else []
    return (pre, entries) if entries else None


def approval_setting(run=_git):
    """(tolerance, note) from the `Approval risk tolerance` row of project.md as committed on origin/<target>.

    Every failure to read (`_committed_rows`) and every unknown value gives ("strict", why). note is "" when the row set the level.
    """
    rows, why = _committed_rows(run)
    if rows is None:
        return "strict", why
    v = value("Approval risk tolerance", rows)
    if v is None:
        return "strict", "no Approval risk tolerance value on the merge target branch"
    if v.lower() not in TOLERANCES:
        return "strict", f"unknown Approval risk tolerance `{v}`"
    return v.lower(), ""


def approval_tolerance(run=_git):
    """`strict`, `balanced` or `permissive`; `strict` for anything missing, unknown or unreadable."""
    return approval_setting(run)[0]


def no_hands_setting(run=_git):
    """(on, ticket_cap, cost_cap, note) from the three No Hands rows of project.md as committed on origin/<target>.

    on is True only when the `No Hands` row says `on` and both caps (`No Hands ticket cap`, `No Hands cost cap`) are positive
    whole numbers. A missing row, an unknown value, a bad cap and every failure to read (`_committed_rows`) give
    (False, 0, 0, why). note is "" when the rows are fine.
    """
    rows, why = _committed_rows(run)
    if rows is None:
        return False, 0, 0, why
    cell = next((v for k, v in rows if k == "No Hands" or k.startswith("No Hands (")), "")
    mode = (re.search(r"`([^`]+)`", cell) or [None, None])[1]
    if (mode or "").lower() not in ("off", "on"):
        return False, 0, 0, "no usable No Hands value on the merge target branch" if mode is None else f"unknown No Hands value `{mode}`"
    caps = [value(k, rows) for k in ("No Hands ticket cap", "No Hands cost cap")]
    if not all(c and re.fullmatch(r"[0-9]+", c) and int(c) > 0 for c in caps):
        return False, 0, 0, "No Hands ticket cap and cost cap must be positive whole numbers"
    return mode.lower() == "on", int(caps[0]), int(caps[1]), ""


def review_after_conflict(run=_git):
    """`off` or `on` from the `Review after conflict resolution` row of project.md as committed on origin/<target>.

    A missing row is `off`. An unknown value, and any failure to read (`_committed_rows`), is `on`: the safe side is to review.
    """
    rows, _ = _committed_rows(run)
    if rows is None:
        return "on"
    if not any(k.startswith("Review after conflict resolution") for k, _ in rows):
        return "off"
    v = (value("Review after conflict resolution", rows) or "").lower()
    return v if v in ("off", "on") else "on"


def rows_at(root):
    """The rows of <root>/docs/agents/project.md; SystemExit when the file is missing or unreadable."""
    path = Path(root) / "docs" / "agents" / "project.md"
    try:
        return _parse(path.read_text())
    except (OSError, ValueError) as e:  # ValueError: undecodable bytes
        raise SystemExit(f"project.md: cannot read {path} ({type(e).__name__})")


def repo_facts(root, owner_repo, key, run=None):
    """{"repo", "target", "branch_head", "test", "lint", "approval"} from the project.md of the target repo's root checkout.

    `lint` is the cell as setting() reads it (`none` or a command), or None. `approval` is approval_setting(run or git_at(root))[0].
    SystemExit `BLOCKED: <key> ...` naming the repo when the file is unreadable, its `Repo` row is unset or names another repo, its
    `Test` row is unset, or its `Merge target branch` row is unusable. Other rows keep their defaults.
    """
    def blocked(why):
        return SystemExit(f"BLOCKED: {key} lands in {owner_repo}, but {why}")

    try:
        rows = rows_at(root)
        here = repo(rows)
        if here is None:
            raise blocked("its project.md has no usable Repo row")
        if here.lower() != owner_repo.lower():
            raise blocked(f"its project.md names Repo `{here}`")
        # exact row names: a "Test database" row must not stand in for a missing "Test" row
        test = setting("Test", [(k, v) for k, v in rows if k == "Test" or k.startswith("Test (")])
        if test is None:
            raise blocked("its project.md has no Test command")
        target = target_branch(rows)
    except SystemExit as e:
        raise e if str(e).startswith("BLOCKED:") else blocked(str(e))
    return {
        "repo": owner_repo,
        "target": target,
        "branch_head": branch_head(rows),
        "test": test,
        "lint": setting("Lint", rows),
        "approval": approval_setting(run or git_at(root))[0],
    }


def ticket_scope(entry):
    """(rows, run, root) for the repo a state ticket entry lives in.

    With a `repo` key (cos_state.py checks its shape) these are rows_at(root), git_at(root) and Path(root) of that repo's root
    checkout. Without one they are (None, _git, root()), so a reader given them reads the board home, exactly as before.
    Use rows and run only for the repo-scoped readers; ticket ids, the tracker and the Jira rows always read the board home.
    """
    repo_entry = (entry or {}).get("repo")
    if not repo_entry:
        return None, _git, root()
    where = repo_entry["root"]
    return rows_at(where), git_at(where), Path(where)


def other_checkout(entry):
    """True when a state ticket entry has a `repo` whose root is not the board home checkout (resolved paths)."""
    repo_entry = (entry or {}).get("repo")
    return bool(repo_entry) and Path(repo_entry["root"]).resolve() != root().resolve()


if __name__ == "__main__":
    import sys

    try:
        if sys.argv[1:] == ["no-ci"]:
            print("yes" if no_ci() else "no")
        elif sys.argv[1:] == ["target"]:
            print(target_branch())
        elif sys.argv[1:] == ["chief-title"]:
            print(chief_thread_title())
        elif sys.argv[1:] == ["jira-map"]:
            print("\n".join("\t".join(r) for r in jira_map()))
        elif sys.argv[1:] == ["ticket-repo"]:
            try:
                ticket = json.load(sys.stdin)
            except ValueError:
                raise SystemExit("repo: the ticket on stdin is not JSON")
            if not isinstance(ticket, dict):
                raise SystemExit("repo: the ticket on stdin is not a JSON object")
            got = ticket_repo(ticket)
            print("this-repo" if got is None else "\t".join(got))
        elif sys.argv[1:2] == ["repo-facts"] and len(sys.argv) == 5:
            print("\n".join(f"{k}\t{'' if v is None else v}" for k, v in repo_facts(*sys.argv[2:5]).items()))
        else:
            raise SystemExit("usage: project_config.py no-ci|target|chief-title|jira-map|ticket-repo|repo-facts <root> <owner/repo> <KEY>")
    except SystemExit as e:
        print(e, file=sys.stderr)
        sys.exit(2)
