# WISE-512: Read ticket cost and context size from Codex sessions

**Status:** Shipped
**Ticket:** [#512](https://github.com/collective-wisdom-org/collective-wisdom/issues/512)
**Shipped:** in PR #516, with differences: [as-built](../as-built/2026-11-30-wise-512-codex-cost-context.md)

## Goal

On Codex, the team can see what a ticket cost and how big the Chief of Staff's context is. A Codex ticket run on a priced model gets a dollar figure from `agent_usage.py --ticket`, so the dashboard and the No Hands cost cap see it, and the rotation check prints a context size for a Codex Chief of Staff.

## Today

Facts from main at `7eaa277`, from the ticket, and from this machine.

- `agent_usage.py` reads Claude Code transcripts (`~/.claude/projects`) and Cursor run stores (`~/.cursor/projects`). A Codex child leaves nothing it reads, so `--ticket` misses it, and a ticket run only on Codex exits 2 (`no transcripts`). `cos_status.py` and `no_hands.py` call `ticket_line` in process, so they miss it too (G8).
- `cos_rotation_check.py` keys `RESET_MODES` by `chiefProvider.provider` (`{"claudeAgent": "reset", "cursor": "reset"}`). Codex is missing, so the mode is `none`. With no `$CLAUDE_CODE_SESSION_ID` and no fresh Cursor transcript, the size read falls through to Claude Code's `--context`, which exits 2, so the check prints `rotation-check: cannot read context` (G7, G28).
- T3 names its Codex provider instance `codex` (driver `codex`, in `~/.t3/userdata/settings.json` `providerInstances`). That is the value `chiefProvider.provider` holds for a Codex Chief of Staff.
- Codex writes one rollout file per session at `$CODEX_HOME/sessions/YYYY/MM/DD/rollout-<time>-<id>.jsonl` (default `~/.codex`) and moves it to `$CODEX_HOME/archived_sessions/` when the session is archived. Each line is `{"timestamp", "type", "payload"}`.
  - `session_meta` (first line): `id` (the session id, also in the file name), `cwd`, `timestamp`, `model_provider`, and in a git repo a `git` block with the branch at start.
  - `turn_context`: one per turn, with `model` and `cwd`.
  - `event_msg` with `payload.type` `user_message`: what the user (or the Chief of Staff relay) sent.
  - `event_msg` with `payload.type` `token_count` (per the ticket): `payload.info.total_token_usage` (running total) and `payload.info.last_token_usage` (the last model request), each with `input_tokens`, `cached_input_tokens`, `cache_write_input_tokens`, `output_tokens` and `reasoning_output_tokens`. `info` can be null (a rate-limit-only event).
- The two rollouts on this machine are aborted onboarding sessions with `session_meta`, `turn_context` (model `gpt-6-astra`) and messages but no `token_count` event, and T3's store here has no Codex thread. So the `token_count` shape comes from the ticket, and the link between a T3 thread and a rollout is not seen live.
- `prices.json` has no GPT or Gemini rows, so a run on `gpt-*` has no price.
- WISE-440 (in review) also edits G7, G8 and G28 in `docs/compatibility.md`.

## What links a rollout to a ticket and a model

- **Ticket:** the branch, the same way Cursor does it. The `Branch:` line of the session's first user message, else `git -C <cwd> branch --show-current`. `session_meta.git.branch` is not used: a T3 worktree starts on T3's own `t3/...` branch, and the child switches to the ticket branch later.
- **Project:** `session_meta.cwd` has a path part equal to the main checkout's directory name (`PROJECT`), as Claude Code and Cursor dirs are matched by name. A `cwd` with `worktrees` in it is a child; the root checkout's path is a root session.
- **Thread:** `session_meta.id`. For the Chief of Staff, the rotation check finds it as in § 3.
- **Model:** the `model` of the latest `turn_context` before each `token_count` event.

## Design

### 1. Read Codex rollouts in `agent_usage.py`

A new reader, `read_codex(home)`, globs `sessions/*/*/*/rollout-*.jsonl` and `archived_sessions/rollout-*.jsonl` under the Codex home. It reads the first line first and skips files whose `cwd` is not this project. For the rest it returns one session per file: id, branch, first user message, relays (user messages starting `CHIEF OF STAFF:`, with their times), and requests.

Each request is one `token_count` event with a non-null `info`. Its tokens are the change in `total_token_usage` since the last counted event, so a repeated event counts once; an event whose total did not grow is skipped. Token kinds:

- input: `input_tokens` minus `cached_input_tokens` and `cache_write_input_tokens`, not below 0
- output: `output_tokens` (reasoning tokens are already in it, so `reasoning_output_tokens` is not added)
- read: `cached_input_tokens`
- write: `cache_write_input_tokens`, at the 5 minute rate as on Cursor

The model's family comes from `family()` as for every other run. A model with no price is unpriced: its tokens count, its dollars do not. A line that is not JSON (the last line while Codex is writing it) is skipped. A file that cannot be opened is reported on stderr and marks the ticket `cannot read a Codex session`.

The Codex home is `--codex-home DIR`, else `$CODEX_HOME`, else `~/.codex`. A missing dir means no Codex runs.

### 2. Where the Codex runs show up

- `--ticket`: Codex worktree sessions on the ticket's branch join the child runs, split into spec, build and merge at the relays by time. The cost part adds `, Codex $Z` after the Cursor part when the ticket has Codex runs. The subscription share stays the Claude Code dollars only. An unpriced Codex run or an unreadable Codex session gives the `cost unknown (...)` line, as on Cursor. A ticket run only on Codex no longer exits 2.
- `ticket_line` takes a `codex` home that defaults to the same lookup, so `cos_status.py` and `no_hands.py` get Codex runs with no change.
- The window report: Codex child sessions join their branch's row, Codex root sessions get a `root codex <id> <first message>` row, and unpriced Codex models get a `not priced:` line, as Cursor runs do.
- `--turns` and `--context` stay Claude Code only.

### 3. Context size in the rotation check

`agent_usage.codex_context(home, session)` returns `(tokens, started)`: `last_token_usage.input_tokens` of the session's latest `token_count` event (input including cache, the prompt size, as Claude Code's figure is), and `session_meta.timestamp`. It returns `None` when the session has no `token_count` event yet.

In `cos_rotation_check.py`, when `$CLAUDE_CODE_SESSION_ID` is unset and state's `chiefProvider.provider` is `codex`, plain mode finds the session as `$CODEX_THREAD_ID` when Codex sets it, else the newest rollout whose `cwd` is the root checkout and that changed in the last 2 minutes (the Cursor lookup's window). It saves that id as `chiefSessionId` and reads the size with `codex_context`. No session found, or no usage yet, prints `ok (no reset on codex; size unknown)` and exits 0 instead of `cannot read context`. With a size it prints `ok (no reset on codex; context=<N>k)`. `--record-takeover` saves `takeoverContext` from that size right away: Codex writes `token_count` as it goes, so there is no pending step as on Cursor.

`RESET_MODES` gets no `codex` entry, so the mode stays `none` (§ Calls I made).

### 4. Docs

- `agent_usage.py` and `cos_rotation_check.py` docstrings, and the `no_hands.py` line that says a Codex child's cost is unknown.
- `docs/compatibility.md`: the Codex cells of "Usage and cost report" and "Context reset (rotation check)", the No Hands cost cap note, and G7, G8 and G28. The build merges `origin/main` before editing these, and again before the PR if WISE-440 merged meanwhile.
- Any chief-of-staff doc that says the rotation check cannot read a Codex size (the build greps for it).

## Leaves out

- A reset mode for Codex. `RESET_MODES` stays `none` until a hand reset of a Codex Chief of Staff is recorded (G28).
- A Stop hook for Codex (G7).
- GPT and Gemini prices, so a Codex run on `gpt-*` is `cost unknown` until they are added.
- Gantt rows and per-run cost for Codex children in the `agent-gantt` mod.
- Model routing on Codex (#505).
- Reading a `CODEX_HOME` that is set only in T3's Codex instance settings. A caller that is not running under that instance (a Claude Code Chief of Staff reading a Codex child) sees only its own `$CODEX_HOME` or `~/.codex`.
- `--turns` and `--context` for Codex.

## Acceptance

- `agent_usage.py --ticket <id>` gives a dollar figure for a ticket whose Codex rollout uses a priced model, shown by a test with a fake Codex home.
- The rotation check prints `ok (no reset on codex; context=<N>k)` for a Codex Chief of Staff, shown by a test with a fake Codex home.
- `python3 -I -m pytest -q agent-team/scripts` passes, with a table-driven test over sample rollout lines: token kinds, a repeated event, a null `info`, a model change between turns, an unpriced model, a partial last line.

## Calls I made

- **Codex keeps reset mode `none`.** The ticket says to pick a mode after checking a reset works. This machine has no Codex thread in T3, so I could not check one. The size is read and printed, but no `rotate:` fires on Codex. Turning on `reset` needs a live hand reset first, as Cursor had in WISE-441.
- **Nothing is checked against a live Codex run.** The `token_count` fields come from the ticket; the local rollouts have none. `$CODEX_THREAD_ID` is used only if Codex sets it, with the newest-rollout lookup as the fallback. The PR lists these under Not proven.
- A ticket's Codex run is found by branch (`Branch:` line, else the worktree's git branch), not by T3 thread id, the same as Cursor.
- Per-request tokens come from the change in the running total, not from `last_token_usage`, so a repeated `token_count` event is not counted twice.
- Reasoning tokens are treated as part of `output_tokens` and not added again.
- Cache writes are priced at the 5 minute rate, as on Cursor.
- Archived rollouts are read too, so archiving a thread does not drop its cost.
- A Codex Chief of Staff with no readable size prints `size unknown` and exits 0 rather than `cannot read context`: with mode `none` there is nothing a size could trigger.
- Only the provider id `codex` counts as Codex in the rotation check. A Codex instance the user named something else keeps today's behaviour.
- The `--ticket` line names Codex dollars as `, Codex $Z`, next to `, Cursor $Y`.
