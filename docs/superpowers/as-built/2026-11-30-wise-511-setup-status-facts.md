# As-built: Fill first setup from status facts (WISE-511)

**Shipped:** in PR #515
**Ticket:** WISE-511
**Spec:** [2026-11-30-wise-511-setup-status-facts-design.md](../specs/2026-11-30-wise-511-setup-status-facts-design.md)

## Differs from the spec

- Spec: `cmd_write` fills repo/host/target before `validate` and `_check_worktree`. Shipped: the fill runs after `project.md` is read (first setup versus repair depends on it, and `_check_worktree` must refuse a linked `project.md` before it is read). `_check_worktree` falls back to the origin target by itself, so refusals behave the same.
- Spec: § State rebuild in startup.md gets a line defining the `top` op shorthand. Shipped: the definition lives only in SKILL.md (§ State, the `cos_state.py apply` paragraph), which points at startup.md § Setup step 3; the compaction pass removed the repeat.
- Spec: the `none` explanation names Codex and a gateway. Shipped: "(no Claude subscription, or no share shown)" in setup.md question 2 and startup.md § User settings check, to keep the added text short.
- Spec: the test sets the origin URL with `url.<bare>.insteadOf`. Shipped: the test fakes only `git remote get-url` and keeps the real `ls-remote` against the bare repo, because `insteadOf` could not serve both reads.
