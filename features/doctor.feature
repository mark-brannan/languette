Feature: doctor
  `languette doctor` says whether languette protects Claude Code here: one row
  per check, each ✓, ! or ✗, and a non-zero exit on any ✗, so CI can run it.
  Each scenario runs it in "{HOME}/project" against a fake HOME, with stubs
  for `claude` and the forge clients, and this repo as the plugin's install path. The
  doctor sends two probes to the installed hooks as payloads, a command that
  does not parse and a recursive delete of a fake path; nothing runs either.
  A ✗ never stops a later check: every check that can run does, and the exit
  code is decided once, after the last row. A check that cannot run because
  something it needs failed is a ! row saying so, never skipped silently,
  except fail-closed: no hook to probe means no protection, so it is ✗.
  Rows run in this order: version, shell parser, parse check, fail-closed,
  Claude Code (its guards beneath it), sandbox, read deny, gh, the other forge clients, configs,
  redacted terms, blocked terms; a configs row that denies every command comes
  first. A row's detail lines are indented beneath it.

  Background:
    Given a fake HOME
    And gh is signed in

  Scenario: a plugin install whose hooks deny both probes
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{"guard_worktrees": true, "guard_review_threads": true, "guard_signed_comments": true, "guard_sudo": true, "guard_cross_session_send": true, "guard_databases": true}`
    When the doctor runs
    Then the "Claude Code" row is ✓ "plugin cd31356, user scope"
    And beneath it "guards enabled: 26" is ✓ and "guards disabled: 0" is ✓
    And the "shell parser" row is there
    And the "version" row comes before the "shell parser" row
    And the "shell parser" row comes before the "parse check" row
    And the "parse check" row comes before the "fail-closed" row
    And the "fail-closed" row comes before the "Claude Code" row
    And the "Claude Code" row comes before the "gh" row
    And the "gh" row is ✓ "signed in"
    And the "parse check" row is ✓ matching "^`echo \"unclosed` was denied: .+, \d+ ms$"
    And the "fail-closed" row is ✓ matching "`rm -rf /fake/languette-doctor` was denied through the hook command as installed, \d+ ms of 600 s"
    And the "version" row is ! "command {VERSION}, plugin at commit cd31356, from main; not a release"
    And the doctor exits 0
    And the fake HOME is as it was

  Scenario: the doctor's probes stay out of the decision record
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{"record_decisions": true, "record_raw_commands": true}`
    When the doctor runs
    Then the "parse check" row is ✓ matching "^`echo \"unclosed` was denied: .+, \d+ ms$"
    And the "fail-closed" row is ✓ matching "`rm -rf /fake/languette-doctor` was denied through the hook command as installed, \d+ ms of 600 s"
    And the fake HOME is as it was

  Scenario Outline: the version row says how to close a gap between the command and the plugin
    Given languette "<plugin>" is installed at user scope
    When the doctor runs
    Then the "version" row is ! "command {VERSION}, plugin <plugin>; <behind>"
    And beneath the "version" row is only the line "<fix>"
    And the doctor exits 0

    Examples:
      | plugin  | behind                                     | fix                                                                                      |
      | 0.0.1   | the plugin's guards are behind the command | to update the plugin: claude plugin update languette@languette, then restart Claude Code |
      | 999.0.0 | the command is behind the plugin           | to update the command: brew upgrade languette, or pipx upgrade languette                 |

  Scenario: a plugin at the command's version is level with it
    Given languette "{VERSION}" is installed at user scope
    When the doctor runs
    Then the "version" row is ✓ "command {VERSION}, plugin {VERSION}; not checked against the latest release"
    And beneath the "version" row there is nothing

  Scenario: a plugin version that is no release is not compared
    Given languette "nightly" is installed at user scope
    When the doctor runs
    Then the "version" row is ! "command {VERSION}, plugin nightly; whether they match is unknown"
    And beneath the "version" row there is nothing

  Scenario: a plugin at project scope is updated at that scope
    Given languette "0.0.1" is installed at project scope for "~/project"
    When the doctor runs
    Then beneath the "version" row is only the line "to update the plugin: claude plugin update languette@languette --scope project, then restart Claude Code"

  Scenario: a plugin at a commit older than the command's release is behind it
    Given languette "cd31356ad5db" is installed at user scope from a copy of release "0.0.1"
    When the doctor runs
    Then the "version" row is ! "command {VERSION}, plugin at commit cd31356, from main; not a release; the plugin's guards are behind the command"
    And beneath the "version" row is only the line "to update the plugin: claude plugin update languette@languette, then restart Claude Code"

  Scenario: `languette --version` prints the command's version
    When languette runs with `--version`
    Then it prints "languette {VERSION}"
    And the doctor exits 0

  Scenario Outline: a guard is off only when its option says so exactly
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `<options>`
    When the doctor runs
    Then the "Claude Code" row is ✓ "plugin cd31356, user scope"
    And beneath it "guards enabled: <on>" is ✓
    And beneath it "guards disabled: <off>" is <mark>
    And beneath that, one ! line per off guard, "(off) <guard>: " and its one-line description

    Examples:
      | options                                                  | on | off | mark | guard          |
      | {}                                                       | 20 | 0   | ✓    |                |
      | {"guard_disks": false}                                   | 19 | 1   | !    | guard_disks    |
      | {"guard_disks": "false"}                                 | 19 | 1   | !    | guard_disks    |
      | {"guard_disks": "no"}                                    | 20 | 0   | ✓    |                |
      | {"guard_worktrees": "yes"}                               | 20 | 1   | !    | guard_worktrees |
      | {"guard_worktrees": true, "guard_disks": false}          | 20 | 1   | !    | guard_disks    |

  Scenario: an opt-in guard left unset is not counted as disabled
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{}`
    When the doctor runs
    Then the "Claude Code" row is ✓ "plugin cd31356, user scope"
    And beneath it "guards disabled: 0" is ✓

  Scenario: an opt-in guard set false explicitly is not counted as disabled
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{"guard_sudo": false}`
    When the doctor runs
    Then the "Claude Code" row is ✓ "plugin cd31356, user scope"
    And beneath it "guards disabled: 0" is ✓

  Scenario: a default-on guard set false is counted as disabled
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{"guard_disks": false}`
    When the doctor runs
    Then the "Claude Code" row is ✓ "plugin cd31356, user scope"
    And beneath it "guards disabled: 1" is !

  Scenario: gh signed out is a warning, not a failure
    Given languette "cd31356ad5db" is installed at user scope
    And gh is signed out
    When the doctor runs
    Then the "gh" row is ! "installed, not signed in" and its note
    And the doctor exits 0

  Scenario Outline: another forge client signed in is a warning, signed out is not
    Given languette "cd31356ad5db" is installed at user scope
    And <client> is signed in
    And <other> is signed out
    When the doctor runs
    Then the "<client>" row is ! "signed in" and its note
    And the "<other>" row is ✓ "installed, not signed in"
    And the "gh" row comes before the "<client>" row
    And the doctor exits 0

    Examples:
      | client | other |
      | glab   | tea   |
      | fj     | glab  |
      | tea    | fj    |

  Scenario: nothing installed fails
    When the doctor runs
    Then the "Claude Code" row is ✗ "languette is not installed for this directory"
    And the "parse check" row is ! "no require-well-formed hook installed to send the probe to"
    And the "fail-closed" row is ✗ "no guard-recursive-delete hook installed to send the probe to"
    And the doctor exits 1

  Scenario: the host's own configuration directory holds the settings and the install list
    Given the host's configuration directory is "{HOME}/cfg"
    And languette "cd31356ad5db" is installed at user scope
    And the user's settings.json has a by-hand guard-recursive-delete hook
    When the doctor runs
    Then the "Claude Code" row is ✗ "plugin cd31356, user scope, and by-hand run.py hooks in ~/cfg/settings.json: every guard runs twice; remove the by-hand entries"
    And the doctor exits 1

  Scenario: a plugin install and by-hand run.py hooks for the same host fail
    Given languette "cd31356ad5db" is installed at user scope
    And the user's settings.json has a by-hand guard-recursive-delete hook
    When the doctor runs
    Then the "Claude Code" row is ✗ "plugin cd31356, user scope, and by-hand run.py hooks in ~/.claude/settings.json: every guard runs twice; remove the by-hand entries"
    And the doctor exits 1

  Scenario: a by-hand install alone is checked through its own hook
    Given the user's settings.json has a by-hand guard-recursive-delete hook
    When the doctor runs
    Then the "Claude Code" row is ✓ "by hand, 1 guard in ~/.claude/settings.json"
    And the "parse check" row is ! "no require-well-formed hook in the install to send the probe to"
    And the "fail-closed" row is ✓ matching "was denied through the hook command as installed"
    And the doctor exits 0

  # A project's settings arrive with whatever was checked out, and the doctor
  # runs in CI: it counts their hooks but never runs one.
  Scenario: a by-hand hook in a project's settings is counted, never run
    Given the project's settings have a by-hand guard-recursive-delete hook that leaves a mark
    When the doctor runs
    Then the "Claude Code" row is ✓ "by hand, 1 guard in ~/project/.claude/settings.json"
    And the "fail-closed" row is ! "the by-hand guard-recursive-delete hook is in a project's settings, and the doctor runs no command a project supplies; the probe did not run"
    And the hook left no mark

  Scenario: a disabled plugin fails
    Given languette "cd31356ad5db" is installed at user scope, disabled
    When the doctor runs
    Then the "Claude Code" row is ✗ "plugin cd31356, user scope, is disabled: claude plugin enable languette@languette"
    And the "fail-closed" row is ! "the plugin is disabled, so its hooks do not run; the probe did not run"
    And the doctor exits 1

  Scenario: a hook that lets the fail-closed probe through fails
    Given languette "cd31356ad5db" is installed at user scope from a copy whose guard-recursive-delete hook allows everything
    When the doctor runs
    Then the "fail-closed" row is ✗ matching "was not denied through the hook command as installed: the hook let it through silently"
    And the doctor exits 1
    And the fake HOME is as it was

  Scenario: a hook that lets the unparseable command through fails
    Given languette "cd31356ad5db" is installed at user scope from a copy whose require-well-formed hook allows everything
    When the doctor runs
    Then the "parse check" row is ✗ matching "was not denied through the hook command as installed: the hook let it through silently"
    And the "fail-closed" row is ✓ matching "was denied"
    And the doctor exits 1

  Scenario: a plugin install without a require-well-formed hook fails
    Given languette "cd31356ad5db" is installed at user scope from a copy without a require-well-formed hook
    When the doctor runs
    Then the "parse check" row is ✗ "no require-well-formed hook in the install to send the probe to"
    And the "fail-closed" row is ✓ matching "was denied"
    And the doctor exits 1

  Scenario: a deny from the hook's fallback, with run.py missing, fails
    Given languette "cd31356ad5db" is installed at user scope from a copy without run.py
    When the doctor runs
    Then the "fail-closed" row is ✗ matching "was not denied through the hook command as installed: only the fallback denied it, so the guard never judged it: languette/run.py is missing from the plugin directory or crashed"
    And the "parse check" row is ✗ matching "only the fallback denied it"
    And the doctor exits 1

  Scenario: a guard that crashed and let the probe through fails
    Given languette "cd31356ad5db" is installed at user scope from a copy whose guard-recursive-delete raises when called
    When the doctor runs
    Then the "fail-closed" row is ✗ matching "was not denied through the hook command as installed: the hook let it through because a guard crashed: guard-recursive-delete: crashed \(RuntimeError: canary\)"
    And the doctor exits 1

  Scenario: guard-recursive-delete turned off skips its probe
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{"guard_recursive_delete": false}`
    When the doctor runs
    Then the "fail-closed" row is ! "guard-recursive-delete is off, so `rm -rf /fake/languette-doctor` would go through; the probe did not run"
    And the "parse check" row is ✓ matching "was denied"

  Scenario: require-well-formed turned off skips its probe
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{"require_well_formed": false}`
    When the doctor runs
    Then the "parse check" row is ! matching "^require-well-formed is off, .* would go through; the probe did not run$"
    And the "fail-closed" row is ✓ matching "was denied"

  Scenario: the install in effect for the working directory is the project's
    Given languette "cd31356ad5db" is installed at user scope
    And languette "617e6febf158" is installed at project scope for "{HOME}/project"
    And languette "0cf7e0462cc9" is installed at project scope for "{HOME}/elsewhere"
    When the doctor runs in "{HOME}/project/sub"
    Then the "Claude Code" row is ✓ matching "plugin 617e6fe, project scope"

  Scenario: without the claude CLI the doctor reads installed_plugins.json
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{"guard_worktrees": true, "guard_review_threads": true, "guard_signed_comments": true, "guard_sudo": true, "guard_cross_session_send": true, "guard_databases": true}`
    And claude plugin list fails
    When the doctor runs
    Then the "Claude Code" row is ✓ "plugin cd31356, user scope"
    And beneath it "guards enabled: 26" is ✓
    And the doctor exits 0

  Scenario Outline: what the doctor cannot read is a warning row, never a traceback
    Given languette "cd31356ad5db" is installed at user scope
    And claude plugin list fails
    And "<file>" holds `<text>`
    When the doctor runs
    Then the "Claude Code" row is ! matching "<why>"
    And the doctor prints no traceback

    Examples:
      | file                                     | text                    | why                                                                |
      | ~/.claude/settings.json                  | {not json               | ~/.claude/settings.json is not JSON, so which guards are on is unknown |
      | ~/.claude/settings.json                  | {"pluginConfigs": []}   | pluginConfigs in ~/.claude/settings.json has a shape the doctor does not know |
      | ~/.claude/plugins/installed_plugins.json | {"plugins": {"languette@languette": 3}} | installed_plugins.json has a shape the doctor does not know |

  # --- beside the guards: Claude Code's sandbox and Read deny rules -------------
  # Report only: read from the settings files Claude Code reads (managed, project
  # local, shared project, user), highest first, never written. A row says a
  # setting is on or off; a setting no file sets is unknown, since MDM, server-managed
  # settings and --settings are not files the doctor can read. Neither row is ever a ✗.

  Scenario: the sandbox and the Read deny rules sit beside the guards
    Given languette "cd31356ad5db" is installed at user scope
    When the doctor runs
    Then the "Claude Code" row comes before the "sandbox" row
    And the "sandbox" row comes before the "read deny" row
    And the "read deny" row comes before the "gh" row
    And the "sandbox" row is ! "unknown: no settings file sets sandbox.enabled; Claude Code's default is off (/sandbox)"
    And the "read deny" row is ! "no Read deny rule covers .env here or ~/.ssh"
    And the doctor exits 0

  Scenario: a sandbox on, with no retry outside it, and no start without it
    Given the user's settings also hold `{"sandbox": {"enabled": true, "allowUnsandboxedCommands": false, "failIfUnavailable": true}}`
    When the doctor runs
    Then the "sandbox" row is ✓ "on, in ~/.claude/settings.json"
    And beneath it "allowUnsandboxedCommands off: a command the sandbox blocks is not retried outside it" is ✓
    And beneath it "failIfUnavailable on: Claude Code will not start where the sandbox cannot" is ✓

  Scenario: a sandbox on with its defaults may be stepped around, and the row says so
    Given the user's settings also hold `{"sandbox": {"enabled": true}}`
    When the doctor runs
    Then the "sandbox" row is ! "on, in ~/.claude/settings.json"
    And beneath it "allowUnsandboxedCommands unknown: no settings file sets it; Claude Code's default is on, so a command the sandbox blocks may retry outside it" is !
    And beneath it "failIfUnavailable unknown: no settings file sets it; Claude Code's default is off, so where the sandbox cannot start, commands run outside it" is !

  Scenario: a setting Claude Code names as loosening its sandbox makes the row a !
    Given the user's settings also hold `{"sandbox": {"enabled": true, "allowUnsandboxedCommands": false, "failIfUnavailable": true, "filesystem": {"disabled": true}, "excludedCommands": ["docker"]}}`
    And "~/project/.claude/settings.json" holds `{"sandbox": {"excludedCommands": ["git", "docker"]}}`
    When the doctor runs
    Then the "sandbox" row is ! "on, in ~/.claude/settings.json"
    And beneath it "filesystem.disabled on, in ~/.claude/settings.json: filesystem confinement is off" is !
    And beneath it "excludedCommands: git, docker may run outside the sandbox" is !
    And beneath it "not read, and may override this: managed-settings.d, MDM, server-managed settings, --settings" is bare

  Scenario: a Read deny row that covers a path says which reads the rule stops
    Given the user's settings also hold `{"permissions": {"deny": ["Read(.env)", "Read(~/.ssh/**)"]}}`
    When the doctor runs
    Then the "read deny" row is ✓ "Read deny rules cover .env here and ~/.ssh (2 rules)"
    And beneath it "the Read tool and file commands Claude Code recognises, such as cat; not a script that opens the file itself" is bare

  Scenario: the project's local settings outrank the user's
    Given the user's settings also hold `{"sandbox": {"enabled": true}}`
    And "~/project/.claude/settings.local.json" holds `{"sandbox": {"enabled": false}}`
    When the doctor runs
    Then the "sandbox" row is ! "off, in ~/project/.claude/settings.local.json: the guards judge commands, nothing confines what they let through (/sandbox)"

  Scenario: in a git worktree the local settings are the main checkout's
    Given the project is a git worktree of "~/main"
    And "~/main/.claude/settings.local.json" holds `{"sandbox": {"enabled": false}}`
    When the doctor runs
    Then the "sandbox" row is ! "off, in ~/main/.claude/settings.local.json: the guards judge commands, nothing confines what they let through (/sandbox)"

  Scenario: an unreadable user file leaves allowUnsandboxedCommands unknown, since its false would hold
    Given "~/project/.claude/settings.local.json" holds `{"sandbox": {"enabled": true, "allowUnsandboxedCommands": true}}`
    And "~/.claude/settings.json" holds `{not json`
    When the doctor runs
    Then the "sandbox" row is ! "on, in ~/project/.claude/settings.local.json"
    And beneath it "allowUnsandboxedCommands unknown: ~/.claude/settings.json is not JSON" is !

  Scenario: the user's false allowUnsandboxedCommands holds over a project's true
    Given the user's settings also hold `{"sandbox": {"enabled": true, "allowUnsandboxedCommands": false, "failIfUnavailable": true}}`
    And "~/project/.claude/settings.json" holds `{"sandbox": {"allowUnsandboxedCommands": true}}`
    When the doctor runs
    Then the "sandbox" row is ✓ "on, in ~/.claude/settings.json"
    And beneath it "allowUnsandboxedCommands off: a command the sandbox blocks is not retried outside it" is ✓

  Scenario: a settings file that will not parse leaves the sandbox unknown, never a traceback
    Given the user's settings also hold `{"sandbox": {"enabled": true}}`
    And "~/project/.claude/settings.local.json" holds `{not json`
    When the doctor runs
    Then the "sandbox" row is ! "unknown: ~/project/.claude/settings.local.json is not JSON"
    And the "read deny" row is ! "unknown for .env here or ~/.ssh: ~/project/.claude/settings.local.json is not JSON"
    And the doctor prints no traceback

  Scenario Outline: Read deny rules are matched as Claude Code anchors them
    Given the user's settings also hold `{"permissions": {"deny": <rules>}}`
    When the doctor runs
    Then the "read deny" row is <mark> "<text>"

    Examples:
      | rules                                          | mark | text                                                  |
      | ["Read(./.env)", "Read(~/.ssh/**)"]            | ✓    | Read deny rules cover .env here and ~/.ssh (2 rules)  |
      | ["Read(.env)", "Read(//**/.ssh)"]              | ✓    | Read deny rules cover .env here and ~/.ssh (2 rules)  |
      | ["Read"]                                       | ✓    | Read deny rules cover .env here and ~/.ssh (1 rule)   |
      | ["Read(*.env)", "Bash(rm *)"]                  | !    | Read deny rules cover .env here, not ~/.ssh (1 rule)  |
      | ["Read(/.ssh/**)"]                             | !    | no Read deny rule covers .env here or ~/.ssh (1 rule) |
      | ["Read(*.env)", "Read(!.env)", "Read(~/.ssh)"] | !    | Read deny rules cover ~/.ssh, not .env here (3 rules) |

  # --- guard-private-terms' files, through the guard's own loader ----------------
  # A row per terms file, counting only the entries in that file; the doctor can write
  # the default entries into it (--init-redacted-terms) but never counts a set the file lacks.
  # A re: line is accepted or refused by its shape alone (languette/reshape.py), never by
  # a clock: one that can backtrack without bound, a quantifier on a group that itself
  # holds an unbounded repeat, two unbounded repeats in a row over the same characters,
  # or overlapping alternatives inside a repeat, is refused, and listed by its line
  # number with its first characters. features/fixtures/private-terms is the design's
  # example; the doctor times each accepted re: over it, shown only, gating nothing.
  # Every bad line is reported, and the valid ones are still loaded and timed.

  Scenario: a terms file gets a row, its path and entry count, and the timings of its re: lines
    Given languette "cd31356ad5db" is installed at user scope
    And "~/.config/languette/redacted-terms.tsv" holds the fixture "private-terms/redacted-terms.tsv"
    And "~/.config/languette/blocked-terms.tsv" holds the fixture "private-terms/blocked-terms.tsv"
    When the doctor runs
    Then the "redacted terms" row is ✓ "enabled"
    And beneath it "~/.config/languette/redacted-terms.tsv (14 entries)" is ✓
    And beneath it a line is ✓ matching "^10 regular expressions \(min=\d+\.\d\dms, max=\d+\.\d\dms, avg=\d+\.\d\dms\)$"
    And the "blocked terms" row is ✓ "enabled"
    And beneath it "~/.config/languette/blocked-terms.tsv (3 entries)" is ✓
    And the doctor exits 0

  Scenario: a re: whose shape can backtrack without bound is listed on its own line, with its line number and its first characters
    Given languette "cd31356ad5db" is installed at user scope
    And "~/.config/languette/redacted-terms.tsv" holds `a\nb\nc\nre:(?:Wanderlust|Wander\w+)+\s+aboard\b`
    When the doctor runs
    Then beneath the "redacted terms" row "line 4: a quantifier inside a quantified group" is ✗
    And beneath that, "re:(?:Wanderlust|Wander\w+)+\s+…"
    And beneath it a line is ✗ matching "^1 regular expression, 1 invalid$"
    And the doctor exits 1

  # The marks follow what the guard does with each file: on with no file is a !,
  # off with no file is a ✓, a file it cannot read is a ✗. An empty file is one
  # step stricter than the guard, which judges by it without complaint: a !.
  Scenario: no blocked terms file, with the guard on, is a warning that says what that means
    Given languette "cd31356ad5db" is installed at user scope
    When the doctor runs
    Then the "blocked terms" row is ! "none at ~/.config/languette/blocked-terms.tsv, and blocked_terms_file is unset: no term is blocked"

  Scenario: no redacted terms file, with the guard on, is a warning that names the fix
    Given languette "cd31356ad5db" is installed at user scope
    When the doctor runs
    Then the "redacted terms" row is ! "none at ~/.config/languette/redacted-terms.tsv: nothing is redacted"
    And beneath it "run `languette doctor --init-redacted-terms` to write the defaults" is !
    And the doctor exits 0

  Scenario: no terms files, with the guard off, is fine
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{"guard_private_terms": false}`
    When the doctor runs
    Then the "redacted terms" row is ✓ "off, and none at ~/.config/languette/redacted-terms.tsv"
    And the "blocked terms" row is ✓ "off, and none at ~/.config/languette/blocked-terms.tsv"
    And the doctor exits 0

  Scenario Outline: an empty terms file is a warning, though the guard accepts it
    Given languette "cd31356ad5db" is installed at user scope
    And "~/.config/languette/<file>" holds ``
    When the doctor runs
    Then the "<row>" row is ! "enabled"
    And beneath it "~/.config/languette/<file> (0 entries)" is !
    And the doctor exits 0

    Examples:
      | file               | row            |
      | redacted-terms.tsv | redacted terms |
      | blocked-terms.tsv  | blocked terms  |

  Scenario Outline: a terms file the guard cannot read fails the row, as it would fail every public post
    Given languette "cd31356ad5db" is installed at user scope
    And "~/.config/languette/<file>" <state>
    When the doctor runs
    Then the "<row>" row is ✗ "~/.config/languette/<file> <why>: every public post is denied until it is fixed"
    And the doctor exits 1

    Examples:
      | file               | row            | state                       | why             |
      | redacted-terms.tsv | redacted terms | is a directory              | is a directory  |
      | blocked-terms.tsv  | blocked terms  | exists but is not readable  | is not readable |

  Scenario Outline: a line the guard would refuse fails the row, naming the line
    Given languette "cd31356ad5db" is installed at user scope
    And "~/.config/languette/<file>" holds `<text>`
    When the doctor runs
    Then beneath the "<row>" row "line <n>: <why>" is ✗
    And the doctor exits 1

    Examples:
      | file               | row            | text                              | n | why                                    |
      | redacted-terms.tsv | redacted terms | re:(a+)+$                         | 1 | a quantifier inside a quantified group |
      | redacted-terms.tsv | redacted terms | zephyr-01\n\nre:x*                | 3 | matches the empty string               |
      | blocked-terms.tsv  | blocked terms  | re:[unclosed                      | 1 | does not compile                       |
      | redacted-terms.tsv | redacted terms | re:.*.*.*.*;                      | 1 | two unbounded repeats in a row over the same characters |
      | blocked-terms.tsv  | blocked terms  | a{TAB}b{TAB}c{TAB}d               | 1 | four columns                           |
      | redacted-terms.tsv | redacted terms | re:(?:a\|aa)+x                    | 1 | overlapping alternatives inside a repeat |

  Scenario: every bad line is listed, and the valid re: lines are still timed
    Given languette "cd31356ad5db" is installed at user scope
    And "~/.config/languette/redacted-terms.tsv" holds a malformed line 13, an empty-matching re: line 17, a nested-quantifier line 22 and 8 valid re: lines
    When the doctor runs
    Then beneath the "redacted terms" row "line 13", "line 17" and "line 22" are each ✗ with their reasons
    And beneath it a line is ✗ matching "^10 regular expressions, 2 invalid \(min=\d+\.\d\dms, max=\d+\.\d\dms, avg=\d+\.\d\dms\)$"
    And the doctor exits 1

  Scenario: a failed check does not stop the ones after it
    When the doctor runs
    Then the "Claude Code" row is ✗ "languette is not installed for this directory"
    And the "redacted terms" row is there
    And the "blocked terms" row is there
    And the last line is "2 problems; exit 1"
    And the doctor exits 1

  Scenario: a set path that is missing fails the row, as it would fail every public post
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{"redacted_terms_file": "~/no-such.tsv"}`
    When the doctor runs
    Then the "redacted terms" row is ✗ "redacted_terms_file is ~/no-such.tsv, which does not exist: every public post is denied until it does"
    And the doctor exits 1

  # Every other config, through its guard's own loader: the plugin's options and
  # every file under .languette/.
  Scenario: options and repo files that load make a ✓ configs row
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{}`
    And "~/project/.languette/secrets.json" holds `{"patterns": []}`
    When the doctor runs
    Then the "configs" row is ✓ "every option and 1 file under .languette/ load as their guards read them"
    And beneath it "~/project/.languette/secrets.json" is ✓
    And the "gh" row comes before the "configs" row

  Scenario: a repo file that does not load is reported first, as it denies every command
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{}`
    And "~/project/.languette/deny-always.json" holds `{"rules": 3}`
    When the doctor runs
    Then the "configs" row is ✗ "every Bash command is denied until ~/project/.languette/deny-always.json loads"
    And it prints "✗ ~/project/.languette/deny-always.json: the top level must be"
    And the "configs" row comes before the "version" row
    And the doctor exits 1

  Scenario: a repo file whose guard is off, or that no guard reads, is a warning
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{"ask_first": false}`
    And "~/project/.languette/ask-first.json" holds `[]`
    And "~/project/.languette/notes.json" holds `{}`
    When the doctor runs
    Then the "configs" row is ! "every option and 2 files under .languette/ load as their guards read them"
    And beneath it "~/project/.languette/notes.json: no guard reads it" is !
    And the doctor exits 0

  # The user's own lists, beside the repo's: the same loader, and the way to mend a broken one.
  Scenario: a user list that does not load is reported first, with how to mend it
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{}`
    And "~/.config/languette/ask-first.json" holds `{"commands": 3}`
    When the doctor runs
    Then the "configs" row is ✗ "every Bash command is denied until ~/.config/languette/ask-first.json loads"
    And it prints "✗ ~/.config/languette/ask-first.json: the top level must be"
    And it prints "to fix: edit ~/.config/languette/ask-first.json until `languette doctor` shows it ✓, or move it aside to stop it denying"
    And the doctor exits 1

  Scenario: an approve_label the user's list and the repo's share is a warning, with the fix
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{}`
    And "~/.config/languette/ask-first.json" holds `{"commands": [{"id": "e2e", "match": [{"cmd": "npm", "args": ["run", "e2e"]}], "cost": "c", "approve_label": "Run e2e"}]}`
    And "~/project/.languette/ask-first.json" holds `{"commands": [{"id": "walk", "match": [{"cmd": "npm", "args": ["run", "walk"]}], "cost": "c", "approve_label": "Run e2e"}]}`
    When the doctor runs
    Then the "configs" row is ! "every option and 1 file under .languette/ load as their guards read them; 1 user list"
    And beneath it "~/.config/languette/ask-first.json" is ✓
    And beneath it "approve_label 'Run e2e' is in both ~/.config/languette/ask-first.json and ~/project/.languette/ask-first.json: one click pays for a run of both" is !
    And it prints "to fix: give one of them its own approve_label, in ~/project/.languette/ask-first.json or ~/.config/languette/ask-first.json"
    And the doctor exits 0

  # The two allow lists set in the environment, judged by the guard that reads each.
  Scenario: an allow list that parses is a ✓ line with its entries
    Given languette "cd31356ad5db" is installed at user scope
    And the doctor's environment sets LANGUETTE_RM_ALLOW to "build:/srv/agent-area"
    And the doctor's environment sets LANGUETTE_PERM_ALLOW to "/srv/shared"
    When the doctor runs
    Then the "configs" row is ✓ "every option loads as its guard reads it; no .languette/ files"
    And beneath it "LANGUETTE_RM_ALLOW: build, /srv/agent-area" is ✓ and "LANGUETTE_PERM_ALLOW: /srv/shared" is ✓
    And beneath that, "read from this shell's environment; a value set only in Claude Code's settings is not seen here"
    And the doctor exits 0

  Scenario Outline: an allow list its guard refuses fails the row, with the guard's reason
    Given languette "cd31356ad5db" is installed at user scope
    And the doctor's environment sets <name> to "<value>"
    When the doctor runs
    Then the "configs" row is ✗ "1 allow list its guard refuses"
    And beneath it "<name>: <why>" is ✗
    And beneath that, "read from this shell's environment; a value set only in Claude Code's settings is not seen here"
    And the doctor exits 1

    Examples:
      | name                 | value    | why                                                    |
      | LANGUETTE_RM_ALLOW   | rel/path | 'rel/path' is neither a bare name nor an absolute path |
      | LANGUETTE_RM_ALLOW   | build:   | an empty entry                                         |
      | LANGUETTE_PERM_ALLOW | build    | 'build' is not an absolute path                        |

  Scenario: a refused allow list and a refused option are both counted
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{"signed_comments_signature": "("}`
    And the doctor's environment sets LANGUETTE_RM_ALLOW to "rel/path"
    When the doctor runs
    Then the "configs" row is ✗ "1 option its guard refuses; 1 allow list its guard refuses"
    And the doctor exits 1

  Scenario: a malformed allow list whose guard is off is a warning
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{"guard_permissions": false}`
    And the doctor's environment sets LANGUETTE_PERM_ALLOW to "build"
    When the doctor runs
    Then the "configs" row is ! "every option loads as its guard reads it; no .languette/ files"
    And beneath it "LANGUETTE_PERM_ALLOW: 'build' is not an absolute path; guard_permissions is off, so nothing reads it" is !
    And the doctor exits 0

  Scenario: with neither allow list set, the configs row names neither
    Given languette "cd31356ad5db" is installed at user scope
    When the doctor runs
    Then the "configs" row is ✓ "every option loads as its guard reads it; no .languette/ files"
    And beneath the "configs" row there is nothing

  Scenario: guard-signed-comments on with no signature is a warning with an example, and writes nothing
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{"guard_signed_comments": true}`
    When the doctor runs
    Then the "configs" row is ! "every option loads as its guard reads it; no .languette/ files"
    And beneath it "guard-signed-comments is on with no signed_comments_signature: only the account is checked" is !
    And it prints "to check the signature too: languette config signed_comments_signature='🤖 .+ · {session}'"
    And the stored options are `{"guard_signed_comments": true}`
    And the doctor exits 0

  Scenario: an option its guard refuses fails the row, and the fix is offered as a diff
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{"signed_comments_signature": "("}`
    When the doctor runs
    Then the "configs" row is ✗ "1 option its guard refuses"
    And beneath it "signed_comments_signature: is not a regular expression (missing ), unterminated subpattern at position 0)" is ✗
    And it prints "-signed_comments_signature=("
    And it prints "+signed_comments_signature="
    And the last line is "! to write it: languette doctor --fix"
    And the stored options are `{"signed_comments_signature": "("}`
    And the doctor exits 1

  Scenario: --fix writes the default through the host, showing the diff
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{"signed_comments_signature": "(", "guard_sudo": true}`
    When the doctor runs with `--fix`
    Then it prints ✓ "signed_comments_signature: ( → (empty) (its default)"
    And the stored options are `{"signed_comments_signature": "", "guard_sudo": true}`
    And the doctor exits 0

  # Mending configuration: a default entry is a copied line tagged default:<name>@<version>
  # in its comment column; the user's own lines are never touched.
  Scenario: --init-redacted-terms writes the file with every default entry
    Given languette "cd31356ad5db" is installed at user scope
    When the doctor runs with `--init-redacted-terms`
    Then "~/.config/languette/redacted-terms.tsv" holds the default entries
    And it prints "✓ wrote ~/.config/languette/redacted-terms.tsv (3 defaults)"
    And the doctor exits 0

  Scenario: --init-blocked-terms writes the file with a header and no terms
    Given languette "cd31356ad5db" is installed at user scope
    When the doctor runs with `--init-blocked-terms`
    Then "~/.config/languette/blocked-terms.tsv" holds a header and no terms
    And the doctor exits 0

  Scenario Outline: an init never overwrites a file, and names the repair
    Given languette "cd31356ad5db" is installed at user scope
    And "~/.config/languette/<file>" holds `zephyr-01\tthe boat`
    When the doctor runs with `<flag>`
    Then "~/.config/languette/<file>" is unchanged
    And it prints ✗ "~/.config/languette/<file> exists<fix>"
    And the doctor exits 1

    Examples:
      | flag                  | file               | fix                                                      |
      | --init-redacted-terms | redacted-terms.tsv | ; to repair it: languette doctor --restore-redacted-terms |
      | --init-blocked-terms  | blocked-terms.tsv  |                                                          |

  Scenario: --restore-redacted-terms adds a missing default in order and leaves the rest alone
    Given languette "cd31356ad5db" is installed at user scope
    And "~/.config/languette/redacted-terms.tsv" holds every default entry but "host", with "private-ip" commented out, and the line "zephyr-01\tthe boat"
    When the doctor runs with `--restore-redacted-terms` and answers yes
    Then it prints the diff before writing
    And "host" is back where it sits in the defaults' order
    And "private-ip" is still commented out
    And the line "zephyr-01\tthe boat" is unchanged
    And running it again changes nothing

  Scenario: --restore-redacted-terms updates an unedited default and reports an edited one
    Given languette "cd31356ad5db" is installed at user scope
    And "~/.config/languette/redacted-terms.tsv" holds "home" as an earlier version wrote it, and "host" edited by hand
    When the doctor runs with `--restore-redacted-terms` and answers yes
    Then "home" holds the current version
    And "host" is unchanged, and it prints that "host" was edited by hand

  Scenario: --restore-redacted-terms writes nothing without a yes
    Given languette "cd31356ad5db" is installed at user scope
    And "~/.config/languette/redacted-terms.tsv" holds every default entry but "host"
    When the doctor runs with `--restore-redacted-terms` and answers no
    Then "~/.config/languette/redacted-terms.tsv" is unchanged

  Scenario: --restore-redacted-terms with no file names the init
    Given languette "cd31356ad5db" is installed at user scope
    When the doctor runs with `--restore-redacted-terms`
    Then it prints ✗ "none at ~/.config/languette/redacted-terms.tsv; to create it: languette doctor --init-redacted-terms"
    And the doctor exits 1

  # Assisting with configuration: show what a post would become.
  Scenario: the doctor shows what a post would become through the files as loaded
    Given languette "cd31356ad5db" is installed at user scope
    And "~/.config/languette/redacted-terms.tsv" holds the fixture "private-terms/redacted-terms.tsv"
    And "~/.config/languette/blocked-terms.tsv" holds the fixture "private-terms/blocked-terms.tsv"
    When the doctor runs with `--redact` and the fixture "private-terms/bad-comment.md"
    Then it prints the fixture "private-terms/bad-comment.redacted.md"
    And it prints "blocked: none"
    When the doctor runs with `--redact` and the fixture "private-terms/bad-comment.md" plus the line "Tested aboard Wanderlust."
    Then it prints "blocked: Wanderlust (the boat's name stays off public repos; say \"the boat\")"
    And the doctor exits 1

  Scenario: doctor --help shows the parent command's help too
    When the doctor runs with `--help`
    Then it prints the doctor's own options
    And it then prints everything `languette --help` prints
    And the doctor exits 0

  Scenario Outline: --redact reads stdin when it is given no file, or "-"
    Given languette "cd31356ad5db" is installed at user scope
    And "~/.config/languette/redacted-terms.tsv" holds the fixture "private-terms/redacted-terms.tsv"
    When the doctor runs with `<args>` and the fixture "private-terms/bad-comment.md" on stdin
    Then it prints the fixture "private-terms/bad-comment.redacted.md"
    And the doctor exits 0

    Examples:
      | args       |
      | --redact   |
      | --redact - |

  Scenario: --redact loads the files the installed plugin's options name, as the rows and the guard do
    Given languette "cd31356ad5db" is installed at user scope
    And the languette options are `{"blocked_terms_file": "~/mine.tsv"}`
    And "~/mine.tsv" holds `Wanderlust`
    When the doctor runs with `--redact` and the fixture "private-terms/bad-comment.md" plus the line "Tested aboard Wanderlust."
    Then it prints "blocked: Wanderlust"
    And the doctor exits 1
