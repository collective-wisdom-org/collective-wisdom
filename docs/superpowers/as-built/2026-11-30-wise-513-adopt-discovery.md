# As-built: Help agents find the team when adopting it in an existing repo (WISE-513)

**Shipped:** in PR #PRNUM
**Ticket:** WISE-513
**Spec:** [2026-11-30-wise-513-adopt-discovery-design.md](../specs/2026-11-30-wise-513-adopt-discovery-design.md)

## Differs from the spec

- Spec: a `CODEX_HOME` that resolves to the same folder as `~/.codex` is skipped. Shipped: `install.sh` also skips a `CODEX_HOME` that textually equals `$HOME/.codex`, even if the folder does not exist yet, so a dry run on a fresh machine stays quiet.
- Spec: the outside-home check comes before the missing-folder check, with paths compared after resolving links. Shipped: the outside-home check runs before the missing-folder check, and a path counts as under home if it is under either the resolved or the literal `$HOME`.
- Spec: `setup.md` gets a sentence that setup runs in any thread at the root checkout on the target, and the step 1 stop tells the user how to get there. Shipped: `setup.md` got only the sentence "Setup runs in any thread.", because the root-checkout requirement was already stated there. Step 1's stop now tells the user to say `set up this repo` in a T3 thread on the root checkout.
- Spec: the `chief-of-staff` description triggers `set up this repo` and `start the team` in any thread, including a repo with its own setup skill. Shipped wording: "in any thread, even with a repo setup skill".
- Spec: the `CODEX_HOME` test is one table-driven test over the spec's cases. Shipped: one table of 7 cases, the spec's cases plus a symlink to `~/.codex`.
- Spec: the README § Install on a machine change lists `$CODEX_HOME/AGENTS.md` as a target. Shipped: that paragraph also explains the gateway rerun.
