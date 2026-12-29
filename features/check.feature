Feature: check
  `languette check` says what the guards would answer an agent that ran a
  command from here: deny, ask or pass, then why. It reads the command as one
  argument or on stdin, uses the installed plugin's options, runs nothing and
  writes nothing. It exits 0 on a pass and 1 on a deny or an ask, so a script
  can stop on it. The GitHub Action in action.yml runs it over the files a
  repo tracks. Each scenario runs in "{HOME}/project" against the doctor's
  fake HOME.

  Background:
    Given a fake HOME
    And languette "cd31356ad5db" is installed at user scope

  Scenario Outline: the verdict and the exit code
    When languette check judges `<command>`
    Then the verdict is "<verdict>", naming "<text>"
    And the doctor exits <code>
    And the fake HOME is as it was

    Examples:
      | command                | verdict | text                   | code |
      | rm -rf build           | ✗ deny  | guard-recursive-delete | 1    |
      | echo "unclosed         | ✗ deny  | require-well-formed    | 1    |
      | stow --adopt x         | ! ask   | stow                   | 1    |
      | rm -rf node_modules    | ✓ pass  | pass                   | 0    |
      | rm -rf "$DIR"          | ✓ pass  | pass                   | 0    |

  Scenario: a command on stdin
    When languette check judges `rm -rf build` on stdin
    Then the verdict is "✗ deny", naming "guard-recursive-delete"
    And the doctor exits 1

  Scenario: --json gives the same verdict as one document
    When languette check --json judges `ls -l`
    Then the JSON has `{"languette_check": "v0.1-alpha", "verdict": "pass", "reason": null, "note": null}`
    And the doctor exits 0

  Scenario: the installed plugin's options decide, and nothing is recorded
    Given the languette options are `{"guard_recursive_delete": false, "record_decisions": true}`
    When languette check judges `rm -rf build`
    Then the verdict is "✓ pass"
    And the fake HOME is as it was

  Scenario: a call that needs the user's yes is a deny, since no session gave one
    When languette check judges `gh issue create -R o/r -t a -b b`
    Then the verdict is "✗ deny", naming "guard-github-issues"
    And the fake HOME is as it was

  Scenario: the action fails on a refused script and annotates it
    Given the repo tracks "ok.sh" holding `ls -l`
    And the repo tracks "ci/clean.sh" holding `set -e\nrm -rf build`
    When the action checks `*.sh`
    Then it annotates "ci/clean.sh" with an error naming "guard-recursive-delete"
    And it says nothing of "ok.sh"
    And it prints "2 of 2 judged, 0 unread, 1 refused"
    And the doctor exits 1

  Scenario: the action passes scripts the guards let run
    Given the repo tracks "ok.sh" holding `ls -l`
    And the repo tracks "ci/clean.sh" holding `rm -rf build`
    When the action checks `ok.sh`
    Then it prints "1 of 1 judged, 0 unread, 0 refused"
    And the doctor exits 0

  Scenario Outline: a script with no verdict is a warning, and a job that judged nothing fails
    Given the repo tracks "a.sh" holding `ls -l`
    And the repo tracks "b.sh" holding `ls -l`
    And languette check crashes on <files>
    When the action checks `*.sh`
    Then it annotates "a.sh" with a warning naming "no verdict"
    And it prints "<count> of 2 judged, 0 unread, 0 refused"
    And the doctor exits <code>

    Examples:
      | files         | count | code |
      | the first     | 1     | 0    |
      | every file    | 0     | 1    |

  Scenario Outline: a script too nested for the guards to read passes, counted apart
    Given the repo tracks "ok.sh" holding `ls -l`
    And the repo tracks "big.sh", more nested than the guards read
    When the action checks `<files>`
    Then it annotates "big.sh" with a warning naming "no guard checked this command"
    And it prints "<count>"
    And the doctor exits 0

    Examples:
      | files  | count                              |
      | *.sh   | 1 of 2 judged, 1 unread, 0 refused |
      | big.sh | 0 of 1 judged, 1 unread, 0 refused |

  Scenario: a pattern that matches nothing is a failure, never a green check
    Given the repo tracks "ok.sh" holding `ls -l`
    When the action checks `*.bash`
    Then it prints "no tracked file matches"
    And the doctor exits 1
