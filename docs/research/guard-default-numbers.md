# The number each guard's default turns on

Context: [#426](https://github.com/mark-brannan/languette/issues/426) asks, per
guard, whether a user who brings none of this repository's habits wants it on from
the first session. This table gives, per guard, the three numbers that call turns
on: how often it fires, what it costs a user it never fires for, and the way of
working it assumes. Every figure carries its source letter (below). The Decision
column is empty on purpose. No guard is changed here.

Inventory read from `main` at `07d336e` (`.claude-plugin/plugin.json`).
`prose-budget-commit` is gone ([#428](https://github.com/mark-brannan/languette/issues/428)),
so its row is dropped. `guard-databases` and `guard-protected-paths` are listed
as planned and ship no option, so they have no row.

## Sources

| | What | Code | Measured or judged |
|---|---|---|---|
| **A** | The maintainer's decision record (`record_decisions` on), 2026-12-12T22:02Z to 2026-12-13T06:21Z: 8.3 hours, 49 sessions, 10,365 hook calls, 9,283 Bash commands. The installed build denied 48 commands, 49 guard firings (one command tripped two guards); each was re-run through `languette/run.py` on `main`, every option at its default, cwd an empty scratch directory, and 38 firings still deny. The "A on main" column counts those 38. "Per 1k" is per thousand Bash commands. | record: the installed build, `07d336e` from 22:10Z; re-run: `07d336e` | counts measured; "false" judged by reading each command and reason |
| **B** | The same record over an earlier 25.4-hour window: 85 sessions, 9,187 Bash commands ([comment on #426](https://github.com/mark-brannan/languette/issues/426#issuecomment-7628541075)) | `85220f1` (0.0.33) | counts measured; "false" judged |
| **C** | The replay of sampled recorded commands, every guard on, in a stub world ([guard-replay-everyday.md](guard-replay-everyday.md)); the "real" split is its second run | `e20b2ad`, `519b240` | counts measured; real/false split judged |
| **D** | Reading the code: which guard reads the network, a file or git, and when | `07d336e` | read, not run |
| **E** | Wall time of `run.py` on four benign commands, 80 runs, against bare `python3 -I` reading the same stdin; load 8 on 16 cores | `07d336e` | measured |

Both A and B are one machine with heavy parallel agent use: the opposite of the
user #426 asks about. Read their rates as an upper bound on exposure (a guess at
the direction, not measured).

## The cost every user pays

One hook process runs every on-by-default guard on each Bash, Edit, Write and
MCP call. Median 112 ms, p90 135 ms, against 14 ms for a bare `python3 -I`
**[E]**; B measured 108 ms and 122 ms on `0.0.33`. Running one guard at a time
did not separate any single guard's share from the noise **[B]**. Turning one
guard off saves little of this; turning them all off saves all of it (the
hook's shell test skips Python when every guard is off) **[D]**.

## By guard

"Fires" is denials and asks. "False" is the share of firings whose target was
harmless, by reading (judged). "Never fires" is what the guard costs on a call it
lets through, beyond the shared hook time above. "Assumes" is the way of working
the default takes for granted (judged from what the guard refuses and why).

| Guard | Default | Fires: A on main, per 1k | Fires: B, per 1k | False | Cost when it never fires | Assumes | Decision |
|---|---|---|---|---|---|---|---|
| guard-git-work-loss | on | 15 deny, 1.62 **[A]** | 12 deny, 1.31 **[B]** | 0 of 15 **[A]**, 0 of 12 **[B]**, each the command the guard names (`commit -a` 4, `stash pop` 4, `reset --hard` 3, `branch -D` 3, `add -u` 1) | a `git status` and `git ls-files` only on a discard it may let through **[D]** | several sessions or agents share one checkout and one stash stack; a solo user's `commit -a` and `stash pop` are habits it denies as designed | |
| guard-recursive-delete | on | 10 deny, 1.08 **[A]** | 7 deny, 0.76 **[B]** | 9 of 10 targets were under `/tmp` or the session's temp directory, behind a `cd` or a variable set a statement earlier; 1 debatable, a named-file `find -delete` in an agent worktree's subdirectory **[A]**. C: 15 of 23 real firings look false **[C]** | none **[D]** | deletes happen in scratch areas named by literal absolute paths | |
| require-well-formed | on | 9 deny, 0.97 **[A]** | 4 deny, 0.44 **[B]** | 0 of 9: unquoted `(`, unclosed quote, unclosed heredoc **[A]** | the parse it needs for every other guard anyway **[D]** | none: a command that does not parse fails either way | |
| guard-disks | on | 3 deny, 0.32 (4 on the installed build) **[A]** | 17 deny, 1.85 **[B]** | 3 of 3: `cd $_` or a `cd` then a redirect to `$VAR/file` or a relative file **[A]**. [#461](https://github.com/mark-brannan/languette/pull/461) cleared `cd $VAR` then a relative redirect, but not these | none **[D]** | none; its false firings fall on the commonest scratch-file pattern | |
| guard-github-issues | on | 1 deny, 0.11 **[A]** | 3 deny, 0.33 **[B]** | 1 of 1 (a GraphQL read built at run time, counted as a write) **[A]**; 3 of 3 **[B]** | reads the session transcript on an issue write **[D]** | one issue write per human turn; bulk triage by an agent needs a yes each | |
| guard-secrets | on | 0 **[A]** | 3 ask, 0.33 **[B]** | 3 of 3 (`os.environ[...]` named like a token, no value) **[B]**; at least 6 in C (`date -u`, a test cookie) **[C]** | none **[D]** | none | |
| guard-duplicate-prs | on | 0 **[A]** | 2 deny, 0.22 **[B]** | 2 of 2 could not read a body built at run time **[B]**; 12 of 15 real in C **[C]** | one forge read per `gh pr create` that names an issue: 34 creates in A **[A][D]** | PRs close issues with `closes #n`, one PR per issue | |
| guard-bypass-ruleset | on | 0 **[A]** | 1 ask, 0.11 **[B]** | 1 of 1 (a `gh` word built at run time) **[B]**; 7 of 21 real in C **[C]** | two GitHub reads per push naming the default branch, 0.6 to 1.7 s each, so 1.4 to 2.8 s a push on a repo with no ruleset **[B]**; 40 of 175 pushes in A named `main` or `master` **[A]** | the repo has a ruleset that requires a pull request | |
| guard-cross-session-send | on | 0 asks of 8 sends **[A]** | 4 asks of 7 sends **[B]** | 0 of 4 **[B]** | reads the session's history on a send **[D]** | several of the user's sessions message each other | |
| guard-git-stacked-base | on | 0 **[A]** | 0 **[B]** | 0 of 26 asks look false in C **[C]** | one `gh pr list` per remote branch delete **[D]** | stacked PRs, a branch based on another PR's branch | |
| guard-bypass-hooks | on | 0 **[A]** | 0 **[B]** | 0 of 1 real in C **[C]** | none **[D]** | the repo has commit hooks an agent might skip | |
| guard-permissions | on | 0 **[A]** | 0 **[B]** | not read **[C]** | none **[D]** | none | |
| guard-host-availability | on | 0 **[A]** | 0 **[B]** | 0 of 3 **[C]** | none **[D]** | none | |
| guard-pipe-to-shell | on | 0 **[A]** | 0 **[B]** | 0 of 3 **[C]** | none **[D]** | none | |
| guard-scheduled-jobs | on | 0 **[A]** | 0 **[B]** | none in C **[C]** | none **[D]** | none | |
| guard-infra | on | 0 **[A]** | 0 **[B]** | none in C **[C]** | none **[D]** | none | |
| guard-private-terms | on | 0 **[A]** | 0 **[B]** | none in C **[C]** | writes a default redacted-terms file at SessionStart where none is; reads it on a post **[D]** | issue and PR text goes to public repos | |
| ask-first | on, silent without its file | 0 **[A]** | 0 **[B]** | n/a | looks for `.languette/ask-first.json` on each call **[D]** | the repo lists costly commands | |
| deny-always | on, silent without its file | 0 **[A]** | 0 **[B]** | n/a | looks for `.languette/deny-always.json` on each call **[D]** | the repo lists forbidden commands | |
| guard-bypass-labels | on, inert until `bypass_labels` | 0 **[A]** | 0 **[B]** | n/a | none **[D]** | a label merges or skips review | |
| guard-protected-services | on, inert until `protected_services` | 0 **[A]** | 0 **[B]** | n/a | none **[D]** | named services must stay up | |
| guard-sudo | opt-in | off by default | | 0 of 27 real in C **[C]** | none while off | the agent never needs root | |
| guard-worktrees | opt-in | off by default; on the installed build 10 deny, 1.08, 9 of them "can't tell which directory" **[A]** | | 0 of 12 real in C **[C]** | none while off | sessions each work in their own worktree | |
| guard-review-threads | opt-in | off by default | | 11 of 11 real look false in C **[C]** | none while off | a review bot comments on PRs | |
| guard-signed-comments | opt-in, experimental | off by default | | all 320 harness with an App account **[C]** | none while off | comments carry a signature line | |
| `record_decisions` (setting) | opt-in | off by default | | n/a | none while off | someone reads the log | |

## What A cannot show

Only the commands that denied in the record were re-run on `main`, so a guard
that would newly fire on `main` but did not on the installed build is not
counted. The installed build became `07d336e` at 22:10Z, so the gap is the
window's first eight minutes plus any session that started before the update
(a guess: a running session keeps the build it started with). The re-run
changed two rows: guard-disks went from four denials to three, and
guard-worktrees, on in the record, is off by default.

## Reproducing

The record lives under `$XDG_STATE_HOME/languette/decisions.jsonl` (and `.1`).
Count each finding whose `decision` is not `none`, by guard; re-run a denied
command by piping a `PreToolUse` payload (`tool_name` Bash,
`tool_input.command`, `cwd` an empty directory) to
`python3 -I languette/run.py` with no `CLAUDE_PLUGIN_OPTION_*` set. The record's
commands carry private paths, so they are not published here.
