# As-built: Route Chief of Staff roles on Codex, including custom provider instances

**Shipped:** in PR #518
**Ticket:** WISE-505
**Spec:** [2026-11-30-wise-505-codex-role-routing-design.md](../specs/2026-11-30-wise-505-codex-role-routing-design.md)

## Differs from the spec

- The spec does not say how `cos_models.py` treats bad flags. It exits 2 with the usage line on an unknown flag, a repeated flag, a flag with no value or a value starting with `-`, and an `--offers` value with no model ids (such as `,`).
- The "offers none of" line joins the offered ids with `, `.
- The `subagent:` prompt names the role doc by role (`code-review.md`, `security-review.md`), not by the `-er` agent file name.
