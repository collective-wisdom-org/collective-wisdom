# As-built: Jira subtasks under stories, and a parent story treated like an epic

**Shipped:** in PR #525
**Ticket:** WISE-524
**Spec:** [2026-12-07-wise-524-jira-subtasks-under-stories-design.md](../specs/2026-12-07-wise-524-jira-subtasks-under-stories-design.md)

## Differs from the spec

- `pm_hygiene.py` `SHAPE` also changed: it now accepts the `every subtask is done` report line. Without it `pm_hygiene.py report` dropped the done-story line as "not in a known shape", so the user would never see it. One case added to `test_pm_hygiene_report.py`.
- The spec only named `ticket_id`, `labels_of` and `parent_id`. Review found that `fill` and `cos_todo.py` also misread Jira's `status`, `fields.priority` and `created`, so `state_of`, `priority_empty` and `cos_todo` `rank`/`created` read them too. `state_of` maps a Jira status back to the team state through the status map of the ticket's own key, and returns the raw name when it maps to none or project.md is unusable.
- The tests use `ABC-` keys, not `DEF-`, because the test fixture pins the prefix to `ABC`.
- The last second-pass case differs: the spec's "story whose `list-children` returns one gives `backlog-count: 0`" also passes on the old code (which drops every Jira ticket and prints 0), so the test uses two stories where `ABC-1` has a child outside the list and expects `children ABC-4`.
- The test adds more lines than the script change (24 against about 14), because each of the five spec cases needed its own row.
- `project-manager/reference.md` also changed: the hygiene child's rules let it add a done story to `pm.needsReported`, and the "step 5" reference became "step 6".
