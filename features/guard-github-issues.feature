@python
Feature: guard-github-issues
  One GitHub issue create, transfer or delete per human turn. The human's
  own turn is the door: it opens when the human speaks and the first identifier
  write of that turn to run spends it. Both are read from the session's
  transcripts, Claude Code's own record, never from a file languette wrote.

  Why. An issue number is an identifier things link to where no agent can
  see, so minting or moving one is a one-way door: one
  create, transfer or delete per human turn, never two in one call, never one
  in a loop.

  Read from the transcript. The door opens at the human's turn in the main
  transcript; a subagent's prompt is its parent's text, never a turn. An
  identifier write since then shuts it once it ran, or while it has no result
  yet and is still in flight; one whose result shows it never ran (another
  guard denied it, the user declined it) shuts nothing. A subagent's writes
  count, from its own transcript. Each guard is its own hook process and
  cannot see the others' verdicts, so nothing is spent at PreToolUse but the
  claim: two writes in flight at once, from the main thread and a subagent,
  both find the door open, and a claim made afresh under $TMPDIR, named for
  the turn and the writes in it that never ran, lets only one through. The
  claim is never read back, and it carries a languette- prefix, so another
  plugin's copy of this hook never takes it. A session with no transcript
  keeps the door shut.

  Counts as an identifier write: `gh issue create|new|transfer|delete`; a
  `gh api` POST to repos/o/r/issues; a graphql createIssue, transferIssue or
  deleteIssue, on github.com's endpoint or an Enterprise server's; a graphql
  call whose query the command does not write out (an --input or @file, or a
  value built at run time, with no heredoc of its own feeding it), whatever
  its mutation; the MCP create_issue, transfer_issue, delete_issue, and
  issue_write with method create. A `gh` call with a threadId or
  pullRequestReviewThreadId field and no --input (a reply or a resolve) still
  counts as one write, but never as a loop. The command is read through the shell
  scanner, so `sh -c`, `eval` and `xargs` bodies are seen; a script file is
  not.

  A shut door has a second key: the user's yes through AskUserQuestion, to
  an option labelled exactly for the write: its verb, and the issue when the
  call names one, with its repo when the call does too. "File this issue"
  opens a create, "Delete issue o/r#7" a delete of issue 7 in o/r and no
  other, "Transfer this issue" a transfer that names no number. The label, not the question, is the yes, so an answer to
  some other question opens nothing. Each yes is one write, spent the way
  ask-first spends an approval; several issues in a row take one question
  each.

  This is a gate, so it fails closed: a call that mentions an issue and
  cannot be read is denied.

  Background:
    Given the session has a transcript

  Scenario Outline: never an identifier write, door shut or not
    When the agent runs `<command>`
    Then the guard is silent

    Examples:
      | command                                                |
      | gh issue view 12 -R o/r                                |
      | gh issue list --state open                             |
      | gh issue edit 12 --add-label x                          |
      | gh pr create --title t --body "fixes the issue create path" |
      | gh api repos/o/r/issues                                |
      | gh api -X GET repos/o/r/issues -f state=open           |
      | echo "run gh issue create later" > note.md             |
      | grep -n "gh issue create" CLAUDE.md                    |
      | ugh issue create                                       |

    @also_guard-signed-comments
    Examples:
      | command                                                |
      | gh issue comment 12 --body "progress"                  |
      | gh api repos/o/r/issues/12/comments -f body=hi         |

  Scenario Outline: an identifier write with the door shut is denied, however it is reached
    When the agent runs `<command>`
    Then the guard denies

    Examples:
      | command                                            |
      | gh issue create --title t --body b                 |
      | gh issue new -t t -b b                              |
      | gh issue transfer 4 o/other                         |
      | gh issue delete 4 --yes                             |
      | GH_REPO=o/r gh issue create -t t -b b               |
      | cd /w && gh issue create -t t -b b                  |
      | /usr/bin/gh issue create -t t -b b                  |
      | { gh issue create -t t -b b; }                      |
      | sh -c "gh issue create -t t -b b"                   |
      | eval "gh issue transfer 4 o/x"                      |
      | url=$(gh issue create -t t -b b)                     |
      | gh api repos/o/r/issues -f title=t                  |
      | gh api -X=POST repos/o/r/issues -f title=t          |

    @also_guard-bypass-labels
    Examples:
      | command                                            |
      | gh api -X POST repos/o/r/issues --input body.json   |

  Scenario: a graphql createIssue mutation is denied, door shut
    When the agent runs `gh api graphql -f query='mutation { createIssue(input:{}) { issue { id } } }'`
    Then the guard denies

  @also_guard-bypass-labels
  Scenario: a graphql mutation on its own line in a heredoc is denied, door shut
    When the agent runs:
      """
      gh api graphql -F query=@- <<EOF
      mutation {
        transferIssue(input:{}) { issue { id } }
      }
      EOF
      """
    Then the guard denies

  Scenario: an Enterprise server's graphql endpoint reads as graphql
    When the agent runs `gh api https://ghe.example.com/api/graphql -f query='mutation { createIssue(input:{}) { issue { id } } }'`
    Then the guard denies

  # The query could be any mutation, createIssue among them: one write, as guard-private-terms reads it.
  Scenario Outline: a graphql query the command does not write out counts as a write, door shut
    When the agent runs `<command>`
    Then the guard denies, naming "not written out"

    @also_guard-bypass-labels @also_guard-review-threads @also_guard-signed-comments
    Examples:
      | command                                 |
      | gh api graphql --input q.json           |

    @also_guard-bypass-labels @also_guard-review-threads
    Examples:
      | command                                 |
      | gh api graphql -F query=@q.graphql      |

    @also_guard-review-threads
    Examples:
      | command                                 |
      | gh api graphql -f query="$Q"            |

  # A heredoc of the call's own feeds every source, so the mutation is read: not an issue write.
  Scenario: a non-issue mutation fed on stdin by the call's own heredoc is silent
    When the agent runs:
      """
      gh api graphql --input - <<'EOF'
      {"query":"mutation { addReaction(input:{subjectId:\"x\",content:THUMBS_UP}) { clientMutationId } }"}
      EOF
      """
    Then the guard is silent

  @also_guard-bypass-labels
  Scenario: the same on -F query=@- is silent
    When the agent runs:
      """
      gh api graphql -F query=@- <<'EOF'
      mutation { addReaction(input:{subjectId:"x",content:THUMBS_UP}) { clientMutationId } }
      EOF
      """
    Then the guard is silent

  # A typed word HEREDOC is not scan's mark: the stdin comes from a pipe, so it is unread.
  @also_guard-review-threads @also_guard-signed-comments @also_guard-bypass-labels
  Scenario: a typed HEREDOC word does not pass for the call's own heredoc
    When the agent runs:
      """
      cat q.json | gh api graphql --input - HEREDOC && cat <<EOF
      x
      EOF
      """
    Then the guard denies, naming "not written out"

  @also_guard-review-threads
  Scenario: a graphql query the command does not write out takes the turn's door
    When the human speaks, opening the door
    And the agent runs `gh api graphql -f query="$Q"`
    Then the guard is silent

  # A reply to a review thread, or its resolve, names its thread in a field; an issue write never does.
  Scenario Outline: a loop of review-thread replies is one write, never a loop
    When the human speaks, opening the door
    And the agent runs `<command>`
    Then the guard is silent

    @also_guard-review-threads @also_guard-signed-comments
    Examples:
      | command                                                                      |
      | for t in a b; do gh api graphql -f query="$Q" -f threadId=$t -f body=x; done |

    @also_guard-review-threads @also_guard-signed-comments @also_guard-bypass-labels
    Examples:
      | command                                                                                       |
      | for t in a b; do gh api graphql -F query=@reply.graphql -f pullRequestReviewThreadId=$t; done |

  # The two guards that would refuse this unread query are off, so the reply runs and the replay counts it.
  Scenario: a loop of review-thread replies spends the turn's one write
    Given CLAUDE_PLUGIN_OPTION_GUARD_REVIEW_THREADS is "false"
    And CLAUDE_PLUGIN_OPTION_GUARD_SIGNED_COMMENTS is "false"
    When the human speaks, opening the door
    And the agent runs `for t in a b; do gh api graphql -f query="$Q" -f threadId=$t -f body=x; done`
    And the agent runs `gh issue create -t t -b b`
    Then the guard denies, naming "the door is shut"

  @also_guard-review-threads @also_guard-signed-comments
  Scenario: with the door shut, a loop of review-thread replies is denied
    When the agent runs `for t in a b; do gh api graphql -f query="$Q" -f threadId=$t -f body=x; done`
    Then the guard denies, naming "the door is shut"

  Scenario Outline: any other loop of unread graphql calls still counts as a loop of writes
    When the human speaks, opening the door
    And the agent runs `<command>`
    Then the guard denies, naming "inside a loop"

    @also_guard-review-threads @also_guard-signed-comments
    Examples: no field names a thread
      | command                                                                |
      | for t in a b; do gh api graphql -f query="$Q" -f id=$t -f body=x; done |

    @also_guard-review-threads @also_guard-signed-comments @also_guard-bypass-labels
    Examples: the field is matched whole, --input takes no exemption, and only gh has one
      | command                                                                                    |
      | for t in a b; do gh api graphql -F query=@create_issue.graphql -f title=t -f threadUrl=$t; done |
      | for t in a b; do gh api graphql --input q.json -f threadId=$t; done                        |

    @also_guard-bypass-labels
    Examples: glab has no exemption
      | command                                                                               |
      | for t in a b; do glab api graphql -F query=@create_issue.graphql -f threadId=$t; done |

  Scenario Outline: a -R/--repo flag before the subcommand is still seen
    When the agent runs `<command>`
    Then the guard denies

    Examples:
      | command                                      |
      | gh issue -R o/r create -t t -b b             |
      | gh issue --repo o/r delete 5                 |
      | gh -R o/r issue create -t t -b b              |
      | gh --repo o/r issue transfer 4 o/other        |

  Scenario Outline: an MCP identifier write is judged the same as the gh CLI
    When the agent calls MCP tool "<tool>" with input `<input>`
    Then the guard <verdict>

    Examples:
      | tool                                      | input                              | verdict   |
      | Read                                      | {"file_path":"/x"}                   | is silent |
      | mcp__github__issue_write                  | {"method":"update","issue_number":3} | is silent |
      | mcp__github__create_issue                 | {"owner":"o","repo":"r","title":"t"} | denies    |
      | mcp__plugin_github_github__issue_write    | {"method":"create","title":"t"}      | denies    |

  Scenario: the human's turn opens the door; the first write spends it
    When the human speaks, opening the door
    And the agent runs `gh issue create -t t -b b`
    Then the guard is silent

  Scenario: a second identifier write in the same turn is denied
    When the human speaks, opening the door
    And the agent runs `gh issue create -t t -b b`
    And the agent runs `gh issue transfer 4 o/other`
    Then the guard denies

  Scenario: the first write of a turn may be an MCP call; a second write after it is still denied
    When the human speaks, opening the door
    And the agent calls MCP tool "mcp__github__create_issue" with input `{"title":"t"}`
    And the agent runs `gh issue transfer 4 o/other`
    Then the guard denies

  Scenario: a loop keyword inside a flag value is not mistaken for an open loop
    When the human speaks, opening the door
    And the agent runs `gh issue create --title "Retry for uploads while offline" -b b`
    Then the guard is silent

  Scenario: a loop closed earlier in the command does not gate a later create
    When the human speaks, opening the door
    And the agent runs `for f in a b; do echo "$f"; done; gh issue create -t one -b b`
    Then the guard is silent

  Scenario Outline: never a batch, door open or not
    When the human speaks, opening the door
    And the agent runs `<command>`
    Then the guard denies

    Examples:
      | command                                                            |
      | gh issue create -t a -b b; gh issue create -t c -b d               |
      | gh issue create -t a -b b && gh issue transfer 4 o/x               |
      | for t in a b c; do gh issue create -t "$t" -b x; done              |
      | while read t; do gh issue create -t "$t" -b x; done < list         |
      | until false; do gh issue create -t t -b x; done                   |
      | cat list \| xargs -I{} gh issue create -t {} -b x                  |
      | for t in a b; do for s in x y; do :; done; gh issue create -t "$t" -b b; done |
      | if true; then for t in a b; do gh issue create -t "$t" -b b; done; fi |
      | find . -name "*.md" -exec gh issue create -F {} \;                 |
      | parallel gh issue create -t {} -b x ::: a b                        |

  Scenario: a denied batch does not spend the door
    When the human speaks, opening the door
    And the agent runs `for t in a b c; do gh issue create -t "$t" -b x; done`
    And the agent runs `gh issue create -t one -b b`
    Then the guard is silent

  Scenario: a write another guard denies never ran, so it does not spend the door
    When the human speaks, opening the door
    And another guard denies `gh issue create --title t --body-file /nonexistent`
    And the agent runs `gh issue create -t t -b b`
    Then the guard is silent

  Scenario: the write that ran spends the door, whatever another guard said first
    When the human speaks, opening the door
    And another guard denies `gh issue create --title t --body-file /nonexistent`
    And the agent runs `gh issue create -t t -b b`
    And the agent runs `gh issue create -t u -b c`
    Then the guard denies

  Scenario: a write while the turn's first is still running is denied
    When the human speaks, opening the door
    And the agent starts `gh issue create -t t -b b`
    And the agent runs `gh issue create -t u -b c`
    Then the guard denies

  Scenario: a write that ran keeps the door spent even if its post hook never did
    When the human speaks, opening the door
    And the agent starts `gh issue create -t t -b b`
    And that call ran, but its post hook never did
    And the agent runs `gh issue create -t u -b c`
    Then the guard denies

  Scenario: a subagent's prompt is not a human turn
    When subagent "agent-abc123" starts
    And the agent runs `gh issue create -t t -b b`
    Then the guard denies

  Scenario: a write a subagent ran this turn spends the door
    When the human speaks, opening the door
    And the call comes from subagent "agent-abc123"
    And the agent runs `gh issue create -t t -b b`
    And the call comes from the session itself
    And the agent runs `gh issue create -t u -b c`
    Then the guard denies

  Scenario: a session with no transcript keeps the door shut
    Given the transcript is missing
    When the human speaks, opening the door
    And the agent runs `gh issue create -t t -b b`
    Then the guard denies

  Scenario: another session's turn does not open this one's door
    Given the session is "s2"
    When the human speaks, opening the door
    And the session is "s1"
    And the agent runs `gh issue create -t t -b b`
    Then the guard denies


  Scenario: the deny reason says what to do
    When the agent runs `gh issue create -t t -b b`
    Then the guard denies, naming "wait for their yes"

  # dontAsk denies AskUserQuestion unseen; bypassPermissions still shows it.
  Scenario Outline: where no one can say yes, a shut door's deny leaves the write to the user
    Given the permission mode is "<mode>"
    When the agent runs `gh issue create -t t -b b`
    Then the guard denies, naming "<says>"

    Examples:
      | mode              | says                                   |
      | dontAsk           | the door is shut                       |
      | dontAsk           | In dontAsk no one is there to say yes  |
      | dontAsk           | the user makes it themselves           |
      | bypassPermissions | call AskUserQuestion                   |
      | bypassPermissions | No one at the prompt? Don't work around it |

  Scenario: in dontAsk a shut door's deny does not send the agent to AskUserQuestion
    Given the permission mode is "dontAsk"
    When the agent runs `gh issue create -t t -b b`
    Then the guard denies, not naming "call AskUserQuestion"

  Scenario: this door and another plugin's door do not spend each other
    Given another plugin's door file is already present
    When the human speaks, opening the door
    And the agent runs `gh issue create -t t -b b`
    Then the guard is silent
    And another plugin's door file is still present

  Rule: a shut door opens once for each yes the user gives through AskUserQuestion

    Scenario: a yes after the turn's door is spent allows one more
      Given a project directory
      And the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "File issue t in o/r?", "header": "Issue", "multiSelect": false, "options": [{"label": "File this issue", "description": "files it"}, {"label": "Don't file", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"File issue t in o/r?\"=\"File this issue\". You can now continue with the user's answers in mind."}]}}
        """
      When the human speaks, opening the door
      And the agent runs `gh issue create -t one -b b`
      And the agent runs `gh issue create -t t -b b`
      Then the guard is silent

    Scenario: one yes is one write
      Given a project directory
      And the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "File issue t in o/r?", "header": "Issue", "multiSelect": false, "options": [{"label": "File this issue", "description": "files it"}, {"label": "Don't file", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"File issue t in o/r?\"=\"File this issue\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `gh issue create -t t -b b`
      And the agent runs `gh issue create -t u -b b`
      Then the guard denies, naming "File this issue"

    Scenario: two yeses are two writes
      Given a project directory
      And the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "File issue t in o/r?", "header": "Issue", "multiSelect": false, "options": [{"label": "File this issue", "description": "files it"}, {"label": "Don't file", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"File issue t in o/r?\"=\"File this issue\". You can now continue with the user's answers in mind."}]}}
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_B", "name": "AskUserQuestion", "input": {"questions": [{"question": "File issue t in o/r?", "header": "Issue", "multiSelect": false, "options": [{"label": "File this issue", "description": "files it"}, {"label": "Don't file", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_B", "content": "User has answered your questions: \"File issue t in o/r?\"=\"File this issue\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `gh issue create -t t -b b`
      And the agent runs `gh issue create -t u -b b`
      Then the guard is silent

    Scenario: a no opens nothing
      Given a project directory
      And the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "File issue t in o/r?", "header": "Issue", "multiSelect": false, "options": [{"label": "File this issue", "description": "files it"}, {"label": "Don't file", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"File issue t in o/r?\"=\"Don't file\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `gh issue create -t t -b b`
      Then the guard denies

    Scenario: another label opens nothing
      Given a project directory
      And the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "File issue t in o/r?", "header": "Issue", "multiSelect": false, "options": [{"label": "File this issue", "description": "files it"}, {"label": "Don't file", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"File issue t in o/r?\"=\"Yes, file it\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `gh issue create -t t -b b`
      Then the guard denies

    Scenario: a yes to delete issue 7 opens its delete
      Given a project directory
      And the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Delete issue 7 in o/r?", "header": "Issue", "multiSelect": false, "options": [{"label": "Delete issue 7", "description": ""}, {"label": "Don't", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Delete issue 7 in o/r?\"=\"Delete issue 7\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `gh issue delete 7 --yes`
      Then the guard is silent

    Scenario: a yes to file opens no delete
      Given a project directory
      And the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "File issue t in o/r?", "header": "Issue", "multiSelect": false, "options": [{"label": "File this issue", "description": ""}, {"label": "Don't", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"File issue t in o/r?\"=\"File this issue\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `gh issue delete 7 --yes`
      Then the guard denies, naming "Delete issue 7"

    Scenario: a yes to delete issue 7 opens no other delete
      Given a project directory
      And the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Delete issue 7 in o/r?", "header": "Issue", "multiSelect": false, "options": [{"label": "Delete issue 7", "description": ""}, {"label": "Don't", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Delete issue 7 in o/r?\"=\"Delete issue 7\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `gh issue delete https://github.com/o/r/issues/8 --yes`
      Then the guard denies, naming "Delete issue o/r#8"

    Scenario: a yes to delete issue o/a#7 opens no delete of another repo's issue 7
      Given a project directory
      And the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Delete issue 7 in o/a?", "header": "Issue", "multiSelect": false, "options": [{"label": "Delete issue o/a#7", "description": ""}, {"label": "Don't", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Delete issue 7 in o/a?\"=\"Delete issue o/a#7\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `gh issue delete 7 -R o/b --yes`
      Then the guard denies, naming "Delete issue o/b#7"

    Scenario Outline: the repo of a delete is its -R in any spelling, the last one as gh reads it
      Given a project directory
      And the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Delete issue 7 in o/a?", "header": "Issue", "multiSelect": false, "options": [{"label": "Delete issue o/a#7", "description": ""}, {"label": "Don't", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Delete issue 7 in o/a?\"=\"Delete issue o/a#7\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `<command>`
      Then the guard <verdict>

      Examples:
        | command                                | verdict                              |
        | gh issue delete 7 -Ro/b --yes          | denies, naming "Delete issue o/b#7"  |
        | gh issue delete 7 --repo=o/b --yes     | denies, naming "Delete issue o/b#7"  |
        | gh issue delete 7 -R o/a -R o/b --yes  | denies, naming "Delete issue o/b#7"  |
        | gh issue delete 7 -Ro/a --yes          | is silent                            |
        | gh issue delete 7 -R o/b -R o/a --yes  | is silent                            |

    Scenario: a yes to delete issue o/a#7 opens its delete in o/a
      Given a project directory
      And the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Delete issue 7 in o/a?", "header": "Issue", "multiSelect": false, "options": [{"label": "Delete issue o/a#7", "description": ""}, {"label": "Don't", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Delete issue 7 in o/a?\"=\"Delete issue o/a#7\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `gh issue delete https://github.com/o/a/issues/7 --yes`
      Then the guard is silent

    Scenario: a transfer that names no number asks for a yes to the verb
      Given a project directory
      And the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Transfer an issue in o/r?", "header": "Issue", "multiSelect": false, "options": [{"label": "Transfer this issue", "description": ""}, {"label": "Don't", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Transfer an issue in o/r?\"=\"Transfer this issue\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `gh api graphql -f query='mutation { transferIssue(input: {}) { issue { id } } }'`
      Then the guard is silent

  Rule: GitLab's issues, through glab, are judged as GitHub's are

    Scenario Outline: never a GitLab identifier write, door shut or not
      When the agent runs `<command>`
      Then the guard is silent

      Examples:
        | command                                                      |
        | glab issue view 12 -R g/p                                    |
        | glab issue list --opened                                     |
        | glab issue note 12 -m progress                               |
        | glab mr create -t t -d "fixes the issue create path"         |
        | glab api projects/:id/issues                                 |
        | glab api -X GET projects/:id/issues -f state=opened          |
        | glab api -X DELETE projects/:id/issues/4/notes/9             |
        | glab api graphql -f query='mutation { issueMoveList(input:{}) { clientMutationId } }' |

    Scenario Outline: a GitLab identifier write with the door shut is denied, however it is reached
      When the agent runs `<command>`
      Then the guard denies

      Examples:
        | command                                                            |
        | glab issue create -t t -d b                                        |
        | glab issue new -t t -d b                                           |
        | glab issue delete 4                                                |
        | glab issue del https://gitlab.com/g/s/p/-/issues/4                 |
        | glab issue -R g/p create -t t -d b                                 |
        | sh -c "glab issue create -t t -d b"                                |
        | glab api projects/:id/issues -f title=t                            |
        | glab api -X POST projects/g%2Fp/issues --form title=t              |
        | glab api https://gitlab.example.com/api/v4/projects/7/issues -f title=t |
        | glab api projects/:id/issues/4/move -f to_project_id=9             |
        | glab api projects/:id/issues/4/clone -f to_project_id=9            |
        | glab api -X DELETE projects/:id/issues/4                           |
        | glab api graphql -f query='mutation { createIssue(input:{}) { issue { id } } }'       |
        | glab api graphql -f query='mutation { workItemCreate(input:{}) { workItem { id } } }' |
        | glab api graphql -f query='mutation { issueMove(input:{}) { issue { id } } }'         |
        | glab api graphql -f query='mutation { workItemDelete(input:{}) { errors } }'          |

    Scenario: the turn's one write may be GitLab's
      When the human speaks, opening the door
      And the agent runs `glab issue create -t t -d b`
      Then the guard is silent

    Scenario Outline: one forge's write and another's in one turn are still two
      When the human speaks, opening the door
      And the agent runs `<command>`
      Then the guard denies

      Examples:
        | command                                                  |
        | glab issue create -t a -d b; gh issue create -t c -b d   |
        | for t in a b; do glab issue create -t "$t" -d x; done    |

    Scenario: a yes to delete a GitLab issue by its URL names its project
      Given a project directory
      And the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Delete issue 7 in g/s/p?", "header": "Issue", "multiSelect": false, "options": [{"label": "Delete issue g/s/p#7", "description": ""}, {"label": "Don't", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Delete issue 7 in g/s/p?\"=\"Delete issue g/s/p#7\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `glab issue delete https://gitlab.com/g/s/p/-/issues/7`
      Then the guard is silent
