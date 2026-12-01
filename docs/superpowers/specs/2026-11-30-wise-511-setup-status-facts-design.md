# WISE-511: Fill first setup from status facts and fix two startup doc gaps

**Status:** Shipped
**Ticket:** [#511](https://github.com/collective-wisdom-org/collective-wisdom/issues/511)
**Shipped:** in PR #515, with differences: [as-built](../as-built/2026-11-30-wise-511-setup-status-facts.md)

## Goal

A first `set up this repo` writes the repo, host and merge target that `setup_repo.py status` already found, so a repo whose merge target is `dev` gets `dev` in `project.md` and in the `--base` of the printed `gh.sh pr create` line. Two startup doc gaps that each cost a failed call get fixed: the `top` op shorthand and the subscription question.

## Today

- `setup_repo.py build()` with `fresh` defaults `target` to `main` and `host` to `github.com`, and fails with `a first setup needs: repo` unless the answers carry `repo`. `facts()` (printed by `status`) already has all three, but `setup.md` doesn't say to copy them into `--answers`.
- `cmd_write` reads the merge target for `--next` from the file it just wrote, so a defaulted `main` comes out as `--base main`. When the file can't be read it falls back to `main`. `_check_worktree()` falls back to `main` the same way when the answers have no `target` and `project.md` has no row.
- `startup.md` step 3, `rotation.md`, `rate-limit.md`, `no-hands.md`, `kill-switch.md` and `SKILL.md` write "`top` op `K` = `V`". `cos_state.py op_top()` wants `{"op": "top", "set": {"K": V}}`, and no file shows a full `top` op. A first try failed with `unknown field key`.
- Setup question 2 (`setup.md`) and the user settings check (`startup.md` § User settings check step 3) ask for "dollars of Claude subscription usage". A user with no Claude subscription (Codex through a gateway, say) can't tell that `none` is the answer.

## Change

1. `agent-team/scripts/setup_repo.py`:
   - Split the origin part of `facts()` into `_origin(d)`, returning `host`, `repo` and `target` exactly as `facts()` computes them today (origin URL, `ls-remote --symref origin HEAD`, `main` when that read fails). `facts()` calls it, so `status` output doesn't change. `_origin` runs no `gh` call.
   - `cmd_write`: on a first setup (no `project.md`) and on a repair (`unset_rows` non-empty), fill `repo`, `host` and `target` from `_origin(root)` for each key the answers leave out, before `validate` and `_check_worktree`. A key the answers carry wins. A `null` fact (origin not a GitHub URL) fills nothing, so a first setup still fails with `a first setup needs: repo`. On a repair the filled keys go through `repair()`'s existing filter, so they only reach rows that are unset. A write on a set `project.md` fills nothing: it still changes only the rows named in the answers.
   - `_check_worktree` and the `--next` fallback use `_origin(root)["target"]` where they use `"main"` today. The `branch in (target, "main", "master")` refusal stays.
   - `build()`'s own `target`/`host` defaults stay as the last fallback for direct callers.
   - Docstring: say that `write` takes `repo`, `host` and `target` from the origin facts on a first setup or repair when the answers leave them out.
2. `agent-team/scripts/test_setup_repo.py`: one table-driven test. The `repo` fixture gains an origin: a bare repo whose `HEAD` is `dev` (or `main`), with the root's `origin` URL pointed at `https://github.com/Foo/my-app.git` through `url.<bare>.insteadOf`, so `remote get-url` returns the GitHub URL and `ls-remote` reads the bare repo. Cases:
   - Origin HEAD `dev`, answers without `repo` and `target`: `project.md` has `Merge target branch` `dev` and `Repo` `Foo/my-app`, and `--next` prints `--base dev`.
   - Same, with `"target": "main"` in the answers: the answer wins.
   - Origin not a GitHub URL, no `repo` in the answers: exit 2, `a first setup needs: repo`, nothing written.
   If `insteadOf` can't serve both reads, the test monkeypatches `_origin` instead, and a second small test checks `_origin` against a real bare repo for the target.
3. `agent-team/.claude/skills/chief-of-staff/setup.md`: say that `write` fills repo, host and merge target from `status`, so the answers leave them out unless the user changes one. Question 2 reads: "How many dollars of Claude subscription usage (API equivalent) do you want counted? A number, or `none` when you have no Claude subscription (on Codex or a gateway, say) or don't want a share shown."
4. `agent-team/.claude/skills/chief-of-staff/startup.md`:
   - Step 3 writes the full op once: `[{"op": "top", "set": {"chiefProvider": {"threadId": "<this thread's id>", "provider": "<provider>"}}}]` piped to `cos_state.py apply`.
   - § State rebuild, where the ops are listed: one line that "`top` op `K` = `V`" in these files means `{"op": "top", "set": {"K": V}}`, several keys in one `set`, with step 3 as the example.
   - § User settings check step 3: the same `none` explanation for the figure.
5. `agent-team/.claude/skills/chief-of-staff/SKILL.md` § State, beside the `stage` op example: the same one-line meaning of the shorthand, pointing at `startup.md` step 3. `rotation.md`, `rate-limit.md`, `no-hands.md` and `kill-switch.md` keep the shorthand; SKILL.md, which every turn reads, now defines it.

## Proof

- `python3 -I -m pytest -q agent-team/scripts` passes, including the new table with the `dev` target.
- In a scratch clone whose origin HEAD is not `main`, `setup_repo.py write --answers` without `repo`/`target` and `--next` prints `--base <that branch>` (run by the test above; a manual run is optional).
- `echo '[{"op": "top", "set": {"chiefProvider": {"threadId": "t", "provider": "claude"}}}]' | python3 ~/.collective-wisdom/scripts/cos_state.py --file <scratch> apply` exits 0 on a scratch state file, so the documented example is valid.

## Leaves out

- Skipping question 2 when the Chief of Staff's provider isn't Claude.
- Rewriting the `top` op shorthand in `rotation.md`, `rate-limit.md`, `no-hands.md` and `kill-switch.md`.
- Filling `test`, `prefix` or `product` from the guesses unasked: the user still answers those questions.
- A fallback other than `main` when `ls-remote` can't read the origin's HEAD (offline): `status` prints `main` then too, and the user sees it in the diff.

## Calls I made

- Question 2 explains `none` rather than being skipped for a non-Claude provider. The setup flow doesn't know the provider until startup step 3, and one sentence is a smaller change than a new condition.
- Facts fill on a first setup and on a repair only, never on a write to a set `project.md`, so an "update one row" rerun can't silently change the Repo or merge target.
- `_origin` is split out of `facts()` so `write` skips the `gh auth status` call and the other `status` facts it doesn't need.
- The shorthand gets defined once in SKILL.md and startup.md rather than rewritten as full JSON in every file: the other files stay short, and the ticket's scope asks for one full example.
- `kill-switch.md` is named in Today alongside the files the ticket lists, since it uses the shorthand too; it is not edited.
- Test sizing: one table for the fill rule (target, answer override, null repo), per `AGENTS.md` § Testing.
