# Chief of Staff: stuck check

Read this when SKILL.md § Child path, Stuck check fires.

**Stuck check.** A `completed` run with no marker is stuck only if the wait check does not say `waiting`: run `python3 ~/.collective-wisdom/scripts/cos_idle_check.py --wait <PREFIX>-N --store <childThreadId>`; its exit code is `--wait` below. Exit 2: fallbacks.md § Wait check. Then run

```
python3 ~/.collective-wisdom/scripts/cos_restart.py <PREFIX>-N --run <recentRuns[0].status> --updated-at <updatedAt> [--marker] [--wait <0|1|2|2twice>] --step "<text>" --missing "<text>" [--spec <path>] --thread <this thread's id> --next
```

`--marker` means the child read reported a marker. Write the two judgement lines yourself, one line each: `--step`, the last step the child finished (from its last assistant message), and `--missing`, the next step (e.g. "run the security review on head <sha>, post it on the PR, then MERGE READY"; in `spec`, the rest of commit, push, `BUILD READY`; in `build` with no PR, the rest of the plan). In `spec`, pass `--spec` when the child's last message gave a spec path. A first stall restarts the child once per stage; a second blocks it.

Do what each `next:` line says; a restart that starts a continuation child passes the ticket's `repo` `target.projectId` (continuation.md). Exit 2 (`restart: cannot <what>`) has no `next:`: fix the call, or tell the user under Needs you.
