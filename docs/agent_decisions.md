# Agent decisions

Append-only. Each entry is a call an agent made in pencil: a default it took
under the one-way-door test, with its undo. Written by `agent-decision`; the
heading is the UTC stamp, so `agent_decisions.md#<stamp>` links one entry.

### 20261004t044000z
- prose-budget-commit denies on engine exit 2 (bad budgets config or engine without --staged), failing closed Undo: change '2) deny' to 'exit 0' in hooks/prose-budget-commit.sh ([#36](https://github.com/mark-brannan/languette/pull/36))
- prose-budget-commit keeps the upstream deny line 'Do not ask the user; this is settled.' Undo: edit the deny string in hooks/prose-budget-commit.sh and its scenario ([#36](https://github.com/mark-brannan/languette/pull/36))
- README replaces the config key/guard table with 'by its name with underscores' Undo: revert README hunk from 1e196c1 ([#36](https://github.com/mark-brannan/languette/pull/36))
- prose-budget-commit ships with the --staged gap (pathspec commit, add && commit in one call) documented, not closed Undo: detect pathspec/chained add in segment() and run the engine on those files ([#36](https://github.com/mark-brannan/languette/pull/36))

### 20261004t051544z
- no-checkout-home judges git from where the last cd landed (a cd replaces the directory), so `(cd x); git checkout y` from $HOME is a known false allow; Solace chose this over keeping the session cwd as a candidate after transcripts showed 82 of 102 checkouts from $HOME begin with a cd and 0 use a cd subshell. Undo: keep every cd target and the session cwd as candidates ([#37](https://github.com/mark-brannan/languette/pull/37))

### 20261004t062709z
- README no-git-footguns bullet reads 'and other moves' not 'and the other moves', so the approved text fits the 110-character one-line rule Undo: restore 'the' in the no-git-footguns bullet; the line is then 114 characters rendered ([#38](https://github.com/mark-brannan/languette/pull/38))
- public-issue-guard keeps its hooks.json matcher unchanged after the label denial moved out, since every tool it names also posts text Undo: narrow the PreToolUse matcher in hooks/hooks.json to the tools that post text ([#38](https://github.com/mark-brannan/languette/pull/38))
- README Configuration names no-foreign-worktree as the second opt-in guard, a correction of a sentence this PR made false, under the rule that adds nothing else to the README Undo: revert 2e4d55e ([#39](https://github.com/mark-brannan/languette/pull/39))

### 20261004t082010z
- The engine moved from languette#42 into #41 (spec+engine), #42 became wiring only; the stack branches were fast-forwarded, so the local branch claude/no-bypass-labels-wt is stale: reset it to origin before any mergify stack push Undo: revert the commit; nothing built on it ([#41](https://github.com/mark-brannan/languette/pull/41))
- An MCP tool is a write unless its name says list/get/search/read; any field whose name says label is read, one that says ID is refused (no-bypass-labels) Undo: revert the commit; nothing built on it ([#41](https://github.com/mark-brannan/languette/pull/41))

### 20261004t082011z
- gh alias set with a bypass label in its expansion denies; gh alias import is refused unread (no-bypass-labels) Undo: revert the commit; nothing built on it ([#41](https://github.com/mark-brannan/languette/pull/41))

### 20261004t083037z
- no-bypass-labels trusts a file it reads (--input, -F @file) only when nothing but gh, cd/pushd/popd/true/: and shells running quoted text is in the call Undo: drop _alone; one function ([#41](https://github.com/mark-brannan/languette/pull/41))
- An MCP tool reads only when its name leads with list/get/search/read and no later word is a write word (add, set, update, or, and, then, ...) Undo: match the read verb anywhere again; one function ([#41](https://github.com/mark-brannan/languette/pull/41))
- In an MCP tool whose name says label, every string field is read as a candidate label name Undo: drop the any_string branch in _mcp ([#41](https://github.com/mark-brannan/languette/pull/41))
- gh api --input is read on every path; a non-JSON payload denies only on a known label path, while stdin with no heredoc denies on any path Undo: restore the LABEL_PATH gate on --input ([#41](https://github.com/mark-brannan/languette/pull/41))

### 20261004t084420z
- MCP read-tool detection stays a denylist of write words after the read verb, widened (modify, change, tag, attach, delete, ...), rather than an allowlist of read-tool names Undo: an allowlist of whole read-tool names instead ([#41](https://github.com/mark-brannan/languette/pull/41))
- true, : and cd may share a call with a file-reading gh even with a redirect, since they can only truncate the file; pushd and popd may not, since they print the stack Undo: refuse any redirect in the call instead ([#41](https://github.com/mark-brannan/languette/pull/41))

### 20261004t114814z
- no-perm-sweep, no-pipe-to-shell and no-disk-wreck each ship in both engines (awk hook and Python guard), run from one scenario file Undo: delete the Python guard and drop @python from the feature; the hook keeps working ([#55](https://github.com/mark-brannan/languette/pull/55))

### 20261004t114823z
- LANGUETTE_PERM_ALLOW takes absolute paths only, no bare names (no-perm-sweep) Undo: accept names as no-rm-tree does; one case in parse_allow in the hook and the guard ([#55](https://github.com/mark-brannan/languette/pull/55))

### 20261004t114824z
- chmod 777 is judged like a sweep (allowed inside the agent's areas) rather than denied everywhere (no-perm-sweep) Undo: drop the allowlist step for the world-writable case; one branch in perm() ([#55](https://github.com/mark-brannan/languette/pull/55))

### 20261004t114825z
- a recursive target inside any .git is denied even in an agent's area (no-perm-sweep) Undo: drop the .git component check in target() ([#55](https://github.com/mark-brannan/languette/pull/55))
- shutdown, reboot, halt and poweroff match at command position, so sudo -u root reboot is a known false allow (no-disk-wreck) Undo: match the words anywhere in a segment and accept false denies on npm run halt ([#55](https://github.com/mark-brannan/languette/pull/55))

### 20261004t192745z
- env -C, sudo -D and sudo -R (a chroot) count as a cd in every spelling getopt takes (attached, clustered, a long-option prefix); only the options of the wrapper itself are read, and one the guard does not know errs toward denying a relative path (no-perm-sweep, no-disk-wreck) Undo: match the detached -C, -D and --chdir spellings only; one regex in paths.chdir_wrapper and chdirw() in the two hooks ([#55](https://github.com/mark-brannan/languette/pull/55))

### 20261007t041411z
- no-ruleset-bypass denies a push to a PR-only default branch rather than asking; the user's bypass stays in their own terminal Undo: deny( -> ask( in _judge ([#64](https://github.com/mark-brannan/languette/pull/64))
- no-ruleset-bypass also denies gh pr merge --admin, the same bypass through another door Undo: drop _admin_merge ([#64](https://github.com/mark-brannan/languette/pull/64))
- no-ruleset-bypass asks GitHub only for the remote's default branch, so feature pushes stay offline Undo: hits = dsts in _judge ([#64](https://github.com/mark-brannan/languette/pull/64))
- no-ruleset-bypass reads GitHub's 403 'upgrade to Pro' as no rules, so free private repos push freely Undo: drop the upgrade branch in _requires_pr ([#64](https://github.com/mark-brannan/languette/pull/64))
### 20261004t192604z
- no-iac-destroy is one toggle (no_iac_destroy) covering the destroys and the unattended applies (apply -auto-approve, pulumi up --yes, cdk deploy --require-approval never) alike Undo: split the three apply rules behind their own option in hooks.json and plugin.json ([#54](https://github.com/mark-brannan/languette/pull/54))

### 20261007t063804z
- no-ruleset-bypass watches main and master beside the remote's HEAD, since that HEAD is a local ref the agent can move Undo: defaults = [the remote HEAD's branch] alone in _judge ([#64](https://github.com/mark-brannan/languette/pull/64))
- no-ruleset-bypass asks after a cd the shell may undo before the push (subshell, group, pipe, ||) or a popd, rather than trusting the cd Undo: drop _UNDOES_CD and the popd clause in _walk ([#64](https://github.com/mark-brannan/languette/pull/64))
### 20261007t011723z
- A text that only might be shell (a nested string, the heredoc-stripped text) that shfmt refuses is read by the awk rung; only the command itself is denied Undo: make Scan raise Unparseable for every text ([#62](https://github.com/mark-brannan/languette/pull/62))
- The shfmt rung keeps the token contract by running the awk lexer over the AST's pieces; the four awk-shaped rows are not re-baselined Undo: map the AST directly and re-baseline those rows ([#62](https://github.com/mark-brannan/languette/pull/62))
- shfmt reads as bash (-ln=bash) Undo: change the flag in _shfmt_tree ([#62](https://github.com/mark-brannan/languette/pull/62))
- The awk rung in run.py is scan.py's port of lib-shell-words.awk, not a subprocess awk Undo: shell out to awk in the awk rung ([#62](https://github.com/mark-brannan/languette/pull/62))

### 20261007t011724z
- Branched from main while #52 is open, Depends-On: #52 holding the merge Undo: rebase onto #52's head ([#62](https://github.com/mark-brannan/languette/pull/62))
### 20261004t192604z
- no-iac-destroy is one toggle (no_iac_destroy) covering the destroys and the unattended applies (apply -auto-approve, pulumi up --yes, cdk deploy --require-approval never) alike Undo: split the three apply rules behind their own option in hooks.json and plugin.json ([#54](https://github.com/mark-brannan/languette/pull/54))

### 20261007t095052z
- With parse_check=false, the other Python guards read an unparseable Bash command on the awk rung instead of skipping it (the bot's fix); the alternative was denying it outright as before the split Undo: revert e6196ea ([#65](https://github.com/mark-brannan/languette/pull/65))

### 20261007t105057z
- The #55 guards take the curia's names, so the entries above that name them read under the old ones: no-perm-sweep is guard-permissions, no-pipe-to-shell is guard-pipe-to-shell, and no-disk-wreck splits three ways in both engines: guard-disk (dd, mkfs, wipefs, shred, a write onto a device, the cd-into-/dev tracking), guard-host-availability (shutdown, reboot, halt, poweroff, the fork bomb) and guard-scheduled-jobs (crontab -r). Their hooks.json entries run run.py, as guard-recursive-delete's does Undo: git revert the rename-and-split commit on #55 ([#55](https://github.com/mark-brannan/languette/pull/55))

### 20261007t114536z
- The three stub guards are listed in the README's guard list, marked (planned), not in a line under Development. Undo: move the bullet back to the line under Development ([#69](https://github.com/mark-brannan/languette/pull/69))

### 20261007t193515z
- bash -n sits below the pip slot and above awk on the parser ladder; the ruling names shfmt, pip, awk, and bash -n was not on it Undo: reorder scan.RUNGS ([#74](https://github.com/mark-brannan/languette/pull/74))
- The awk rung refuses only a quote left open at the end, read by the lexer's own rules after heredoc bodies are stripped Undo: drop _awk's raise in scan.py ([#74](https://github.com/mark-brannan/languette/pull/74))

### 20261007t193847z
- A tree-sitter MISSING node gives a column, like an ERROR node Undo: drop 'or n.is_missing' in scan._ts_error ([#75](https://github.com/mark-brannan/languette/pull/75))

### 20261007t193848z
- A tree-sitter crash or failed import adds no column; the refusal stands as its rung wrote it Undo: raise in scan._tree_sitter's except ([#75](https://github.com/mark-brannan/languette/pull/75))

### 20261007t232120z
- tree-sitter's in-process parse has no timeout, unlike shfmt and bash -n; it runs only on text a rung already refused. Measured: 0.4 s for 200,000 commands and 3 ms for 3,000 nested substitutions Undo: pass a progress_callback to parser.parse in scan._tree_sitter that stops it after a deadline ([#75](https://github.com/mark-brannan/languette/pull/75))

### 20261008t000000z
- The column reads `<rung's message>, at L:C per tree-sitter-bash`, after the deciding rung's own words, which keep bash's line Undo: reformat in scan.parse ([#75](https://github.com/mark-brannan/languette/pull/75))
### 20261007t214340z
- Facts the payload and env carry stay plain arguments to check, not Needs; only facts that need I/O are asked for. Undo: add an env Need kind answered in run.py and route guards' env reads through it ([#81](https://github.com/mark-brannan/languette/pull/81))

### 20261007t223657z
- A tool result the click parser does not recognise as a refusal counts as a call that ran, so its click stays spent; only a declined prompt, a hook error, the classifier or a languette guard's deny gives it back. Undo: widen the refusal pattern in languette/world.py, or treat every error other than 'Exit code N' as never ran ([#81](https://github.com/mark-brannan/languette/pull/81))
- A payload without tool_use_id spends its click for good, as before this PR, rather than matching the call by its command in the transcript. Undo: find the call as the latest unanswered Bash tool_use whose command matches the payload's ([#81](https://github.com/mark-brannan/languette/pull/81))

### 20261007t232027z
- Smoke job pins bashlex 0.18, tree-sitter 0.26.0, tree-sitter-bash 0.25.1, the versions measured green Undo: drop the ==version pins in ci.yml's smoke job ([#73](https://github.com/mark-brannan/languette/pull/73))

### 20261008t004250z
- Restore the six deleted shell headers' spec into the Python guards' docstrings, shell mechanics reworded Undo: git revert bca98fb ([#72](https://github.com/mark-brannan/languette/pull/72))
### 20261008t003728z
- Redaction keeps the command and guards' reasons whole and masks only secret-looking values (credential-named variables and flags, URL passwords, token shapes, long random strings); raw mode masks nothing Undo: edit SECRETS in languette/record.py (mark-brannan/languette#82)
- Records live at $XDG_STATE_HOME/languette/decisions.jsonl, rotated at 8 MiB keeping one .1 Undo: change RECORDS/RECORDS_MAX in languette/world.py (mark-brannan/languette#82)
- Two opt-in booleans, record_decisions and record_raw_commands, as plugin options Undo: rename the keys in plugin.json and record.py (mark-brannan/languette#82)

### 20261008t011048z
- gitleaks' finding on the synthetic curl -u fixture is ignored by fingerprint in .gitleaksignore, not removed by rewriting the branch Undo: delete .gitleaksignore (once squash-merged, main never holds the commit it names) (mark-brannan/languette#89)

### 20261008t011533z
- A refspec $NAME is read as the literal export NAME=lit set; declare, typeset and local turn resolution off for the line Undo: widen _Literals in guard_bypass_ruleset.py ([#91](https://github.com/mark-brannan/languette/pull/91))
- NAME=lit; git push (a ; not &&) is trusted though a readonly NAME inherited from the shell would make the set fail; shell-set names are excluded Undo: require && between the set and the push ([#91](https://github.com/mark-brannan/languette/pull/91))
- A . in command position or any shell keyword on the line turns literal resolution off, stricter than needed Undo: narrow _RESERVED in guard_bypass_ruleset.py ([#91](https://github.com/mark-brannan/languette/pull/91))

### 20261008t014318z
- A parser killed by a signal denies instead of falling to the next rung (kill -9 moved out of the crash test) Undo: drop the returncode < 0 check in scan._run ([#93](https://github.com/mark-brannan/languette/pull/93))
- An OSError other than FileNotFoundError running a parser denies Undo: catch OSError with FileNotFoundError in scan._run ([#93](https://github.com/mark-brannan/languette/pull/93))

### 20261008t021218z
- The nesting limit is 10,000 weight (~450 ms of shfmt at 0.25 CPU, 4x under its 2 s timeout); the length limit is 64 KB Undo: raise WEIGHT_MAX in scan.py ([#93](https://github.com/mark-brannan/languette/pull/93))
- A nested text over the limit raises through Scan like RunFailed, never falls to awk Undo: let Scan catch TooBig and fall to awk ([#93](https://github.com/mark-brannan/languette/pull/93))
### 20261008t012656z
- Any bashlex error that carries a position gives the column, not only an open pair or an early end; a bashlex grammar gap (`[[ ]]`, a quoted heredoc delimiter) can then point at a spot other than the rung's fault Undo: in scan._bashlex, return None unless the error is a MatchedPairError or 'unexpected EOF' ([#77](https://github.com/mark-brannan/languette/pull/77))
- A bashlex crash, failed import, or error with no position adds no column; the refusal stands as its rung wrote it Undo: raise in scan._bashlex's except ([#77](https://github.com/mark-brannan/languette/pull/77))
- bashlex's in-process parse has no timeout; it runs only on text a rung refused and tree-sitter left without a column. Measured, bashlex 0.18: 0.9 s for 20,000 commands (180 KB), 0 s for 3,000 nested substitutions (no column) Undo: run bashlex in a subprocess with a deadline, as bash -n runs ([#77](https://github.com/mark-brannan/languette/pull/77))

### 20261008t034107z
- guard-secrets: a context-only hit asks and a shape hit denies; the verdict layer can remap once #76 settles Undo: in guard_secrets.check, return deny for contexts too ([#97](https://github.com/mark-brannan/languette/pull/97))
- guard-secrets: short options other than -u (-p and the rest) are not read as credentials; too many other meanings Undo: add the option to secrets._OPTS ([#97](https://github.com/mark-brannan/languette/pull/97))
- secrets.redact masks the value, not the key: GITHUB_TOKEN=**** Undo: widen the Finding span to the whole word ([#97](https://github.com/mark-brannan/languette/pull/97))
- guard-secrets: -u user:pass and --user user:pass are read as a credential; other short options still are not Undo: drop the _USER_OPTS branch in secrets._context ([#97](https://github.com/mark-brannan/languette/pull/97))
- guard-secrets: a project pattern's regex is capped at 512 characters and may not reuse a shipped rule id; no backtracking bound beyond the hook's timeout Undo: drop the MAX_REGEX and _SHIPPED checks in guard_secrets._load ([#97](https://github.com/mark-brannan/languette/pull/97))
### 20261008t024021z
- A failed parser run (RunFailed: timeout, signal, OS) gets no pip-parser column; the column belongs to a refusal of the text, and a retry message with one reads as a syntax fault Undo: drop the isinstance(e, RunFailed) test in scan.parse ([#93](https://github.com/mark-brannan/languette/pull/93))

### 20261008t053753z
- A project secret pattern that nests one unbounded repeat inside another is refused, read from the stdlib regex parser (re._parser, sre_parse before 3.11); a time budget was not added, Solace's choice. Undo: delete _nested_repeat and its check in guard_secrets._load ([#97](https://github.com/mark-brannan/languette/pull/97))
### 20261008t034001z
- guard-git-work-loss, guard-git-stacked-base and guard-worktrees are ported in today's runner shape (a check that yields Needs), not epic #76's pure functions Undo: rework under #76 ([#96](https://github.com/mark-brannan/languette/pull/96))
- guard-git-stacked-base keeps `timeout 20 gh pr list` and asks when neither timeout nor gtimeout is installed, as its feature file says Undo: bound gh in World's subprocess call alone and drop the timeout rows from guard-git-stacked-base.feature ([#96](https://github.com/mark-brannan/languette/pull/96))
- guard-worktrees reads and writes its per-session record, globs for the scratchpad and stats claim-stamp.sh directly, not through World Undo: move them behind Needs under #76 ([#96](https://github.com/mark-brannan/languette/pull/96)) -- undone in #96 itself: they are World's `worktree` and `which` facts; the write still happens before the verdict, which is #76's
- checkout-home resolves a relative cd or -C that follows an earlier cd and judges where it lands; the shell denied it as unresolvable Undo: deny when the base is lost, as the shell did ([#96](https://github.com/mark-brannan/languette/pull/96))
- the fail-open paths claude-review found on #96 (a --config-env or --attr-source value read as the subcommand; an unresolvable --git-dir allowed; checkout-home with git absent allows; foreign with no cwd or no $HOME allows) stay as the shell has them: parity is W2's bar Undo: close each with a feature row, in its own PR ([#96](https://github.com/mark-brannan/languette/pull/96))

### 20261008t054436z
- README lists guard-secrets and guard-cross-session-send before #94 and #97 merge, and records the verdict log as a paragraph under Configuration to stay inside the 325-line cap Undo: drop the two bullets and two Reads rows if either PR closes; give the record a heading once a cap-raise lands ([#101](https://github.com/mark-brannan/languette/pull/101))
### 20261008t035451z
- W4 moves each deleted shell script's rationale into its feature file's description (ruling 1791421640d08e92b2 open) Undo: revert PR 100 ([#100](https://github.com/mark-brannan/languette/pull/100))
- the test harness keeps a subprocess engine for the hooks.json wiring scenarios, renamed shell to hook, and drops the four no-jq-or-awk scenarios Undo: revert PR 100 ([#100](https://github.com/mark-brannan/languette/pull/100))

### 20261008t053443z
- the two bash suites (guard-private-terms, guard-worktrees) stay, moved to tests/ and pointed at languette/run.py: about 200 of their ~306 cases have no feature scenario yet, and all but the obsolete no-awk case pass on the Python guards Undo: delete tests/*.test.sh and their CI steps once features/ holds the cases ([#100](https://github.com/mark-brannan/languette/pull/100))

### 20261008t184222z
- guard-github-issues, guard-private-terms and prose-budget-commit are ported in today's runner shape (a check that yields Needs), not epic #76's pure functions Undo: rework under #76 ([#98](https://github.com/mark-brannan/languette/pull/98))
- prose-budget-commit's engine is the command the prose_budget_command option names (empty: prose-budget on PATH); the Python guard no longer reads PROSE_BUDGET Undo: revert ([#98](https://github.com/mark-brannan/languette/pull/98))
- prose-budget-commit denies on engine exit 2, a bad budgets config (ruling 179108882424d36c8d open) Undo: change rc == 2 in prose_budget_commit.py ([#98](https://github.com/mark-brannan/languette/pull/98))
- guard-github-issues reads the hook event from the payload's hook_event_name, not a prompt/post argument Undo: add an --event argument to run.py ([#98](https://github.com/mark-brannan/languette/pull/98))
- three differences from the shell: an unreadable or directory --body-file denies; an engine past 50 s counts as a crash (no-op); with python3 absent all three deny on their PreToolUse matcher Undo: restore each shell behaviour with a feature row ([#98](https://github.com/mark-brannan/languette/pull/98))
- the PR 98 review's three findings (whole-command HOME rewrite, allow skipping the permission prompt, engine failures as no-ops) stay as the shell has them: parity is W3's bar Undo: close each with a feature row, in its own PR ([#98](https://github.com/mark-brannan/languette/pull/98))
### 20261008t184358z
- guard-secrets: a credential key=value inside a word (after =, ?, &, ;, comma, { or a space) is read as context, its value ending at the next &, comma, ;, } or space Undo: drop the _INNER loop in secrets._context ([#97](https://github.com/mark-brannan/languette/pull/97))

### 20261009t023954z
- purity check walks languette modules the guards import, not only guards and verdict Undo: drop _pure()'s import walk ([#111](https://github.com/mark-brannan/languette/pull/111))

### 20261009t023957z
- HEAD's purity escapes kept as a shrink-only KNOWN list so the PR stays test-only Undo: delete KNOWN once they are Needs ([#111](https://github.com/mark-brannan/languette/pull/111))

### 20261009t024221z
- The purity check also walks the languette modules the guards import, beyond the design doc's guards and the verdict Undo: drop _pure()'s import walk ([#111](https://github.com/mark-brannan/languette/pull/111))

### 20261009t024224z
- HEAD's purity escapes are a shrink-only KNOWN list in the test, not fixed in the test-only PR Undo: delete KNOWN once each escape is a Need ([#111](https://github.com/mark-brannan/languette/pull/111))

### 20261009t024227z
- scan.py's shfmt run is a listed known escape, not an exemption Undo: exempt it in the test ([#111](https://github.com/mark-brannan/languette/pull/111))

### 20261009t040047z
- Door open and spend became acts too, though the brief named four primitives; only claim and take were held back Undo: yield Need door again and restore _door's two ops ([#115](https://github.com/mark-brannan/languette/pull/115))

### 20261009t040049z
- Acts run after every verdict, deny included: a deny skipping worktree-keep would lose a session's first-call adoption Undo: skip world.act in respond() on a deny ([#115](https://github.com/mark-brannan/languette/pull/115))

### 20261009t040051z
- The writes_in_acts fixture gates OS write calls during respond, not only World's act methods Undo: wrap only the ACTS methods ([#115](https://github.com/mark-brannan/languette/pull/115))

### 20261009t041509z
- guard-host-availability keeps only the units nobody stops but to chaos-test the host (dbus, logind, a login session, the run-level targets); ssh, the network, the display manager and getty move to guard-protected-services as its default list Undo: move names between _CORE in guard_host_availability.py and DEFAULT in guard_protected_services.py, with their feature rows ([#116](https://github.com/mark-brannan/languette/pull/116))

### 20261009t041510z
- a protected_services value the user sets replaces the default list, as bypass_labels does, so a power user can drop sshd without turning the guard off Undo: in protected(), return DEFAULT plus the set patterns, and flip the feature row 'a set list replaces the defaults' ([#116](https://github.com/mark-brannan/languette/pull/116))

### 20261009t043310z
- guard-protected-services: ssh, the network, the display manager and getty move from guard-host-availability to the new guard's default list; dbus, logind, login sessions and run-level targets stay Undo: move names between _CORE and DEFAULT with their feature rows ([#116](https://github.com/mark-brannan/languette/pull/116))

### 20261009t043312z
- protected_services: a set list replaces the default list, as bypass_labels does, not adds to it Undo: protected() returns DEFAULT plus the set patterns ([#116](https://github.com/mark-brannan/languette/pull/116))

### 20261009t055700z
- guard-protected-services: ssh, sshd, NetworkManager, systemd-networkd, the network targets, the display managers and getty move from guard-host-availability to the new guard's default list; dbus, logind, login sessions and run-level targets stay Undo: move names between _CORE and DEFAULT with their feature rows ([#116](https://github.com/mark-brannan/languette/pull/116))

### 20261009t055703z
- protected_services: a set list replaces the default list, as bypass_labels does, instead of adding to it as issue #113 said Undo: protected() returns DEFAULT plus the set patterns ([#116](https://github.com/mark-brannan/languette/pull/116))

### 20261009t070910z
- guard-review-threads denies when GitHub cannot be read, where guard-git-stacked-base and guard-bypass-ruleset ask: a thread left open costs a click, one closed unread hides a finding Undo: return ask() instead of deny() in check()'s unreadable branch and its scenario ([#118](https://github.com/mark-brannan/languette/pull/118))

### 20261009t070913z
- guard-review-threads counts a sha only when its 7 to 40 hex characters hold a digit and a letter, so a number or a word like 'effaced' is not a commit Undo: drop the two lookaheads in SHA and the two scenario rows ([#118](https://github.com/mark-brannan/languette/pull/118))

### 20261009t070917z
- guard-review-threads also counts an author GitHub's GraphQL types as Bot, since GraphQL gives bot logins without the [bot] suffix Undo: drop the __typename test in _bot and its row ([#118](https://github.com/mark-brannan/languette/pull/118))

### 20261009t070920z
- guard-review-threads reads a thread's last 100 comments; a longer thread's earlier comments go unread Undo: page comments backwards in _thread ([#118](https://github.com/mark-brannan/languette/pull/118))

### 20261009t070923z
- guard-review-threads does not see a resolve whose query it cannot read (a variable, @file); the gap is named in the feature Undo: deny any gh api graphql call whose query is unreadable and that names a PRRT_ id ([#118](https://github.com/mark-brannan/languette/pull/118))

### 20261009t070926z
- guard-review-threads' deny names a ruling, decision record or issue as the record, not cards or hand-over lines, since the repo's CLAUDE.md names nothing from the host's own workflow Undo: edit DO in guard_review_threads.py ([#118](https://github.com/mark-brannan/languette/pull/118))

### 20261009t070929z
- README gets guard-review-threads only in the Reads table: The guards section is at its 232-word cap and a bullet needs the cap raised in its own PR Undo: raise the cap in its own PR, then add the bullet ([#118](https://github.com/mark-brannan/languette/pull/118))

### 20261009t070933z
- guard-review-threads reads GitHub through the existing run Need, not a new gather kind Undo: add a gh-graphql read kind to world.KINDS and yield it from _thread ([#118](https://github.com/mark-brannan/languette/pull/118))

### 20261009t071255z
- guard-review-threads denies a graphql call whose query it cannot read (a run-time word, query=@file, --input with no heredoc) when it names a PRRT_ id or the command names a resolve; a file-read query naming no thread passes. Supersedes the unseen-query gap above Undo: drop the hidden clause in _resolves and its rows ([#118](https://github.com/mark-brannan/languette/pull/118))

### 20261009t071321z
- guard-signed-comments defaults to on, like every guard but guard-worktrees Undo: default false in .claude-plugin/plugin.json and add guard_signed_comments to OPT_IN in tests/test_repo.py ([#119](https://github.com/mark-brannan/languette/pull/119))

### 20261009t071328z
- guard-signed-comments gates Bash only; the GitHub MCP comment and review tools are not gated yet Undo: give the guard a TOOLS pattern and an MCP branch, as guard-private-terms has ([#119](https://github.com/mark-brannan/languette/pull/119))

### 20261009t071336z
- guard-signed-comments gates comment edits too: a non-GET gh api on a comments path and the three graphql update mutations Undo: drop updateIssueComment, updatePullRequestReviewComment and updatePullRequestReview from _MUTATION and gate only POST on a comments path ([#119](https://github.com/mark-brannan/languette/pull/119))

### 20261009t071344z
- guard-signed-comments checks the signature's eight hex for shape only, so a subagent may sign with its agent id Undo: compare the eight hex to the payload's session_id[:8] ([#119](https://github.com/mark-brannan/languette/pull/119))

### 20261009t071350z
- guard-signed-comments denies a relative --body-file after a cd in the same command rather than replaying the cd Undo: replay the cd with guard-private-terms' _Replay ([#119](https://github.com/mark-brannan/languette/pull/119))

### 20261009t071358z
- guard-signed-comments passes an empty body (gh refuses an empty comment; an approve with --body "" posts no text) and trailing whitespace on the signature line Undo: drop the body.strip() skip and the rstrip() in check ([#119](https://github.com/mark-brannan/languette/pull/119))

### 20261009t071405z
- guard-signed-comments is silent on a graphql query it cannot read, which is not known to post, as guard-private-terms reads it Undo: deny an unreadable query in bodies() ([#119](https://github.com/mark-brannan/languette/pull/119))

### 20261009t071412z
- README trims 'for one kind of' and 'the other guards' and joins the ask-first bullet so the new guard's line fits the section and line caps Undo: restore the three README lines and raise the caps in docs/budgets.json in a PR of its own ([#119](https://github.com/mark-brannan/languette/pull/119))

### 20261009t071702z
- guard-review-threads denies every gh api graphql call whose query is out of sight (run-time, @file, --input with no heredoc), even a read; a run-time value in another field does not count. Supersedes the narrower rule above Undo: restore the names-a-thread condition on the hidden clause in _resolves ([#118](https://github.com/mark-brannan/languette/pull/118))

### 20261009t072014z
- guard-signed-comments denies an unreadable graphql query only when a body field or an --input payload travels with it; alone it stays silent (supersedes the earlier silent-on-unreadable call) Undo: deny every unreadable graphql query in bodies() ([#119](https://github.com/mark-brannan/languette/pull/119#discussion_r4227666481))

### 20261009t072022z
- guard-signed-comments gates discussion comments too (addDiscussionComment, updateDiscussionComment), past the brief's list Undo: drop addDiscussionComment and updateDiscussionComment from _MUTATION ([#119](https://github.com/mark-brannan/languette/pull/119#discussion_r4227669039))

### 20261009t073153z
- guard-signed-comments checks the signature's eight hex against the payload's session_id[:8] when the payload carries a hex one, shape only otherwise (supersedes the shape-only call): the CI review bot signed its re-review of #119 with this PR's example hex, not its own Undo: go back to shape only: drop the hexid comparison in check() ([#119](https://github.com/mark-brannan/languette/pull/119))

### 20261009t073202z
- guard-signed-comments denies an unreadable graphql query when any field besides query, or an --input payload, travels with it (supersedes the body-field-only call): -f text=... bound to body:$text posted unsigned; a read query with variables and an unreadable query is now denied too Undo: deny only when a body or [body] field or an --input travels with the unreadable query ([#119](https://github.com/mark-brannan/languette/pull/119))

### 20261009t073952z
- README keeps its existing guard-list wording as on main and omits guard-signed-comments' bullet, since even its bare name puts the section over the 232-word cap (supersedes the README-trims call); the reads table keeps its row Undo: raise the 'The guards' section cap to 236 in its own PR, then add the bullet ': unsigned agent comments' ([#119](https://github.com/mark-brannan/languette/pull/119#discussion_r4227758381)) ([#119](https://github.com/mark-brannan/languette/pull/119))

### 20261009t080848z
- guard-review-threads asks, not denies, when GitHub cannot be read or names no such thread, matching guard-git-stacked-base and guard-bypass-ruleset; the design doc is silent on it. Supersedes the deny entry above Undo: return deny() instead of ask() in check()'s GitHub-unreadable branch and its scenario ([#118](https://github.com/mark-brannan/languette/pull/118))

### 20261009t080900z
- guard-review-threads counts any 7 to 40 hex characters as a commit, all digits included (a short sha is all digits about 1 time in 27); the guard checks a record is named, not that it exists. Supersedes the digit-and-letter entry above Undo: restore the two lookaheads in SHA and move the 1234567 row back to the deny outline ([#118](https://github.com/mark-brannan/languette/pull/118))

### 20261009t080904z
- guard-review-threads lets a graphql query that opens with { or query pass whatever run-time values fill it (GraphQL runs no mutation from it without operationName), reads a file a -F field or --input names through gather when gh runs alone, and looks for the mutation only in the query; reads denied over 30 days of transcripts fall from 121 to at most 42 of 2603 graphql calls. Supersedes the deny-every-out-of-sight-query entry above Undo: make every run-time query and every @file or --input file unreadable again in _calls ([#118](https://github.com/mark-brannan/languette/pull/118))

### 20261009t093543z
- guard-bypass-labels' file read uses the existing read kind, extended with a byte cap, a non-blocking open and a regular-file check, not a new kind Undo: add a separate read kind and restore read to a plain open ([#114](https://github.com/mark-brannan/languette/issues/114)) (no PR, branch claude/pickup-1791538208011dbc62-7f6ea6)

### 20261009t093545z
- guard-recursive-delete drops its private physical and roots list for paths.physical and paths.own_roots Undo: restore the private copies, converted to Needs ([#114](https://github.com/mark-brannan/languette/issues/114)) (no PR, branch claude/pickup-1791538208011dbc62-7f6ea6)

### 20261009t191154z
- approved guard names: the Concept and Under the umbrella wording is the agent's, drawn from the README and the rename draft Undo: edit the row ([#130](https://github.com/mark-brannan/languette/pull/130))

### 20261009t192906z
- new-guard-names: CI job, not pre-commit; table read from the PR base, found by its heading anywhere under docs/; a renamed NAME counts as new Undo: drop or edit the new-guard-names job in ci.yml ([#132](https://github.com/mark-brannan/languette/pull/132))

### 20261009t205348z
- require-well-formed's Concept and Under the umbrella wording in docs/approved-guard-names.md is the agent's Undo: edit the row (no PR, branch claude/base-case-guard-names)

### 20261009t210003z
- approved guard names: after ask-first and deny-always, the guard- names sort alphabetically, not grouped by domain Undo: regroup the rows by domain ([#130](https://github.com/mark-brannan/languette/pull/130))

### 20261009t211657z
- README install: planned platform blocks point at the epic #102, not per-rung issues, until those exist Undo: repoint each (planned: …) marker at its own issue ([#102](https://github.com/mark-brannan/languette/issues/102)) (no PR, branch claude/languette-epic-scope-48cff1)

### 20261009t220047z
- run.py: a --guard name no registered guard has is a deny, not a silent pass, so a hook entry left on a renamed guard fails closed Undo: drop the unknown-name check in _respond and its test ([#140](https://github.com/mark-brannan/languette/pull/140))

### 20261009t220935z
- smoke: only the doctor's shell parser row is asserted per environment; the Claude Code row is ✗ in an empty HOME and ignored Undo: assert more rows in test_doctor_names_the_parser_in_use ([#142](https://github.com/mark-brannan/languette/pull/142))

### 20261009t220938z
- smoke: the bashlex and tree-sitter-bash doctor rows are strict xfails, since the doctor does not name a pip parser; no doctor change here Undo: name the pip parser in the doctor's row and drop the two DOCTOR xfail reasons ([#142](https://github.com/mark-brannan/languette/pull/142))

### 20261009t230316z
- smoke.feature: the lexer row checks the deny names awk literally, dropping the (?:awk|lexer) tolerance Undo: make the reader cell match awk or lexer ([#146](https://github.com/mark-brannan/languette/pull/146))

### 20261010t021210z
- doctor PR keeps the smoke suite's direct per-parser require-well-formed call alongside the doctor's parse check row (that call checks which parser read the command, and that echo ok passes silently) Undo: cut the smoke scenario 'require-well-formed denies an unclosed quote and allows echo ok' and assert the parse check row per machine instead ([#151](https://github.com/mark-brannan/languette/pull/151))

### 20261010t043139z
- publish.yml triggers on release published, not tag push Undo: change the on: block ([#154](https://github.com/mark-brannan/languette/pull/154))

### 20261010t044548z
- publish.yml is dispatched on a release tag only, matching the shared release workflow; a release trigger too would race it Undo: add a release: published trigger to the on: block ([#154](https://github.com/mark-brannan/languette/pull/154))

### 20261010t044555z
- both steps in the pypi job (download-artifact, gh-action-pypi-publish) are pinned to commits, since the whole job holds id-token Undo: go back to the v4 and release/v1 refs ([#154](https://github.com/mark-brannan/languette/pull/154))

### 20261010t060850z
- sections.max_words 288 -> 300 applies to all section targets, not the preamble alone Undo: set max_words back to 288 in docs/budgets.json ([#167](https://github.com/mark-brannan/languette/pull/167))

### 20261010t070954z
- The default cwd is scattered outside $HOME as #171 asks; the 83 feature rows that set their own cwd to {HOME}/project explicitly were left as written, so a project under $HOME is still exercised too. Undo: replace {HOME}/project with {CWD} in those rows' cwd column (the three guard features' 350 tests pass that way, run 2026-10-10) ([#172](https://github.com/mark-brannan/languette/pull/172))

### 20261010t080113z
- The order test replays every wired guard in reverse on a fresh document, not only the guards a call ran Undo: reverse run.GUARDS instead ([#179](https://github.com/mark-brannan/languette/pull/179))

### 20261010t080121z
- scan.texts_of takes read= so the document shares its scan memo Undo: copy texts_of into document.py ([#179](https://github.com/mark-brannan/languette/pull/179))

### 20261010t080128z
- tests/test_claim.py's fake guard is check(doc); no two-argument shim in the runner Undo: restore the fake and the shim ([#179](https://github.com/mark-brannan/languette/pull/179))

### 20261013t190358z
- guard-signed-comments is configurable through two settings: signed_comments_opening (the first line's prefix) and signed_comments_signature (a regex the last line matches whole, {session} expanding to the session's eight hex) Undo: drop the two options and keep the constants ([#119](https://github.com/mark-brannan/languette/pull/119))

### 20261013t190402z
- guard-signed-comments is marked experimental in words only: the option title and description, the README and the module docstring; no mechanism Undo: remove those words ([#119](https://github.com/mark-brannan/languette/pull/119))

### 20261013t191418z
- guard-signed-comments listed under code guards in #198's engine table Undo: move its row in #198 ([#198](https://github.com/mark-brannan/languette/issues/198)) (no PR, branch claude/guard-rules-engine-design-517fb2)

### 20261013t192341z
- guard-rules design: PR-shaped facts are a closed fact list grown on a second asker, not a fifth engine Undo: delete the 'Facts a condition may name' section of docs/design/guard-rules.md ([#199](https://github.com/mark-brannan/languette/pull/199#discussion_r4263029258)) ([#199](https://github.com/mark-brannan/languette/pull/199))

### 20261013t192353z
- guard-rules design: a rule only tightens, deny or ask-once, never allow Undo: delete the 'A rule only tightens' sentence in docs/design/guard-rules.md ([#199](https://github.com/mark-brannan/languette/pull/199#discussion_r4263030426)) ([#199](https://github.com/mark-brannan/languette/pull/199))

### 20261013t203618z
- A feature row the awk and shfmt engines make different I/O on is pinned per engine in tests/io_counts.json, not refused Undo: restore the split refusal in tests/pipeline_checks.py and fix #203 first ([#190](https://github.com/mark-brannan/languette/pull/190))

### 20261014t052140z
- Per push, @shfmt_only rows still run on the shfmt rung; only the shfmt engine's copy of the other rows moves to the full sweep Undo: add shfmt_only to _full_sweep_only's drop list in tests/conftest.py ([#206](https://github.com/mark-brannan/languette/issues/206)) (no PR, branch claude/languette-shfmt-orchestration-74a331)

### 20261014t054735z
- tests: @shfmt_only rows still run per push, not only in the full sweep Undo: drop them in _full_sweep_only in tests/conftest.py ([#213](https://github.com/mark-brannan/languette/pull/213))

### 20261014t054748z
- full sweep: a red nightly run is seen through GitHub's failure email only, no issue is opened Undo: an issue-on-failure step in .github/workflows/full-sweep.yml ([#213](https://github.com/mark-brannan/languette/pull/213))

### 20261021t095434z
- scan names ask-first's widened prose set PROSE_PROCESS Undo: rename the constant in scan.py and its three users ([#226](https://github.com/mark-brannan/languette/issues/226)) (no PR, branch refactor/ask-first-scan-bits)

### 20261021t103546z
- guard-scheduled-jobs' shipped rule file holds an empty rule list, so an install decides as it did before the file existed Undo: add a rule to languette/rules/guard-scheduled-jobs.json ([#233](https://github.com/mark-brannan/languette/pull/233))

### 20261021t103548z
- a rule-file rule whose id is a Python default's is a load fault, as guard-secrets treats a shipped rule's id; a file adds, never replaces Undo: let a same-id rule stand beside the default in _load ([#233](https://github.com/mark-brannan/languette/pull/233))

### 20261021t103551z
- feature rows point guard-scheduled-jobs at a test rule file by patching its RULE_FILE in-process; no env var or setting names the file Undo: add a setting naming the rule file ([#233](https://github.com/mark-brannan/languette/pull/233))

### 20261024t050108z
- Pass 5: Refuse text in guard_disks and conditional fragments passed as blanks, not extra codes Undo: git revert the PR ([#242](https://github.com/mark-brannan/languette/pull/242))

### 20261024t051123z
- Normalise ?query, #fragment and trailing slashes in the shared scan.gh_api_path, not per guard; every caller only matches more Undo: revert the gh_api_path change and strip locally in each guard ([#243](https://github.com/mark-brannan/languette/pull/243))

### 20261024t051125z
- guard-duplicate-prs denies a body file the command writes once but not from a heredoc, rather than reading the stale file on disk Undo: drop the not-from-a-heredoc deny branch ([#243](https://github.com/mark-brannan/languette/pull/243))

### 20261024t051128z
- Keep the new duplicate-prs deny text inline; the guard does not use the messages catalog yet Undo: move the text into messages.py ([#243](https://github.com/mark-brannan/languette/pull/243))

### 20261024t051130z
- Leave scan.writes unchanged; count writes the way guard-private-terms already does Undo: extend scan.writes to read past the heredoc word ([#243](https://github.com/mark-brannan/languette/pull/243))

### 20261024t051540z
- guard-git-work-loss prefix uses the existing judged code with the Refuse reason as an indirect blank Undo: revert the commit (no PR, branch messages-pass-6)

### 20261024t051543z
- left the _MALFORMED template and the two inline denies in guard_recursive_delete out of pass 6 Undo: revert the commit (no PR, branch messages-pass-6)

### 20261024t051557z
- Put the new duplicate-prs deny text in messages.py (dup_body_rewritten, dup_body_not_heredoc), replacing the inline call, once #242 moved the guard onto the catalog Undo: inline the two strings again ([#243](https://github.com/mark-brannan/languette/pull/243))

### 20261026t073845z
- cmd_index skips a wrapper option's value scan-wide, in this PR not a follow-up Undo: revert the _WRAP_VALUED hunk of a4f6573 and its rows ([#263](https://github.com/mark-brannan/languette/pull/263))

### 20261026t073848z
- an init script run through sh, bash or dash counts as the init script, in this PR Undo: drop the via key and its stop_of branch ([#263](https://github.com/mark-brannan/languette/pull/263))

### 20261026t073852z
- a pkill literal run hits at three characters held by a name, or sharing all but two of a name's Undo: change the threshold in _may_match ([#263](https://github.com/mark-brannan/languette/pull/263))

### 20261026t100658z
- guard-worktrees checkout-home lets a directory word it can't read (a variable other than HOME, a $( ), a glob) through with a note from the session's own worktree or scratchpad, so one that expands to another session's worktree is a known false allow (3 of 152 measured denials did that), as is one that expands to $HOME or a main checkout (0 of 152) Undo: make the blind branch of _checkout_home deny again (revert the note path) ([#268](https://github.com/mark-brannan/languette/pull/268))

### 20261026t100706z
- guard-worktrees checkout-home counts as the session's own place only a linked worktree its per-session record holds or a path under its scratchpad, never a worktree the shell merely stands in, so a session's first call from a worktree keeps the unresolved-directory deny Undo: let own_place accept the linked worktree the session's cwd stands in ([#268](https://github.com/mark-brannan/languette/pull/268))

### 20261026t103133z
- Corrects 20261026t100658z. guard-worktrees checkout-home lets a directory word it can't read through with a note from the session's own worktree or scratchpad: a variable other than HOME, a glob, or a $( ) anywhere but as a cd's whole quoted word (cd $(...) unquoted, cd "$(pwd)/.." and git -C "$(...)" take the note; cd "$(...)" is read as a bare cd to $HOME and denies). One that expands to another session's worktree, $HOME or a main checkout is a known false allow of unmeasured size. The measurement's 3 of 152 denials into another session's worktree are a separate count: each named that worktree in the command text, and the foreign control denies them. Undo: make the blind branch of _checkout_home deny again (revert the note path) ([#268](https://github.com/mark-brannan/languette/pull/268))

### 20261026t183246z
- A hard reset to origin/<branch> keeps the 'runs on its own' clean-tree check, so a chained cd-then-reset stays denied: the 33 own-upstream resets drop to one rewrite each, not to zero Undo: a follow-up that reads an absolute cd or -C target equal to the payload's toplevel as the same tree ([#267](https://github.com/mark-brannan/languette/pull/267))

### 20261027t192127z
- tests/test_structure.py's known tables are ceilings only, not the two-sided ratchet test_purity.py uses, because four sibling refactor PRs land in an unknown order Undo: add a still-there test once #277, #279, #280 and #282 have merged and the tables are pruned ([#281](https://github.com/mark-brannan/languette/pull/281))

### 20261027t192142z
- the five reuse checks live in one file, tests/test_structure.py, not spread across test_repo.py and test_messages.py Undo: move the functions ([#281](https://github.com/mark-brannan/languette/pull/281))

### 20261027t192915z
- tests/test_structure.py's known tables are two-sided (found == KNOWN), replacing the first push's ceilings after a review thread showed a ceiling admits a swapped copy; the spec PR merges first and each sibling refactor prunes its own entries Undo: drop the equality on the removed side, back to ceilings ([#281](https://github.com/mark-brannan/languette/pull/281))

### 20261027t192927z
- an answer's text counts as said outside messages unless it is a say() call, so a forwarded str(e) or a joined list sits in KNOWN_INLINE_TEXT Undo: exempt Name and Call nodes in _answer_text's caller ([#281](https://github.com/mark-brannan/languette/pull/281))

### 20261027t193429z
- verdict.approve returns (approved, done) with done a 1-tuple or None, telling a spent claim from a deny from keep-going Undo: change the return shape in one function and four callers ([#279](https://github.com/mark-brannan/languette/pull/279))

### 20261027t193432z
- paths.read_rules lives in paths beside read_json Undo: move it into scan and update two callers ([#279](https://github.com/mark-brannan/languette/pull/279))

### 20261027t193435z
- the doctor and install test base class is tests/harness.py FakeHome Undo: rename or move ([#280](https://github.com/mark-brannan/languette/pull/280))

### 20261027t193438z
- tests/test_repo.py keeps its GUARDS literal as the one list independent of run.GUARDS Undo: derive from harness.GUARD_NAMES ([#280](https://github.com/mark-brannan/languette/pull/280))

### 20261027t193442z
- scan.GhArg and GhApi are namedtuples with properties beside the gh_* readers Undo: inline back into the guards ([#284](https://github.com/mark-brannan/languette/pull/284))

### 20261027t193447z
- GhArg.text is None for a flag with no word after it; each guard keeps its own handling Undo: drop the case ([#284](https://github.com/mark-brannan/languette/pull/284))

### 20261027t193452z
- guard-github-issues scans for mutations in every word but GhApi.skipped, which exists for that one caller Undo: scan every word ([#284](https://github.com/mark-brannan/languette/pull/284))

### 20261027t193457z
- guard-bypass-labels reads operands[0], not GhApi.path, keeping its fixed-position verb read Undo: use api.path ([#284](https://github.com/mark-brannan/languette/pull/284))

### 20261027t225901z
- guard-private-terms: a list file found but empty or not in shape warns and is skipped, like a missing one, rather than denying Undo: make empty/malformed deny again in features/guard-private-terms.feature ([#290](https://github.com/mark-brannan/languette/pull/290))

### 20261028t062225z
- languette#301: slow-regex scenario stubs the doctor's clock instead of a threshold option (no PR, branch pr301)

### 20261028t075711z
- doctor: a default entry's version in default:<name>@<version> is a 7-hex sha1 of the default's finds and puts, not a counter, so an edit by hand is told from an outdated copy with no table of past texts Undo: a counter per name in languette/rules/redacted-terms.tsv and a table of past texts ([#305](https://github.com/mark-brannan/languette/pull/305))

### 20261028t075722z
- doctor: a terms file that is a directory is named 'is a directory' by the doctor's own isdir, while World._read keeps raising 'is not a regular file', which guard-bypass-labels' feature pins Undo: drop the isdir in terms_rows and change World._read and that feature together ([#305](https://github.com/mark-brannan/languette/pull/305))

### 20261028t075735z
- doctor: the fixture redacted-terms.tsv holds the default entries as --init-redacted-terms writes them, then the user's lines, so the redacted twin follows with no built-in set; the row counting it says 14 entries and 10 regular expressions Undo: restore the five-line fixture and give the --redact and redacted-twin scenarios a file of their own ([#305](https://github.com/mark-brannan/languette/pull/305))

### 20261028t075750z
- doctor: the trailer line is printed on every run, '0 problems; exit 0' included; --restore-redacted-terms with nothing to change says so and exits 0 without asking, and a no leaves the file and exits 0 Undo: print the trailer only when a ✗ is there; exit 1 on a no ([#305](https://github.com/mark-brannan/languette/pull/305))

### 20261030t074251z
- Subcommand program descriptions use a two-word key in sw.PROGRAMS (git push, gh api), valued only Undo: rename the keys ([#310](https://github.com/mark-brannan/languette/pull/310))

### 20261030t074302z
- Valued tables only one guard reads stay with it (chezmoi, git worktree add, git commit, gh pr create) Undo: move them in a follow-up ([#310](https://github.com/mark-brannan/languette/pull/310))

### 20261030t074317z
- docs/design/guard-rules.md untouched: stage 1 has not fully landed Undo: edit Path there ([#310](https://github.com/mark-brannan/languette/pull/310))

### 20261030t074338z
- Names cd_present, operands, VAR_REF in scan Undo: rename ([#310](https://github.com/mark-brannan/languette/pull/310))

### 20261030t075616z
- own places fall back to /tmp alone when the host names no scratch or worktree root ([#311](https://github.com/mark-brannan/languette/pull/311))

### 20261030t075630z
- a host-named own root that is empty, /, HOME or an ancestor of HOME, as written or as the filesystem has it, is dropped; a base's physical form is trusted only as an alias of that base; /tmp is exempt from the ancestor test ([#311](https://github.com/mark-brannan/languette/pull/311))

### 20261030t075641z
- a session in a host worktree owns the whole project .claude/worktrees directory; CLAUDE_PROJECT_DIR names the project whose worktree directory counts, so the old home-level worktrees directory no longer counts unless the project is HOME ([#311](https://github.com/mark-brannan/languette/pull/311))

### 20261030t083010z
- bypass-ruleset watches main and master only when no remote HEAD ref exists Undo: put FALLBACK back into the list in _judge ([#313](https://github.com/mark-brannan/languette/pull/313))

### 20261030t083026z
- reset --hard accepts any remote/branch, verified by _own_upstream Undo: pin the remote to origin in _upstream_target ([#313](https://github.com/mark-brannan/languette/pull/313))

### 20261030t083040z
- work-loss push reads every remote's HEAD ref Undo: parse the remote in _push and pass it to default_branches ([#313](https://github.com/mark-brannan/languette/pull/313))

### 20261030t083053z
- default-branch reader lives in new languette/refs.py Undo: move default_branches into paths.py ([#313](https://github.com/mark-brannan/languette/pull/313))

### 20261030t084605z
- Shipped rule sets are RULE_SET dicts shaped as JSON in languette/rules/<guard>.py, Python data for now Undo: move each RULE_SET into a .json file and json.load it ([#314](https://github.com/mark-brannan/languette/pull/314))

### 20261030t084706z
- deny-always fails closed when the cwd is not a directory, as ask-first does Undo: return no finding when it cannot look ([#314](https://github.com/mark-brannan/languette/pull/314))

### 20261030t084732z
- Internal names: languette/engine.py, engine.Guard, messages sudo_root and rules_cannot_look Undo: rename ([#314](https://github.com/mark-brannan/languette/pull/314))

### 20261030t084748z
- guard-rules.md: stage 2 leaves Path there; the match bullet notes a word held to where it runs Undo: revert the hunk ([#314](https://github.com/mark-brannan/languette/pull/314))

### 20261030t084820z
- A rule's match is a list of entries, any of which selects, as ask-first writes it; the design sketch's any-object is left standing beside it Undo: accept an any-object in engine.load ([#314](https://github.com/mark-brannan/languette/pull/314))

### 20261031t002255z
- at: "command" keeps its meaning past an unknown first word; the bypass the review found is closed by growing _RUNS_A_COMMAND with the twelve command-running programs it named, not by failing closed on every unknown program Undo: in _placed_index, scan later words when the first is not a known data-taking program, with a passes list ([#314](https://github.com/mark-brannan/languette/pull/314#discussion_r4421978587)) ([#314](https://github.com/mark-brannan/languette/pull/314))

### 20261102t074404z
- The plugin's SessionStart hook writes the default redacted terms file, not the guard on first public post. Undo: drop the SessionStart entry and the terms-init Act ([#338](https://github.com/mark-brannan/languette/pull/338))

### 20261102t075737z
- The hook line in docs/decisions.md is a pencil call under the maintainer 2026-10-30 line, not a dated maintainer line; that line links the maintainer comment r4421665440 on #308 instead of a #301 comment Undo: reword the line and revert the link ([#334](https://github.com/mark-brannan/languette/pull/334#discussion_r4439905544)) ([#334](https://github.com/mark-brannan/languette/pull/334))

### 20261102t171723z
- terms-init looks for the file before importing doctor; write_initial(kind, env) takes one environment Undo: revert b74c1f8 ([#338](https://github.com/mark-brannan/languette/pull/338))

### 20261102t173402z
- guard-bypass-ruleset's and guard-cross-session-send's walks and handlers live in languette/pushes.py and languette/untrusted_reads.py, named for what each walk finds Undo: rename the two modules ([#348](https://github.com/mark-brannan/languette/pull/348))

### 20261102t173423z
- Registry names for the two guards: tests ruleset-pushes, send-elsewhere, session-record; handlers branch-rules, send-door, session-keep; rule ids default-branch, send, record Undo: rename the registry keys and rule ids ([#348](https://github.com/mark-brannan/languette/pull/348))

### 20261102t173443z
- guard-cross-session-send's state events go through a second rule whose test reads the event, since the engine does not read on yet Undo: move the session-record test and session-keep handler under on once the engine reads it ([#348](https://github.com/mark-brannan/languette/pull/348))

### 20261102t173512z
- tests/test_vcsh_needs.py drives guard-bypass-ruleset as run.py builds it Undo: build engine.Guard in the test ([#348](https://github.com/mark-brannan/languette/pull/348))

### 20261102t175830z
- on keys are limited to the events that carry no decision; PreToolUse stays the rules' event Undo: allow PreToolUse as an on key ([#349](https://github.com/mark-brannan/languette/pull/349))

### 20261102t175848z
- an event on names runs its handler only, never the rules; the handler is given an empty found Undo: run the rules after the on handler ([#349](https://github.com/mark-brannan/languette/pull/349))

### 20261102t175901z
- STATE_EVENTS moves from run.py to engine.py; run.py reads it from there Undo: move STATE_EVENTS back to run.py ([#349](https://github.com/mark-brannan/languette/pull/349))

### 20261102t175917z
- run.py wiring stays hand-written, not derived from on: tool patterns differ per guard and event Undo: derive run.py wiring from on ([#349](https://github.com/mark-brannan/languette/pull/349))

### 20261102t175931z
- guard-cross-session-send's on names the four events run.py wires it to, not UserPromptSubmit Undo: add UserPromptSubmit to its on ([#349](https://github.com/mark-brannan/languette/pull/349))

### 20261102t175946z
- names: modules issue_writes.py, opened_prs.py; tests issue-writes, pr-opens; handlers issue-door, door-open, door-spend, issue-timelines; rule ids issue-write, second-pr Undo: rename ([#349](https://github.com/mark-brannan/languette/pull/349))

### 20261102t180000z
- test_purity KNOWN entry for the door Needs re-keyed to issue_writes.py, the same two entries Undo: drop the entry ([#349](https://github.com/mark-brannan/languette/pull/349))

### 20261102t180011z
- design doc left unedited; its stage-3 line still reads true Undo: edit the stage-3 line ([#349](https://github.com/mark-brannan/languette/pull/349))

### 20261102t185711z
- Option tables stay in each guard as rule data; only the getopt walk lives in scan, and scan's PROGRAMS is not folded in Undo: revert 5eca6db ([#333](https://github.com/mark-brannan/languette/pull/333#discussion_r4446470798)) ([#333](https://github.com/mark-brannan/languette/pull/333))

### 20261103t193128z
- guard-private-terms' SessionStart write moves onto on as the terms-init handler, rather than loosening the test that every state event run.py wires a rule-set guard to is one its on names Undo: loosen tests/test_repo.py's on-consistency test to allow a wired state event with no on entry ([#349](https://github.com/mark-brannan/languette/pull/349))

### 20261105t194119z
- languette uninstall asks [y/N] as doctor --restore-redacted-terms does; no flag ([#355](https://github.com/mark-brannan/languette/pull/355))

### 20261105t194148z
- uninstall removes the plugin with --keep-data and the marketplace with --scope user only ([#355](https://github.com/mark-brannan/languette/pull/355))

### 20261105t194202z
- the devcontainer feature has no options and installs its pinned release, bumped by release-please extra-files ([#355](https://github.com/mark-brannan/languette/pull/355))

### 20261105t194224z
- the devcontainer feature wires Claude Code at postCreateCommand, not at build time ([#355](https://github.com/mark-brannan/languette/pull/355))

### 20261105t194408z
- languette uninstall asks [y/N] as doctor --restore-redacted-terms does; no flag ([#355](https://github.com/mark-brannan/languette/pull/355))

### 20261105t194435z
- the devcontainer feature has no options and installs its pinned release, bumped by release-please extra-files ([#355](https://github.com/mark-brannan/languette/pull/355))

### 20261105t194450z
- the devcontainer feature wires Claude Code at postCreateCommand, not at build time ([#355](https://github.com/mark-brannan/languette/pull/355))

### 20261105t194502z
- the devcontainer feature dependsOn the node and claude-code features, so the README block is one line ([#355](https://github.com/mark-brannan/languette/pull/355))

### 20261105t194655z
- uninstall removes the marketplace with --scope user, the scope install added it at ([#355](https://github.com/mark-brannan/languette/pull/355))

### 20261105t205734z
- names: languette/worktree_reaches.py, test worktree-reaches, handler own-places, rule id reach ([#356](https://github.com/mark-brannan/languette/pull/356))

### 20261105t205753z
- the guard name is threaded as the handler's guard argument, not a module constant ([#356](https://github.com/mark-brannan/languette/pull/356))

### 20261105t205809z
- guard-rules.md Path there renumbers the repo tier from 4 to 3 ([#356](https://github.com/mark-brannan/languette/pull/356))

### 20261105t214417z
- GitLab protected branch takes a merge request when no role below Administrator may push; user, group, deploy key or custom-role push entries are the bypass GitLab protected_branches 404 with message exactly 404 Not found is unprotected; other 404 asks glab mr create -i N read as closing #N GitLab -R without a URL is on GITLAB_HOST, else gitlab.com stacked-base git push deletion judged on the cwd remote's forge, GitHub when unknown cross-session-send glab issue/mr verbs read unless listed writes; mr checkout is a read private-terms glab mr merge -d is a switch, not a description ([#357](https://github.com/mark-brannan/languette/pull/357))

### 20261105t224945z
- A label two guards ask for spends the larger run count, not the sum Undo: sum the runs per label ([#358](https://github.com/mark-brannan/languette/pull/358))

### 20261105t225032z
- An ask finding that meets another guard's permission prompt is still spent before the prompt; a declined prompt gives the click back through the transcript Undo: deny an ask finding that meets another guard's permission prompt ([#358](https://github.com/mark-brannan/languette/pull/358))

### 20261105t225052z
- In the one spend step the approvals go before the issue door Undo: take the door before the approvals ([#358](https://github.com/mark-brannan/languette/pull/358))

### 20261105t225107z
- A spend finding is recorded in the decision record as decision none; the record format is unchanged Undo: record spend findings as decision ask ([#358](https://github.com/mark-brannan/languette/pull/358))

### 20261105t225122z
- The runner's spend denies open with languette:, so the transcript reads a later failure as a call that never ran Undo: prefix each spend deny with the asking guard's name ([#358](https://github.com/mark-brannan/languette/pull/358))

### 20261106t125452z
- guard-review-threads, guard-signed-comments and prose-budget-commit each move as one rule: splitting would let rule order decide between verdicts the code orders. Undo: split a guard's rule per switch ([#366](https://github.com/mark-brannan/languette/pull/366))

### 20261106t125511z
- The moved walks' tests are thread-resolves, comment-posts and prose-commits; their handlers thread-replies, signatures and prose-budget. Undo: rename in primitives.py and the rule sets ([#366](https://github.com/mark-brannan/languette/pull/366))

### 20261106t125521z
- prose-budget-commit reads the commit before it looks for the engine, so a Bash call with no commit asks no which or executable Need. Undo: look up the engine in the test's place, before the walk ([#366](https://github.com/mark-brannan/languette/pull/366))

### 20261106t125532z
- prose-budget-commit's rule says action deny while its handler only warns, as tree-state's asks and own-places gives context. Undo: give the engine a warn action ([#366](https://github.com/mark-brannan/languette/pull/366))

### 20261110t092520z
- No scenario runs guard-worktrees' own route before guard-git-work-loss; the no-record rows pin the default install Undo: add a cross-guard scenario ([#364](https://github.com/mark-brannan/languette/pull/364#discussion_r4523153053)) ([#364](https://github.com/mark-brannan/languette/pull/364))

### 20261110t094304z
- Vulnerability disclosure policy as written on the card: private report, 7-day acknowledgement, 30-day fix or plan, public at fix release or 90 days, latest release only (no PR, branch main)

### 20261110t094319z
- Clean-machine proof runs weekly and on dispatch, not per push, on both OS legs; undo: delete the workflow (no PR, branch claude/clean-machine)

### 20261110t094322z
- By-hand wrapper section renamed 'If you cannot run the installer' and moved under Install as a subsection; undo: revert the README hunk (no PR, branch claude/clean-machine)

### 20261110t095533z
- languette config and the doctor stay two commands (D2) Undo: fold config into a doctor flag ([#371](https://github.com/mark-brannan/languette/pull/371))

### 20261110t095540z
- --unset writes the manifest default, since Claude Code keeps no unset Undo: drop --unset until the host offers one ([#371](https://github.com/mark-brannan/languette/pull/371))

### 20261110t095550z
- scan.py splits into ten modules, not eight: lexicon (command vocabulary) and texts stand alone, heredoc helpers join quoting, seg_cmd/word/word_live join Scan, so imports run one way Undo: merge modules ([#372](https://github.com/mark-brannan/languette/pull/372))

### 20261110t095558z
- The split modules are flat beside scan.py, not a scan/ package, so the purity walk that follows imports by file is unchanged Undo: move them into a scan/ package and teach the purity walk packages ([#372](https://github.com/mark-brannan/languette/pull/372))

### 20261110t095603z
- Split module names: quoting, lexicon, ladder, lexer, cd_tracking, forges, git_calls, texts, stops, command_rules Undo: rename ([#372](https://github.com/mark-brannan/languette/pull/372))

### 20261110t095608z
- Tests stand in for a re-exported scan name through tests/harness.py stand_in, which sets every languette module holding it, rather than changing importers Undo: revert stand_in; point document, record and secrets at the owning modules ([#372](https://github.com/mark-brannan/languette/pull/372))

### 20261110t095624z
- the fix the doctor offers for an option its guard refuses is that option's default Undo: drop doctor.fix and --fix ([#371](https://github.com/mark-brannan/languette/pull/371))

### 20261110t095634z
- terms-file options keep their own rows, not repeated under configs Undo: drop the skip in doctor.refused_options ([#371](https://github.com/mark-brannan/languette/pull/371))

### 20261110t103051z
- guard-worktrees: words before git still supply -C, so env -C /x git checkout main is judged from /x guard-worktrees: yadm and vcsh look for checkout or switch anywhere after their command word, so yadm commit -m checkout still denies, as on main Undo: revert the PR's yadm/vcsh fallback once scan reads their own options ([#374](https://github.com/mark-brannan/languette/pull/374))

### 20261110t171610z
- README section 'Not a sandbox' sits after 'The promise' It links Claude Code's sandboxing docs, not the blog post that prompted it Its last row calls #384 open, not planned The doctor idea is filed apart as #385, unscoped Undo: edit README.md on the PR branch ([#386](https://github.com/mark-brannan/languette/pull/386))

### 20261110t215750z
- The sandbox section says 'commands', the README's opening word, where the reviewer suggested 'calls' Undo: swap one word in README.md ([#386](https://github.com/mark-brannan/languette/pull/386#discussion_r4528114873)) ([#386](https://github.com/mark-brannan/languette/pull/386))

### 20261110t215801z
- The four-row table and the 'sandbox first' advice are cut from the sandbox section, on the ask for high-level ideas only Undo: restore the table from e73aad8 ([#386](https://github.com/mark-brannan/languette/pull/386))

### 20261110t231441z
- SECURITY.md: a guard miss and a fail-open are an issue by default, private if the reporter thinks it is worse Undo: restore the ambiguous section from a5048d0 ([#391](https://github.com/mark-brannan/languette/pull/391))

### 20261110t231454z
- SECURITY.md: languette running part of a command it only reads is listed as a vulnerability Undo: delete the line ([#391](https://github.com/mark-brannan/languette/pull/391))

### 20261110t231508z
- SECURITY.md: opens with what languette guards against and a link to Not a sandbox Undo: delete the opening ([#391](https://github.com/mark-brannan/languette/pull/391))

### 20261112t045935z
- Option name signed_comments_mcp, a string: deny (default; also unset or unknown), ask, allow Undo: rename or reshape the option before release ([#367](https://github.com/mark-brannan/languette/issues/367)) (no PR, branch claude/mcp-comment-setting-367)

### 20261112t045937z
- Under ask and allow the body is still judged against opening and signature; a bad body denies Undo: skip the body check under allow ([#367](https://github.com/mark-brannan/languette/issues/367)) (no PR, branch claude/mcp-comment-setting-367)

### 20261112t050002z
- Who is told takes four values, adding 'the user' to #87's nobody/agent/both, so ask's default (the user) has a row Undo: drop the 'the user' row from the table ([#87](https://github.com/mark-brannan/languette/issues/87)) (no PR, branch claude/who-is-told-87-84)

### 20261112t050005z
- The warn example uses a placeholder guard name, not a real guard's message Undo: swap in a real guard's message ([#87](https://github.com/mark-brannan/languette/issues/87)) (no PR, branch claude/who-is-told-87-84)

### 20261112t052300z
- Two calls racing for one yes: the spend waits 0.2 s past the transcript write timer, reads the transcripts again, and the earlier call by timestamp wins; nothing languette wrote is read Undo: drop SETTLE and the second read ([#410](https://github.com/mark-brannan/languette/pull/410))

### 20261112t052314z
- Replay a past call through every guard on for its tool, read-only facts only, acts dropped Undo: replay with a named list of approval guards ([#410](https://github.com/mark-brannan/languette/pull/410))

### 20261112t052322z
- Model guard-github-issues' door in the replay from human-turn entries (origin.kind human) Undo: model the door as always shut in the replay ([#410](https://github.com/mark-brannan/languette/pull/410))

### 20261112t052330z
- A past call with no result yet counts as spent Undo: count only calls with a result ([#410](https://github.com/mark-brannan/languette/pull/410))

### 20261112t052345z
- Rewrite the already-spent scenarios to show the earlier run in the transcript Undo: restore the seeded-ledger step ([#410](https://github.com/mark-brannan/languette/pull/410))

### 20261112t060555z
- the unattended deny says once, after every guard's ask, that the user makes the call themselves Undo: move the sentence into unattended_ask ([#164](https://github.com/mark-brannan/languette/issues/164)) ([#413](https://github.com/mark-brannan/languette/pull/413))

### 20261112t062957z
- ask-first and deny-always user lists live at $XDG_CONFIG_HOME/languette/ask-first.json and deny-always.json, the repo files' names Undo: rename the user file in paths.user_config callers (listed_runs.USER, deny_always RULE_SET user) ([#414](https://github.com/mark-brannan/languette/pull/414))

### 20261112t063006z
- the exemption key on an ask-first match entry is 'except', a non-empty list of whole words; deny-always refuses it Undo: rename the key in command_rules ASK_MATCH_KEYS and its check ([#414](https://github.com/mark-brannan/languette/pull/414))

### 20261112t063035z
- labels stay unique within a file; where the user's list and the repo's both give one label, as #407 lets them with a warning, the guard wants one yes per run at the widest run count of the entries hit, the way it counts two match entries of one command Undo: sum the runs per shared label in listed_runs.approval instead of max ([#414](https://github.com/mark-brannan/languette/pull/414))

### 20261112t063047z
- the doctor's fix for a shared label or a broken user list is a printed line naming the edit, not a write Undo: add a --fix path in doctor that rewrites the label or moves the file aside on a yes ([#414](https://github.com/mark-brannan/languette/pull/414))

### 20261112t063054z
- a script in the user's ask-first list matches the word as written, not resolved against a project root Undo: pass an at root for the user's list in listed_runs.approval ([#414](https://github.com/mark-brannan/languette/pull/414))

### 20261112t063104z
- deny-always reads the user's rules before the repo's; a repo rule may reuse a user rule's id, each denial naming its file Undo: swap the user and repo blocks in engine.Guard._judge ([#414](https://github.com/mark-brannan/languette/pull/414))

### 20261112t071548z
- Report only: the doctor reads Claude Code's sandbox and Read deny settings and never writes another tool's settings Undo: revert the line in doctor.py ([#385](https://github.com/mark-brannan/languette/issues/385)) (no PR, branch claude/doctor-layers-385)

### 20261112t071550z
- Reach: Claude Code's sandbox and Read deny rules only; container egress and secrets brokers are out Undo: revert the line in doctor.py ([#385](https://github.com/mark-brannan/languette/issues/385)) (no PR, branch claude/doctor-layers-385)

### 20261112t071553z
- Wording: a row says a setting is on or off, never that the machine is safe; a setting no file sets reads unknown, with Claude Code's default beside it Undo: revert the line in doctor.py ([#385](https://github.com/mark-brannan/languette/issues/385)) (no PR, branch claude/doctor-layers-385)

### 20261112t071555z
- General availability is Claude Code only Undo: revert the line in doctor.py ([#385](https://github.com/mark-brannan/languette/issues/385)) (no PR, branch claude/doctor-layers-385)

### 20261112t071558z
- Neither new row is ever a failure: off and unknown are a warning, so the exit code stays the guards' alone Undo: revert the line in doctor.py ([#385](https://github.com/mark-brannan/languette/issues/385)) (no PR, branch claude/doctor-layers-385)

### 20261112t071600z
- The read deny row checks two sample paths, .env in the working directory and a key under ~/.ssh, and is labelled read deny rather than secrets Undo: revert the line in doctor.py ([#385](https://github.com/mark-brannan/languette/issues/385)) (no PR, branch claude/doctor-layers-385)

### 20261112t071603z
- A sandbox on with failIfUnavailable off or unset is a warning, as is allowUnsandboxedCommands on or unset Undo: revert the line in doctor.py ([#385](https://github.com/mark-brannan/languette/issues/385)) (no PR, branch claude/doctor-layers-385)

### 20261112t071606z
- Only managed-settings.json is read of the managed tier; managed-settings.d, MDM and server-managed settings are why an unset key reads unknown Undo: revert the line in doctor.py ([#385](https://github.com/mark-brannan/languette/issues/385)) (no PR, branch claude/doctor-layers-385)

### 20261112t073518z
- Where the four post readers disagreed, the strictest reading stands: a live heredoc, stdin not on the gh's segment, a value with any run-time part, and a body file not written straight from one heredoc by cat or tee are unread Undo: revert languette/bodies.py's stricter branches ([#375](https://github.com/mark-brannan/languette/issues/375)) ([#417](https://github.com/mark-brannan/languette/pull/417))

### 20261112t073537z
- A leading ~ in a body path is the home directory in every unquoted spelling (--body-file=~/b.md, -F~/b.md, @~/b.md), as guard-private-terms' feature reads it Undo: pass tilde=False for the --x= and glued forms in forges.flag_words ([#417](https://github.com/mark-brannan/languette/pull/417))

### 20261112t073545z
- A graphql query field with a $NAME inside is read for its shape in guard-signed-comments, as on main, rather than as built at run time Undo: drop the query special case in comment_posts._Read.api ([#417](https://github.com/mark-brannan/languette/pull/417))

### 20261112t081349z
- doctor sandbox row: a ! line per setting Claude Code lists as loosening its sandbox, autoAllowBashIfSandboxed left out (prompt, not confinement); read deny row carries a bare line on what a Read deny stops Undo: drop _loosened and READ_REACH in languette/doctor.py ([#416](https://github.com/mark-brannan/languette/pull/416))

### 20261112t081857z
- doctor sandbox row names unread sources (managed-settings.d, MDM, server-managed, --settings) beneath an on/off row, a ! when a drop-in exists; drop-ins are not merged Undo: drop _unread in languette/doctor.py ([#416](https://github.com/mark-brannan/languette/pull/416))

### 20261112t082807z
- The verdict and approvals design sits in its own doc, docs/design/verdict.md, budgeted at 90 lines Undo: fold verdict.md back into guard-pipeline.md and raise its cap ([#409](https://github.com/mark-brannan/languette/pull/409))

### 20261117t001915z
- the option that turns a guard's ask into a deny is named asks, with values prompt and deny; an unknown value denies Undo: rename in plugin.json, verdict.ASKS and the features before release ([#422](https://github.com/mark-brannan/languette/pull/422))

### 20261117t001934z
- seven new I/O pins added by hand from the failing assertions, not by the full regenerate run Undo: run LANGUETTE_PIN_IO=update pytest --full -n 0 tests/test_features.py ([#422](https://github.com/mark-brannan/languette/pull/422))

### 20261117t094327z
- Only the first unclosed heredoc opener holds the rest of the text as its body, a later one holds nothing; the walk goes on (replaces: the walk ends at the first unclosed opener) Undo: Restore the early return after an unclosed opener in quoting._heredocs ([#430](https://github.com/mark-brannan/languette/pull/430))

### 20261117t094347z
- The 1,492 guard-signed-comments denies and the 175 guard-disks rows were not re-derived after review; the doc narrows each to what a minimal command shows Undo: Recount over the private corpus and restore the figures ([#431](https://github.com/mark-brannan/languette/pull/431))

### 20261117t095624z
- An unclosed heredoc ends the heredoc walk: nothing below it is stripped, at the cost of a false deny on prose below a delimiter the parser reads short Undo: let the heredoc walk go on past an unclosed opener, the first one holding the rest (commit 907b7ae) ([#430](https://github.com/mark-brannan/languette/pull/430#issuecomment-6944701748)) ([#430](https://github.com/mark-brannan/languette/pull/430))

### 20261117t220830z
- replay asks sorted into #433's three situations from per-guard counts and example reasons, shown as ranges Undo: recount per site from the private corpus ([#436](https://github.com/mark-brannan/languette/pull/436))

### 20261118t053704z
- CI's macOS leg runs the suite on the runner's own /usr/bin/python3, not a setup-python 3.9 Undo: set the macOS leg back to setup-python with python-version 3.9 ([#437](https://github.com/mark-brannan/languette/pull/437))

### 20261118t061709z
- No 3.10 CI leg: 3.10 takes the same sre_parse branch the macOS 3.9 leg runs Undo: add 3.10 to the ubuntu python list ([#437](https://github.com/mark-brannan/languette/pull/437#discussion_r4609692470)) ([#437](https://github.com/mark-brannan/languette/pull/437))

### 20261207t065307z
- README section for the public import sits under Install, after languette scan match_rule's missing can't-tell named as the importer's to cover in docstring and design doc decisions line marks the AGPL question for importers as open README wording fitted to the 40-word change cap ([#447](https://github.com/mark-brannan/languette/pull/447))

### 20261211t180325z
- guard-infra binds its approvals to the command too, not only ask-first; bypass-hooks and the issue door stay unbound an ask shows the command when any of its questions holds it whole as a code span a command quote withholds is bound to its raw text io_counts rows for the new scenarios set from the pin check's measured counts, not a whole update run Undo: see the PR body's Pencil list for each undo ([#455](https://github.com/mark-brannan/languette/pull/455))

### 20261212t135737z
- tests/io_counts.json left untouched: no pin moves (in-process scenarios name no guard; the new row is @hook, unpinned); suite green against existing pins Undo: regenerate with LANGUETTE_PIN_IO=update and commit ([#462](https://github.com/mark-brannan/languette/pull/462))

### 20261212t135745z
- new scenario placed in features/wiring.feature, not guard-recursive-delete.feature: it is about the runner's wiring Undo: move the scenario ([#462](https://github.com/mark-brannan/languette/pull/462))

### 20261213t062551z
- research table file named docs/research/guard-default-numbers.md Undo: rename the file ([#465](https://github.com/mark-brannan/languette/pull/465))

### 20261213t062608z
- post the #426 table as a new comment linking the PR, not an edit of the earlier comment Undo: delete the comment, edit the earlier one ([#465](https://github.com/mark-brannan/languette/pull/465))

### 20261213t232142z
- guard-review-threads strips only a signature the signed_comments_signature setting names; no built-in default shape Undo: fall back to the documented example signature when the setting is empty ([#466](https://github.com/mark-brannan/languette/pull/466))

### 20261223t075509z
- an approval's shown command is compared exactly, inner blanks included Undo: revert the clause of be2429c ([#455](https://github.com/mark-brannan/languette/pull/455))

### 20261223t075518z
- a command whose secret cannot be masked takes no approval Undo: revert the clause of be2429c ([#455](https://github.com/mark-brannan/languette/pull/455))

### 20261223t075528z
- a run spends first the yes whose ask showed the fewest code spans Undo: revert the clause of be2429c ([#455](https://github.com/mark-brannan/languette/pull/455))

### 20261225t013238z
- the refused unclosed-quote command goes in the ladder test's expected list, not in a new exclusion rule ([#488](https://github.com/mark-brannan/languette/pull/488))

### 20261225t015010z
- doctor: a plugin at the command's version is a green version row, still said to be unchecked against the latest release Undo: return WARN in version_row ([#489](https://github.com/mark-brannan/languette/pull/489))

### 20261225t015021z
- doctor: the command's version is read from the tree it runs from, else from the installed package Undo: drop tree_version from command_version ([#489](https://github.com/mark-brannan/languette/pull/489))

### 20261225t015034z
- doctor: a plugin at a commit is compared by the release its own tree names Undo: drop the commit case in version_row ([#489](https://github.com/mark-brannan/languette/pull/489))

### 20261225t015503z
- a guard's own on/off switch is not spelled out in its denies: the guard's name is the switch's name Undo: add it in verdict.named ([#490](https://github.com/mark-brannan/languette/pull/490))

### 20261225t015525z
- require-well-formed and deny-always denies recorded bare stay unrecognised as never having run, as on main Undo: add both names to _REFUSED in languette/world.py ([#490](https://github.com/mark-brannan/languette/pull/490))

### 20261225t023023z
- guard-git-stacked-base's open-PR lookup keeps a 20 second bound, now the runner's own, not the runner's former 25 Undo: set PR_LIST_TIMEOUT in languette/world.py, and the figure in sb_unreadable ([#491](https://github.com/mark-brannan/languette/pull/491))

### 20261225t023031z
- a PR lookup that times out is killed at once, where GNU timeout first sent SIGTERM Undo: send SIGTERM first in World._program ([#491](https://github.com/mark-brannan/languette/pull/491))

### 20261225t033605z
- a bad review_thread_gh_wrappers entry denies only a call that resolves a review thread, where a bad signed_comments_signature denies every graphql call the guard reads Undo: move the check above _resolves in languette/thread_resolves.py ([#456](https://github.com/mark-brannan/languette/pull/456))

### 20261226t191416z
- The doctor marks a malformed allow list whose guard is off as a warning, not a failure The configs row stays a failure when .languette/ cannot be read and an allow list is also refused Undo: revert languette#503 ([#503](https://github.com/mark-brannan/languette/pull/503))

### 20261226t194642z
- In a repository the same command just made, git add -A <paths>, git add :/ and the other spellings of blanket staging pass too; an option the guard does not know stays denied Undo: revert languette#504 ([#504](https://github.com/mark-brannan/languette/pull/504))

### 20261226t201932z
- The doctor marks a malformed allow list whose guard is off as a warning, not a failure The configs row stays a failure when .languette/ cannot be read and an allow list is also refused Undo: revert languette#503 ([#503](https://github.com/mark-brannan/languette/pull/503))

### 20261227t191917z
- With an unreadable review_thread_gh_wrappers entry, a resolve through plain gh is judged as ever and also gets the note naming the entry Undo: move the note into the login == "" branch in languette/thread_resolves.py ([#456](https://github.com/mark-brannan/languette/pull/456))

### 20261227t192827z
- an unknown program's quoted text piped into fish, python3 or a process substitution passes Undo: count fish, python3 and tee >(sh) as shells in _runs_quoted ([#469](https://github.com/mark-brannan/languette/pull/469))

### 20261227t213539z
- hooks.json: with record_decisions on, a call no enabled guard reads still starts python for the record only, and can deny nothing Undo: drop the RECORD_DECISIONS test from the three new hooks.json entries ([#512](https://github.com/mark-brannan/languette/pull/512))

### 20261227t215626z
- hooks.json: with python3 or run.py missing, a call no enabled guard reads passes rather than denies Undo: revert PR 512 ([#512](https://github.com/mark-brannan/languette/pull/512))

### 20261229t011223z
- In dontAsk a subagent gets the dontAsk words, not the subagent's One shared no-one-can-be-asked sentence for the four approval guards The stash-pop deny names a detached worktree for testing without the changes Undo: revert languette#519 ([#519](https://github.com/mark-brannan/languette/pull/519))

### 20261230t062221z
- guard-bypass-hooks stops denying git commit -uno and -S<keyid>, whose attached value it misread as -n Undo: revert the PR ([#527](https://github.com/mark-brannan/languette/pull/527))
