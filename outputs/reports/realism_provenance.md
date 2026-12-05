# Realism provenance (verified 2026-12-05 via `gh` and PyPI; raw: outputs/reports/upstream_freshness.json)

Only facts checked on that date are cited. "No related upstream item found" means the `gh issue/pr list --search`
queries recorded in upstream_freshness.json returned nothing relevant; it does NOT prove none exists.

| Task | Verified upstream context | Ecosystem analogs (PyPI, verified) |
|---|---|---|
| task_2 requires=/conflicts_with= | pallets/click#257 "Ability to create mutually exclusive option groups" (CLOSED, stateReason COMPLETED, closed 2015-07-19, label `parsing`, 37 comments); #509 "Mutually exclusive option groups" (CLOSED/COMPLETED 2016-03-04); #2252 (CLOSED/COMPLETED 2022-04-11); #2342 "Add mutually exclusive and mutually dependent options" (CLOSED, NOT_PLANNED, 2022-08-22). Not in origin/main (0 hits for `conflicts_with`). Note: GitHub does not say #257 was *declined*; only #2342 is NOT_PLANNED. | cloup 4.0.0 ("option groups, constraints, subcommand sections"); click-option-group 0.5.10 ("Option groups missing in Click") |
| task_4 help_group | #373 "Equivalent of argparse's add_argument_group, help sections" is still OPEN (label `help output`, 28 comments); #604 "Visually group options in the help printout" (CLOSED/COMPLETED 2018-05-15); #2437 "Allow splitting help message into group sections" (CLOSED/COMPLETED 2023-01-19). Not in origin/main (0 hits for `help_group`, `write_grouped_dl`). | cloup, click-option-group (same packages) |
| task_1 Duration | No related upstream issue/PR found by search. 0 hits for DurationParamType/DURATION on origin/main. | none verified |
| task_3 prompt max_attempts | No related upstream issue/PR found by search. 0 hits for `max_attempts` on origin/main. | none verified |
| task_5 Result.json | No related upstream issue/PR found by search (#371 added .stdout/.stderr to Result, a different feature). 0 hits for `def json(` / `result.json(` on origin/main. | none verified |

Snapshot: origin/main = 08b803cf32ceb2ae6a772c62d5da42757a897d44 (2026-11-16), 86 commits after 8.5.0; tags after 8.5.0: 8.5.1 only.
