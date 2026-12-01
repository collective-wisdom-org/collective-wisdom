# As-built: Route Chief of Staff roles on Codex, including custom provider instances

**Shipped:** in PR #518
**Ticket:** WISE-505
**Spec:** [2026-11-30-wise-505-codex-role-routing-design.md](../specs/2026-11-30-wise-505-codex-role-routing-design.md)

## Differs from the spec

- The spec does not say how `cos_models.py` treats bad flags. It exits 2 with the usage line on an unknown flag, a repeated flag, a flag with no value or a value starting with `-`, and an `--offers` value with no model ids (such as `,`).
- The "offers none of" line joins the offered ids with `, `.
- The `subagent:` prompt names the role doc by role (`code-review.md`, `security-review.md`), not by the `-er` agent file name.
- The spec says the Chief of Staff reads `orchestrator_capabilities` once per thread. As built, it reads it again whenever the session lacks the instance's `driverKind` and model ids (after a reset or compaction, in resume mode, in take over). `session.md` and `ticket-helper.md` allow that read. Nothing is saved in state.
- The exit-1 lines print an instance id or `--offers` value that is not printable through `json.dumps`, so a value cannot forge an output line. `models.md` tells the Chief of Staff to single-quote the instance id and the `--offers` value.
