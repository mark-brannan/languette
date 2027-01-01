# Decisions

Decisions that settle languette's public interface. The README says what the
interface is; this file says what was decided and why, one line each. Every
line is the maintainer's (@mark-brannan) unless it says otherwise.

## Not sure means pass: 2026-11-17 and 2026-12-26

- 2026-11-17: "Asking is not correct, it is a razor, it is a forcing function:
  either it was needed and should have been automatic or it was not needed and
  should have been rejected."
- 2026-12-26: "denying everything like that when you are not sure is the
  anti-pattern...I'd rather you fail open some of the time and be sure it isn't
  going to negatively impact my workflow"
- 2026-12-26, asked whether a command too big to read (over 64 KB, or very
  deeply nested) should pass with a note or be denied: "deny with a note"
  ([#498](https://github.com/mark-brannan/languette/pull/498))
- 2026-12-27: "Unparseable commands should get blocked. These are obvious and
  helpful things to block. It's helpful, NOT because we assume the AI is
  malicious, but because we assume the AI is clumsy and fallible (at least some
  of the time)." ([#505](https://github.com/mark-brannan/languette/pull/505))
  The agent's reading: that covers a command only `shfmt` refuses, which #498
  had let pass; a parser that times out is still not a reason to deny.
- 2026-12-27, on whom the guards are for: "Burns is just malicious; he likes
  evil for evil." "Simpson is clumsy, selfish, misguided, often lazy or
  problematic...but fundamentally we trust that he is good natured (or, sorta
  kinda)." "we trust Simpson *cautiously* but we still do trust (to a degree)."
  "Flanders is the good actor. He is implicitly trusted. He's also a caricature
  and not a real person!"
- 2026-12-27, on commands made to get past a guard: "we don't try to do deep
  detection (at a high cost) of things that look malicious. It's hard to detect
  a malicious command, so the detection is what we are not chasing here; we're
  assuming good intent and not chasing the zero trust principle."
  ([#506](https://github.com/mark-brannan/languette/pull/506#discussion_r5065887127))
- Why (the agent's reading, not a quote): in the week to 2026-12-26, on one
  machine, languette raised 59 prompts. None was declined, and sessions waited
  about 112 hours on them, nights included.
- The agent's reading: this replaces README's "The promise" (committed 2026-10-03),
  where a guard that can't tell denies. Its text changes with the guards.

## When a guard crashes: 2026-12-27

- Asked whether a crashing guard should let the command run, with a
  note, rather than deny: "Pass with a note"
  ([#507](https://github.com/mark-brannan/languette/pull/507)). The agent's
  reading: that covers a guard that raises while judging. A languette that can't
  start (no `python3`, `run.py` missing or not loading) still denies; that was
  not asked.
- So that the line above is not "another reversal of unparsable
  refusals": "We assume good intent but also say \"are you sure?  this looks
  problematic for ___ reasons\"". Asked whether to refuse when the syntax check
  itself crashes, and to word the refusal that way: "Refuse and reword".
- Offered a small backup that asks `shfmt` or `bash -n` when the syntax check
  crashes, and refuses only a broken command or when it can't tell either:
  "merge #507, then add the backup and fuzz test"
  ([#507](https://github.com/mark-brannan/languette/pull/507#discussion_r5068341972)).
- 2026-12-28: a backup that times out or is killed lets the command run, with
  a note of its own, because that says the machine was busy and nothing about
  the command. It still denies when neither program is installed or the backup
  itself crashes
  ([#509](https://github.com/mark-brannan/languette/pull/509#discussion_r5068464595)).

## Python 3.9 and its tests stay: 2026-12-20

- Languette keeps Python 3.9, and the tests that run on it, by design, for
  backwards compatibility. Those tests stay on pytest 8, the newest that
  runs on 3.9, and
  [CVE-2025-71176](https://github.com/advisories/GHSA-6w46-j5rx-g56g)
  counts as mitigated there, not as a reason to drop 3.9.
- Checked 2026-12-20: the flaw lets another local user on a shared Unix
  machine interfere with pytest's directory under `/tmp`. CI runs the 3.9
  tests on GitHub-hosted runners, one fresh machine per job. Languette ships
  no dependencies, and the development setup installs pytest 9, which has
  the fix.
- Why (the agent's reading, not a quote): the 3.9 tests are what show
  languette still works on the python3 macOS ships, and the fix exists only
  for Python 3.10 and newer.

## Approved guards go ahead: 2026-12-12

- A guard the maintainer has already discussed and approved, with its design
  defined, needs no `ready` label: its issue is filed and it is built here,
  with no prototype elsewhere. A guard that arrives with no such discussion
  still waits for `ready` ([#457](https://github.com/mark-brannan/languette/pull/457)).
  Narrows the `ready` wait and "No prototypes here" under New guards.
- Why (the agent's reading, not a quote): work already talked through should
  not stall on a second sign-off.

## The public import: 2026-12-06

- Languette offers a Python import of public parts, still experimental, with
  a qualified promise, in [#446](https://github.com/mark-brannan/languette/issues/446)'s
  words: "You may import these parts and build on them. We aim to keep them
  stable, but they are experimental, and a release may change them if it has
  to."
- The parts: `from languette.public import Document, Scan, Unparseable,
  match_rule, load_rules, BadRules`, one re-exporting module with `__all__`,
  the promise in its docstring, a test pinning the list. `Scan`'s promise
  covers `w k q segments() rung` only; `Unparseable`'s subclasses are reached
  through it.
- Open: what AGPL-3.0-or-later asks of a gate that imports languette.
- Why (the agent's reading, not a quote): reusing the parse and the matcher
  took reading private modules; one documented module gives the promise one
  place to live while the rest keeps moving.
- Design: [docs/design/public.md](design/public.md).

## Python floor: 2026-11-17

- Languette runs on python3 3.9 or newer, the python3 macOS ships; CI's macOS
  leg runs the suite on it. This replaces the 3.11 floor of
  [#332](https://github.com/mark-brannan/languette/pull/332).
- Measured 2026-11-17: on 3.9 the suite passes once the regex reader takes
  re's parser from its pre-3.11 home; the 3.11 floor had denied every call.
- Why: "If we have a Mac with an older python3 (3.9.x?) then I do not want to
  fail everything... I don't want this to happen to a new Mac user trying it
  out."

## Headless runs: 2026-11-16

- Languette does not detect a headless run
  ([#164](https://github.com/mark-brannan/languette/issues/164)).
- Measured 2026-11-16: with `claude -p --permission-mode bypassPermissions`,
  a push that `guard-bypass-ruleset` asks about was denied, and the agent
  read the ask's text as the reason.
- Why: an unattended launcher passing `dontAsk` was the proposed design. "if
  we are not currently passing 'dontAsk' to our headless sessions, then why
  would we have any reason to think the average, casual user would do the
  same?"

## Approval credit: 2026-11-16

- An approval has no time limit: it stands until a run spends it or its
  transcript ends, a resumed session included
  ([#84](https://github.com/mark-brannan/languette/issues/84)).
- Why (the agent's reading, not a quote): a timer costs a second question and
  click and buys nothing. Over 9,954 local transcripts (2026-11-16), 16 of 18
  guard-label yeses were spent within 12 s of the click, none across a resume.
  Of the 2 unspent, one's write was refused by another guard and its session
  ended 3 min later; the other was left over by a write that took the human
  turn's door, a defect at that write, not a reason for a clock.

## Rules engine: 2026-11-05

- Current thinking: the aim is a rules engine with no hand-built guards; a
  few deep special cases are "ok (maybe)", an exit.
  The test: "if we add this new guard in the engine, will it pollute the data
  access layer, or the engine, or the rules/config, in such a way that it's a
  step function increase in difficulty to maintain? Yes, then consider a
  special case outside the rules engine. No, figure it out using the
  established pattern".
  Sharpens the "few deep special cases" line under New guards.

## A repo rule's `why`: 2026-11-11

- A repo rule's `why` stays agent-facing, bounded as today: one line, 200
  characters, labelled as data (`engine.one_line`, `engine._quoted`)
  ([#383](https://github.com/mark-brannan/languette/issues/383)): "keep the
  why and document".
- Why (the agent's reading, not a quote): the same repo writes the CLAUDE.md
  the agent reads whole, so the `why` adds no new channel; the residual, a
  model following text the guard quotes, is accepted
  ([research](research/repo-rule-why.md), direction A).

## Uninstall and the user's options: 2026-11-05

- `languette uninstall` writes nothing to the user's `settings.json`. It runs
  Claude Code's own `claude plugin uninstall`, which also removes the
  plugin's options from that file, and the plan says so before the user
  confirms ([#102](https://github.com/mark-brannan/languette/issues/102),
  [#355](https://github.com/mark-brannan/languette/pull/355)).
- It MAY (RFC 2119) offer to put the options back as they were. That offer is
  not built in #355.
- Why: "I don't like surprises and the risk of writing at all to that file is
  mucking it up and hosing someone's claude install. I think we give *an
  option* to purge languette from their config but this is not a silent
  action that the plugin should take for uninstall. It has to be
  explicit/stated...no tacit approval." Then: "oh I see...this is a claude
  code action. Nope, that's the norm and we'd be violating it if we write
  back." And: "The plugin can tell you and it can OFFER to put things back
  the way they started, but we don't want to do extra if the norm is for
  claude to purge" and "RFC "MAY" offer, to be clear".

## Backups family default: 2026-11-01

- The `backups` family (the copies you would recover from, and the keys
  that decrypt them) defaults to `block`: no approve button. The denial
  names the copy at risk and says the user runs the command themselves
  or sets `backups=ask`. The family promise gains a clause: your
  backups it never touches.
  ([#153](https://github.com/mark-brannan/languette/issues/153))
- Why: the harm is unrecoverable by definition, a hurried click in a
  disk-full triage is the wrong place for that yes, and an unattended
  session has no button either way. The family's 28 rules match no
  command in the maintainer's private corpus of 108k real commands
  (measured 2026-10-09), so the default is cheap to hold; dcg denies
  the same rules outright, by severity (its `packs/mod.rs`, v0.15.2).
- A listed-resource exception (a snapshot set the user names, pruned
  under a policy they wrote) is the Backups family issue's to design,
  not the default's.

## ask-first config: 2026-10-02 and 2026-10-03

- The config lives at `.languette/ask-first.json`, replacing
  `.claude/languette-ask.json`. The folder names who made it and the file
  names the guard; no agent host is in the path, since other hosts are on the
  roadmap (#5).
- It is not marked experimental. The interface is designed before anyone else
  adopts it.
- `approve_label` is the text of the yes button the agent must offer the user.
  Each click allows one run. Labels are unique within the file, so a click
  approves exactly one command.
- The agent's question is not checked for the command's `id`. The agent writes
  the question, so only the user's click proves anything; the id is the
  command's name in messages.
- `cost` is free text, which the agent repeats to the user when it asks, for
  example `"> 40 minutes, using all CPU cores on a typical desktop"`.
- No `cost_from` (#24, closed). Reading the cost from another file saved one
  repeated sentence and added a way for the command to run unasked: a slow
  pattern times the hook out, and a timed-out hook does not block.
- Examples and fixtures use generic commands, not one project's.

## Parser ladder: 2026-10-06

- The shell parser's cascade (#4), in order: a user-installed `shfmt`
  first, then a pip-installed parser, and awk only when none of those is
  available.
- Which pip parser, or both in turn (tree-sitter-bash, bashlex), is open (#4).

## Parser ladder refusals: 2026-10-07

- `bash -n` is a rung; a rung reads, refuses (a deny naming it) or passes down.
- tree-sitter-bash refuses on an ERROR node; bashlex on an unclosed quote,
  bracket or unexpected end; the built-in lexer on an unclosed quote.

## Parse check: 2026-10-07

- shfmt is the critical path; below it, `bash -n` decides the parse check; a
  pip parser, if installed, only adds the column.
- This replaces the pip parsers' refusals in the decision above: tree-sitter-bash
  and bashlex no longer refuse.

## Runtime dependencies: 2026-10-06

- Languette runs on python3 and its standard library plus the parser ladder
  above, takes no other dependency, and depends on nothing in
  the maintainer's own hook layer: `jq` goes, `prose-budget-commit` loses its engine
  there, and `no-checkout-home` recognises the shape of a command that checks
  out `$HOME` through git, yadm, chezmoi or another common dotfiles manager,
  without needing that tool installed. `gh` is optional, for
  `no-delete-stacked-base` only.

## Guard names: 2026-10-07

- Every guard is named `guard-<concept>`, the asset or scenario it guards
  against; no `no-` prefix, no "footguns". One guard per concept, a setting
  per scenario inside it.
- `no-rm-tree` is `guard-recursive-delete`, `no-iac-destroy`
  `guard-infra`, `issue-door` `guard-github-issues`, `public-issue-guard`
  `guard-private-terms`; config keys follow, with underscores. The rest are
  renamed as reached.

## Three concerns: 2026-10-07

- Parse reads the command into parts. Guards are pure functions reporting
  findings. Verdict turns findings and configuration into an action.
- Guards needing enriched data: how is open; first try is
  request-and-answer (#79).

## The guard pipeline: 2026-10-07

- Six steps: parse, plan, gather, guard, verdict, act. Plan, guard and
  verdict are pure; gather reads, act writes.
- A guard splits into plan and judge when its questions are known after
  the parse.
- Design: [docs/design/guard-pipeline.md](design/guard-pipeline.md).

## Gather reads only: 2026-10-09

- No Need writes or runs a host-named program. Scar: #107.
- The readable set is the read kinds in `KINDS` in `languette/world.py`.
- Whether `prose-budget-commit` keeps running the engine `prose_budget_bin`
  names is open.

## New guards: 2026-10-09

- A guard enters languette through an issue, never straight from a miss.
  Issue fields: incident, root cause, hazard, concept, name. Scar: #125.
- Hazard: why it could ruin a day, as the README's lede puts it; a waste
  of an hour is not one. Concept: a setting of an existing guard, or a new
  one. Name: under the naming decision above.
- Root cause first, guard second. A miss is often a workflow gap, and a
  guard at most a backstop for it.
- No prototypes here, not even as drafts; a closed PR is residue. A quick
  fix lands in the author's own hook layer, or an unstable sibling repo, and
  comes here once the maintainer puts the GitHub label `ready` on its issue.
- If prototyping outside is hard because the parser and engine live here,
  the fix is to expose those interfaces, not to admit the prototype.
- Whether guards that watch an agent's conduct on GitHub (#118, #119, #125)
  are one concept or several is open.
- Prose now; a check with teeth once the gate's shape is settled.
- 2026-10-13: a new guard is written against the shared layer
  first: Document for the call, scan for the words, verdict for the
  answer. A primitive the guard needs that two or more guards would share
  (a program pattern, an option walk, a sentence) goes into scan or
  verdict in the same PR, and the siblings that repeat it move onto it, or
  an issue names them. A guard that reads sequential or external facts (PR
  state, review threads, a transcript) is the exception, not the shape.
- Current thinking, not settled: guards trend toward a rules engine with a
  few deep special cases.
- 2026-10-30: guard-sudo and deny-always enter by #198's stage 2, no `ready`
  issue; [#314](https://github.com/mark-brannan/languette/pull/314) ships its config.

## Base-case guard names: 2026-10-09

- `require-well-formed` replaces `guard-unparsable`. Well-formed means
  parsed whole, within the size and depth bounds.
- `ask-first` and `deny-always` stand, in pen for now; config's form may
  change them, or merge them into one guard.
- These name what happens, outside the `guard-<concept>` scheme. The
  suffix `-first` is not reserved.

## License and versions: 2026-10-08 and 2026-10-09

- Code is AGPL-3.0-or-later and prose is CC BY-SA 4.0 ("AGPL + CC SA for
  writing").
- The first release is 0.0.1, carrying `languette doctor`.
- Every release bumps the patch number only, until the maintainer says otherwise. No
  semver; a review that asks for a minor or major bump is out of scope.

## Releases and titles: 2026-10-10

- The maintainer ships when ready, by merging the standing release pull request.
  Work piles up in it until then; nothing ships on a schedule.
- Pull request titles, and so the squashed commits, carry a conventional
  type with the area as its scope: `fix(doctor): …`, not `doctor: …`.
- Docs changes count toward a release, so a README fix can open the
  release pull request. Opening it obliges nothing.

## Trust and licence riders: 2026-10-09

- No licence rider against AI companies: AGPL answers hosting, and no licence
  answers training. The README states the distrust as a position, not a condition.

## One rules engine: 2026-10-27

- Primitives (selectors, predicates, facts) are Python inside languette.
  The user tier and the repo tier hold rules as data, never Python, at
  every tier. Current thinking.
- A plug point for outside code, reusing the scanner or the engine in a
  user's own hook, is not designed; it enters by request from a user, as
  an issue. Current thinking.
- `rewrite` is a rule action: it replaces inside the text a call carries,
  never its words or flags; the result is judged again by every rule. A
  redaction is then allowed, any other rewrite asked about, before and after
  in the reason. Shipped and user tiers only.
- What a rewrite finds and puts is the rule's: a term, a secret shape or an
  environment variable's value, replaced by `~`, the literal `$HOME`, a
  placeholder or another variable's name.
- Rewrite then allow, with a note to the agent after the call, for a safer
  flag: open, no strong view.
- Design: [docs/design/guard-rules.md](design/guard-rules.md).

## guard-private-terms: 2026-10-27

- No environment variable configures languette; one is a last resort.
- Two behaviours. Redact replaces terms in text bound for a public repo and
  allows the call. Hard block denies
  the whole post for a term on a short list, where even a redacted post
  could leak strategy; it reads the text as written, before any redaction.
- Only the file's entries count; no other set loads at run time. A default
  entry is a copied line whose comment is `default:<name>@<version>`, from
  `languette/rules/redacted-terms.tsv`: the home directory to `~`, this
  machine's and LAN or tailnet names to `<host>`, a private address to
  `<private-ip>`. Not a login, email, session id, scratchpad path or localhost
  URL. Commenting a default out turns it off; `!<put>` goes.
- `languette doctor --init-redacted-terms` writes a missing file with every
  default, `--init-blocked-terms` one with a header; neither overwrites.
  `--restore-redacted-terms` repairs a file on a yes, as a diff: it inserts a
  missing default in order, updates one unedited since its version, reports
  one edited by hand, comments out a retired one, and leaves commented-out
  defaults and the user's lines alone. Only `guard_private_terms` switches; `redact_home_paths` goes.
  ([thread](https://github.com/mark-brannan/languette/pull/301#discussion_r4397429263))
- A redaction is not a guard: it transforms data and has no verdict.
  "Redact" over anonymize, scrub, mask and rewrite; rewrite then allow is
  its action.
- Two files, one tab-separated format, described in `plugin.json`; pairs
  apply in file order. Options `redacted_terms_file`
  and `blocked_terms_file`; unset, `$XDG_CONFIG_HOME/languette/` is read.
  Pencil: the names without `_file`.
- A `re:` the guard would not run is refused at load. `languette doctor`
  reads both files through the guard's loader; the fixture is
  `features/fixtures/private-terms/`.
- A path the user set is a promise. Set but missing, or found but unreadable,
  a directory or not in shape, denies this guard's public-bound posts, naming
  the option and the fix. Unset with no default file is silent; zero terms is
  valid. A cloud session or CI job is provisioned its list (claude#338),
  never excused.
  ([thread](https://github.com/mark-brannan/languette/pull/290#discussion_r4395050677))
- A redaction transforms data, so a per-repo rule may loosen one a wider tier
  applies. Current thinking. ([thread](https://github.com/mark-brannan/languette/pull/290#discussion_r4395034528))
- Spec: [features/guard-private-terms.feature](../features/guard-private-terms.feature).
- 2026-10-30: for now, a missing default terms file is regenerated; its
  long-term source is open ([thread](https://github.com/mark-brannan/languette/pull/308#discussion_r4421665440)).
- 2026-11-01: the session-start hook regenerates it too:
  `/plugin install languette` runs no `languette` command. Pencil
  ([#338](https://github.com/mark-brannan/languette/pull/338)).

## Evict prose-budget-commit: 2026-11-16

- `prose-budget-commit` and its `prose_budget_commit` and
  `prose_budget_command` settings are removed: a shipped guard must not know
  the maintainer's own tooling, because it named an engine no stranger has.
  Pencil ([#428](https://github.com/mark-brannan/languette/pull/428)).
- No migration. A settings file that still names either key is read as any
  unknown key is: ignored.
- `tests/test_portability.py` holds the line over the package, the hooks, the
  plugin manifest, the devcontainer feature, the specs, the tests, the README
  and the design docs; dated records and the repo's own CI are left out.
