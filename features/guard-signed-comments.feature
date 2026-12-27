@python
Feature: guard-signed-comments
  A comment an agent posts to GitHub is signed as an agent's. The body's
  first line begins with the opening setting and its last non-empty line
  matches the signature setting; both are empty by default, and an empty one
  checks nothing for its part. This feature's Background sets the sample
  convention, the robot emoji and a space, then
  `🤖 <model id> · <low|medium|high|xhigh|max|-> · <eight lowercase hex>`: the
  model, its effort, and the first eight hex of the session id, checked
  against the payload's when it carries one.

      🤖 Fixed in a03793a: …

      🤖 claude-opus-5-5 · high · 5a74df74

  A post comes from a bot's account too, always, whatever the settings: gh's
  GraphQL viewer, read with one gh call, is an App's, its login ending in
  `[bot]` (GitHub types the viewer User even then, so the login tells). A
  person's login is denied, and so is a GitHub MCP tool, whose account this
  hook cannot read, unless the MCP setting says ask or allow; gh that cannot
  say, or a body the guard cannot read, passes with a note. The deny names what is
  missing: the account, the signature, or both. gh is the stub throughout,
  answering as GH_LOGIN, `agent[bot]` unless a scenario sets it.

  Why. Where an agent posts under the user's login, a review bot and
  the next agent read an agent's reply as the user's own words. Scar: #116,
  where an agent's reply on a review thread was taken as the user's, and a
  reversal of the user's instruction was merged into the PR.

  It fires on Bash `gh pr comment`, `gh issue comment`, `gh pr review` with
  a body, `gh pr|issue close|reopen --comment`, `gh api` writing a body to a path with a `comments` or `reviews`
  segment, and `gh api graphql` whose query adds, edits or submits a comment,
  review or review-thread reply, and on the GitHub MCP tools that post one.
  Editing a PR or issue body is not a comment.
  The body is read where it is written: --body/-b, --body-file/-F, gh api's
  body field (literal or `@file`) or --input JSON, a heredoc in the same
  command, a `$(cat <<EOF)` around one, or a variable this command assigns
  from one. A body built at run time from anything else is denied, as
  guard-private-terms denies it, with the fix in the reason: write it
  literally, in a heredoc or a --body-file.

  Background:
    Given CLAUDE_PLUGIN_OPTION_SIGNED_COMMENTS_OPENING is "🤖 "
    And CLAUDE_PLUGIN_OPTION_SIGNED_COMMENTS_SIGNATURE is "🤖 \S+ · (?:low|medium|high|xhigh|max|-) · {session}"

  Rule: a signed comment posts

    Scenario: a signed comment, quoted on the command line
      When the agent runs:
        """
        gh pr comment 116 -R o/r --body "🤖 Fixed in a03793a: the reply now names its author.

        🤖 claude-opus-5-5 · high · 5a74df74"
        """
      Then the guard is silent

    Scenario: a signed review-thread reply, from a heredoc fed to --input
      When the agent runs:
        """
        gh api repos/o/r/pulls/116/comments/9/replies --input - <<'EOF'
        {"body": "🤖 Not applied: the design doc says otherwise.\n\n🤖 claude-opus-5-5 · high · 5a74df74"}
        EOF
        """
      Then the guard is silent

    Scenario: a signed review through graphql, its body a variable fed from a heredoc
      When the agent runs:
        """
        b=$(cat <<'EOF'
        🤖 One finding, below.

        🤖 claude-sonnet-5 · medium · 0badcafe
        EOF
        )
        gh api graphql -f query='mutation($b:String!){ addPullRequestReview(input:{pullRequestId:"P", body:$b, event:COMMENT}) { clientMutationId } }' -f b="$b"
        """
      Then the guard is silent

    Scenario Outline: the signature line has one shape
      When the agent runs `gh pr comment 1 -b "<body>"`
      Then the guard <verdict>

      Examples:
        | body                                    | verdict                    |
        | 🤖 claude-opus-5-5 · high · 5a74df74    | is silent                  |
        | 🤖 claude-opus-5-5 · low · 5a74df74     | is silent                  |
        | 🤖 some-model · - · 00000000            | is silent                  |
        | 🤖 claude-opus-5-5 · xhigh · 5a74df74   | is silent                  |
        | 🤖 claude-opus-5-5 · max · 5a74df74     | is silent                  |
        | 🤖 claude-opus-5-5 · huge · 5a74df74    | denies, naming "last line" |
        | 🤖 claude-opus-5-5 · high · 5A74DF74    | denies, naming "last line" |
        | 🤖 claude-opus-5-5 · high · 5a74df7     | denies, naming "last line" |
        | 🤖 claude-opus-5-5 - high - 5a74df74    | denies, naming "last line" |
        | 🤖 · high · 5a74df74                    | denies, naming "last line" |
        | 🤖claude-opus-5-5 · high · 5a74df74     | denies, naming "first line" |

    Scenario: the hex is this session's when the payload names one
      Given the session is "0badcafe-1234"
      When the agent runs:
        """
        gh pr comment 1 -b "🤖 Done.

        🤖 claude-opus-5-5 · high · 0badcafe"
        """
      Then the guard is silent
      When the agent runs:
        """
        gh pr comment 1 -b "🤖 Done.

        🤖 claude-opus-5-5 · high · 5a74df74"
        """
      Then the guard denies, naming "not this session's (0badcafe)"

  Rule: an unsigned comment is denied, and the reason shows the signature

    Scenario Outline: every route to a comment is read
      When the agent runs `<command>`
      Then the guard denies, naming "end with a line that matches"

      Examples:
        | command                                                                                                                     |
        | gh pr comment 116 -b "Replacement is the intent"                                                                            |
        | gh pr comment 116 --body="Replacement is the intent"                                                                        |
        | gh issue comment 3 --body "🤖 Done"                                                                                         |
        | gh pr review 4 --comment -b "Looks right"                                                                                   |
        | gh pr review 4 --request-changes --body=Nope                                                                                |
        | gh api repos/o/r/pulls/116/comments/9/replies -f body="Replacement is the intent"                                           |
        | gh api repos/o/r/issues/116/comments -F body=Done                                                                           |
        | gh api repos/o/r/issues/116/comments -f=body=Done                                                                           |
        | gh api -X PATCH repos/o/r/issues/comments/5 -f body=Edited                                                                  |
        | gh api repos/o/r/pulls/4/reviews -f event=COMMENT -f body=Done                                                              |
        | gh api repos/o/r/pulls/4/reviews -f event=COMMENT -F 'comments[][path]=a.py' -F 'comments[][body]=Nit'                      |
        | gh api graphql -f query='mutation { addPullRequestReviewThreadReply(input:{pullRequestReviewThreadId:"T", body:"Agreed"}) { comment { id } } }' |
        | gh api graphql -f query='mutation($b:String!){ addComment(input:{subjectId:"S", body:$b}) { clientMutationId } }' -f b=Done  |
        | sh -c 'gh pr comment 1 -b "Done"'                                                                                           |
        | cd ~/project && gh pr comment 1 -b Done                                                                                     |
        | gh pr -R o/r comment 1 -b Done                                                                                              |
        | gh issue --repo=o/r comment 3 -b Done                                                                                       |
        | gh api -X POST "repos/o/r/issues/1/comments?x=1" -f body=Done                                                               |
        | gh api graphql -f query='mutation { addDiscussionComment(input:{discussionId:"D", body:"Done"}) { clientMutationId } }'     |
        | gh api graphql -f query='mutation { updateDiscussionComment(input:{commentId:"C", body:"Done"}) { clientMutationId } }'     |
        | gh pr close 5 --comment "Superseded by #6"                                                                                  |
        | gh pr -R o/r reopen 5 -c Back                                                                                               |
        | gh issue close 3 --reason "not planned" --comment=Duplicate                                                                 |
        | gh issue reopen 3 -cBack                                                                                                    |

    Scenario Outline: the reason says which line is wrong
      When the agent runs `gh pr comment 1 -b "<body>"`
      Then the guard denies, naming "<line>"

      Examples:
        | body                                         | line       |
        | Replacement is the intent                    | first line |
        | 🤖 Done, no signature                         | last line  |

    Scenario: an unsigned body in a heredoc fed to --body-file is denied
      When the agent runs:
        """
        gh pr comment 116 --body-file - <<'EOF'
        Replacement is the intent.
        EOF
        """
      Then the guard denies, naming "first line"

    Scenario: an unsigned body in a $(cat <<EOF) is denied, a signed one posts
      When the agent runs:
        """
        gh pr comment 1 --body "$(cat <<'EOF'
        Replacement is the intent.
        EOF
        )"
        """
      Then the guard denies, naming "first line"
      When the agent runs:
        """
        gh pr comment 1 --body "$(cat <<'EOF'
        🤖 Fixed.

        🤖 claude-opus-5-5 · high · 5a74df74
        EOF
        )"
        """
      Then the guard is silent

    Scenario: a body file this command writes from a heredoc is judged by that heredoc
      When the agent runs:
        """
        cat > {TMP}/reply.md <<'EOF'
        Replacement is the intent.
        EOF
        gh pr comment 1 --body-file {TMP}/reply.md
        """
      Then the guard denies, naming "first line"

    Scenario: a body file `cat <<EOF > path` writes is judged by that heredoc
      When the agent runs:
        """
        cat <<'EOF' > {TMP}/reply.md
        Replacement is the intent.
        EOF
        gh pr comment 1 --body-file {TMP}/reply.md
        """
      Then the guard denies, naming "first line"

    Scenario: a body file under $HOME is read
      Given the file "{HOME}/signed.md" holds:
        """
        🤖 Fixed in a03793a.

        🤖 claude-opus-5-5 · high · 5a74df74
        """
      When the agent runs `gh pr comment 1 --body-file $HOME/signed.md`
      Then the guard is silent

    Scenario: a body file on disk is read, never its path
      Given a project directory
      And the file "signed.md" holds:
        """
        🤖 Fixed in a03793a.

        🤖 claude-opus-5-5 · high · 5a74df74
        """
      And the file "unsigned.md" holds:
        """
        Fixed in a03793a.
        """
      When the agent runs `gh pr comment 1 --body-file {PROJ}/signed.md`
      Then the guard is silent
      When the agent runs `gh api repos/o/r/issues/1/comments -F body=@{PROJ}/signed.md`
      Then the guard is silent
      When the agent runs `gh pr comment 1 -F {PROJ}/unsigned.md`
      Then the guard denies, naming "first line"
      When the agent runs `gh api repos/o/r/issues/1/comments -F body=@{PROJ}/unsigned.md`
      Then the guard denies, naming "first line"

    Scenario: every inline comment of a review in an --input file is judged
      Given a project directory
      And the file "review.json" holds:
        """
        {"event": "COMMENT",
         "body": "🤖 Two notes.\n\n🤖 claude-opus-5-5 · high · 5a74df74",
         "comments": [{"path": "a.py", "line": 3, "body": "Rename this."}]}
        """
      When the agent runs `gh api repos/o/r/pulls/4/reviews --input {PROJ}/review.json`
      Then the guard denies, naming "first line"

  Rule: the GitHub MCP tools that post a comment are read the same, and denied for their account unless the MCP setting says otherwise

    A GitHub MCP server posts with its own token, whose account this hook
    cannot read, so a post through one is denied as not known to be a bot's;
    the reason names any signature problem too. The signed_comments_mcp
    setting turns that deny into an ask or an allow; an unknown value denies,
    naming the setting. The body is judged under every value.

    Scenario Outline: every body in the tool's input is read
      When the agent calls MCP tool "<tool>" with input `<input>`
      Then the guard <verdict>

      Examples:
        | tool | input | verdict |
        | mcp__plugin_github_github__add_issue_comment | {"owner":"o","repo":"r","issue_number":3,"body":"🤖 Done.\\n\\n🤖 claude-opus-5-5 · high · 5a74df74"} | denies, naming "MCP server's own token" |
        | mcp__plugin_github_github__add_issue_comment | {"owner":"o","repo":"r","issue_number":3,"body":"Replacement is the intent"} | denies, naming "first line" |
        | mcp__plugin_github_github__add_reply_to_pull_request_comment | {"owner":"o","repo":"r","pullNumber":4,"commentId":9,"body":"🤖 Done.\\n\\n🤖 claude-opus-5-5 · high · 5a74df74"} | denies, naming "MCP server's own token" |
        | mcp__plugin_github_github__add_reply_to_pull_request_comment | {"owner":"o","repo":"r","pullNumber":4,"commentId":9,"body":"Replacement is the intent"} | denies, naming "first line" |
        | mcp__plugin_github_github__add_comment_to_pending_review | {"owner":"o","repo":"r","pullNumber":4,"path":"a.py","subjectType":"FILE","body":"🤖 Done.\\n\\n🤖 claude-opus-5-5 · high · 5a74df74"} | denies, naming "MCP server's own token" |
        | mcp__plugin_github_github__add_comment_to_pending_review | {"owner":"o","repo":"r","pullNumber":4,"path":"a.py","subjectType":"FILE","body":"Replacement is the intent"} | denies, naming "first line" |
        | mcp__plugin_github_github__pull_request_review_write | {"method":"create","owner":"o","repo":"r","pullNumber":4,"event":"COMMENT","body":"🤖 Done.\\n\\n🤖 claude-opus-5-5 · high · 5a74df74"} | denies, naming "MCP server's own token" |
        | mcp__plugin_github_github__pull_request_review_write | {"method":"create","owner":"o","repo":"r","pullNumber":4,"event":"COMMENT","body":"Replacement is the intent"} | denies, naming "first line" |
        | mcp__plugin_github_github__update_issue_comment | {"owner":"o","repo":"r","comment_id":5,"body":"🤖 Done.\\n\\n🤖 claude-opus-5-5 · high · 5a74df74"} | denies, naming "MCP server's own token" |
        | mcp__plugin_github_github__update_issue_comment | {"owner":"o","repo":"r","comment_id":5,"body":"Replacement is the intent"} | denies, naming "first line" |
        | mcp__github__create_and_submit_pull_request_review | {"owner":"o","repo":"r","pullNumber":4,"event":"COMMENT","body":"🤖 Done.\\n\\n🤖 claude-opus-5-5 · high · 5a74df74","comments":[{"path":"a.py","line":1,"body":"Nit"}]} | denies, naming "first line" |
        | mcp__plugin_github_github__add_issue_comment | {"owner":"o","repo":"r","issue_number":3,"reaction":"+1"} | is silent |
        | mcp__work__add_issue_comment | {"owner":"o","repo":"r","issue_number":3,"body":"Replacement is the intent"} | denies, naming "first line" |
        | mcp__jira__add_issue_comment | {"issue_key":"ENG-7","body":"Replacement is the intent"} | is silent |
        | mcp__plugin_github_github__pull_request_review_write | {"method":"resolve_thread","owner":"o","repo":"r","pullNumber":4,"threadId":"T"} | is silent |
        | mcp__plugin_github_github__pull_request_read | {"owner":"o","repo":"r","pullNumber":4,"body":"Replacement is the intent"} | is silent |

    Scenario Outline: the MCP setting says what a post through an MCP tool gets
      Given CLAUDE_PLUGIN_OPTION_SIGNED_COMMENTS_MCP is "<rule>"
      When the agent calls MCP tool "mcp__github__add_issue_comment" with input `<input>`
      Then the guard <verdict>

      Examples:
        | rule  | input | verdict |
        |       | {"owner":"o","repo":"r","issue_number":3,"body":"🤖 Done.\\n\\n🤖 claude-opus-5-5 · high · 5a74df74"} | denies, naming "MCP server's own token" |
        | deny  | {"owner":"o","repo":"r","issue_number":3,"body":"🤖 Done.\\n\\n🤖 claude-opus-5-5 · high · 5a74df74"} | denies, naming "MCP server's own token" |
        | ask   | {"owner":"o","repo":"r","issue_number":3,"body":"🤖 Done.\\n\\n🤖 claude-opus-5-5 · high · 5a74df74"} | asks, naming "Approve only if that server posts as" |
        | ask   | {"owner":"o","repo":"r","issue_number":3,"body":"Replacement is the intent"} | denies, naming "first line" |
        | allow | {"owner":"o","repo":"r","issue_number":3,"body":"🤖 Done.\\n\\n🤖 claude-opus-5-5 · high · 5a74df74"} | is silent |
        | allow | {"owner":"o","repo":"r","issue_number":3,"body":"Replacement is the intent"} | denies, naming "first line" |
        | yes   | {"owner":"o","repo":"r","issue_number":3,"body":"🤖 Done.\\n\\n🤖 claude-opus-5-5 · high · 5a74df74"} | denies, naming "the signed_comments_mcp setting `yes`" |

  Rule: a body the guard cannot read is denied, with the fix in the reason

    Scenario Outline: built at run time, from stdin, or from a file it cannot read, a body passes with a note
      When the agent runs `<command>`
      Then the guard warns about "guard-signed-comments: allowed, but unchecked"

      Examples:
        | command                                                        |
        | gh pr comment 1 -b "$(git log -1 --format=%B)"                 |
        | gh pr comment 1 --body "$msg"                                  |
        | gh pr comment 1 --body-file $f                                 |
        | gh pr comment 1 --body-file {HOME}/no-such-reply.md            |
        | echo Done \| gh pr comment 1 -F -                              |
        | gh api repos/o/r/issues/1/comments -f body="$(cat reply.md)"   |

      @also_guard-review-threads
      Examples:
        | command                                                        |
        | gh api graphql -f query="$q" -f body=Done                      |
        | gh api graphql -f query="$q" -f text=Done                      |

      @also_guard-bypass-labels
      Examples:
        | command                                                        |
        | gh api graphql -f query='mutation { addComment(input:$in) { clientMutationId } }' -F in=@x.json |

    Scenario: a variable assigned twice, or after its use, cannot be read, and passes with a note
      When the agent runs:
        """
        b=$(cat <<'EOF'
        🤖 Fixed.

        🤖 claude-opus-5-5 · high · 5a74df74
        EOF
        )
        b="Replacement is the intent"
        gh pr comment 1 -b "$b"
        """
      Then the guard warns about "guard-signed-comments: allowed, but unchecked"

    Scenario Outline: a variable assigned again in any form cannot be read, and passes with a note
      When the agent runs:
        """
        b=$(cat <<'EOF'
        🤖 Fixed.

        🤖 claude-opus-5-5 · high · 5a74df74
        EOF
        )
        <again>
        gh pr comment 1 -b "$b"
        """
      Then the guard warns about "guard-signed-comments: allowed, but unchecked"

      Examples:
        | again                    |
        | b+=" and more"           |
        | read -r b < notes.txt    |
        | printf -v b '%s' later   |
        | for b in x y; do :; done |
        | eval 'b=x'               |
        | source ./env.sh          |
        | let 'b=1'                |
        | declare -n r=b; r=x      |
        | ref=b; printf -v "$ref" unsigned |
        | ref=b; printf -v"$ref" unsigned |
        | printf "-v" b unsigned   |
        | ref=b; read -r "$ref" < notes.txt |
        | read -r ${ref:-b} < notes.txt |
        | mapfile -t "$ref" < notes.txt |
        | unset "$ref"             |
        | declare "$ref=x"         |
        | export "$ref"=x          |
        | declare -r -n r=b; r=x   |
        | local -gn r=b; r=x       |

    Scenario Outline: a builtin that names another variable leaves the heredoc readable
      When the agent runs:
        """
        b=$(cat <<'EOF'
        🤖 Fixed.

        🤖 claude-opus-5-5 · high · 5a74df74
        EOF
        )
        <other>
        gh pr comment 1 -b "$b"
        """
      Then the guard is silent

      Examples:
        | other                               |
        | IFS= read -r line < notes.txt       |
        | printf -v n '%s' "$b"               |
        | export NOTE="$t done"               |
        | echo "read me first, then unset it" |

    Scenario: a typed HEREDOC0 word is not the call's own heredoc, so the body passes with a note
      When the agent runs:
        """
        cat <<'EOF' > /dev/null
        🤖 Fixed.

        🤖 claude-opus-5-5 · high · 5a74df74
        EOF
        gh pr comment 1 --body "$(cat HEREDOC0)"
        """
      Then the guard warns about "guard-signed-comments: allowed, but unchecked"

    Scenario: a heredoc built at run time cannot be read, and passes with a note
      When the agent runs:
        """
        gh pr comment 1 --body-file - <<EOF
        🤖 Fixed in $(git rev-parse --short HEAD).

        🤖 claude-opus-5-5 · high · 5a74df74
        EOF
        """
      Then the guard warns about "quote the delimiter"

  Rule: what is not a comment is silent

    Scenario Outline: reads, PR and issue bodies, reviews with no body, and text that names gh
      When the agent runs `<command>`
      Then the guard is silent

      Examples:
        | command                                                                                                         |
        | gh pr edit 116 --body "Replacement is the intent"                                                               |
        | gh pr create -t t -b "Replacement is the intent"                                                                |
        | gh pr review 4 --approve                                                                                        |
        | gh pr review 4 --approve --body ""                                                                              |
        | gh pr comment 1 --web                                                                                           |
        | gh pr close 5 --delete-branch                                                                                   |
        | gh pr review 4 --comment                                                                                        |
        | gh pr view 116 --comments                                                                                       |
        | gh api repos/o/r/issues/1/comments                                                                              |
        | gh api repos/o/r/pulls/1/comments --jq '.[].body'                                                               |
        | gh api -X PATCH repos/o/r/pulls/1 -f body="Replacement is the intent"                                           |
        | gh api repos/o/r/issues/comments/5/reactions -f content=+1                                                      |
        | gh api graphql -f query='query { viewer { login } }'                                                            |
        | gh api graphql -f query='mutation { submitPullRequestReview(input:{pullRequestReviewId:"R", event:APPROVE}) { clientMutationId } }' |
        | git commit -m "gh pr comment 1 -b Done"                                                                         |
        | echo 'gh pr comment 1 -b Done'                                                                                  |

      @also_guard-github-issues
      Examples:
        | command                                                                                                         |
        | gh issue create -t t -b x                                                                                       |

      @also_guard-review-threads
      Examples:
        | command                                                                                                         |
        | gh api graphql -f query='mutation { resolveReviewThread(input:{threadId:"T"}) { thread { isResolved } } }'      |

      @also_guard-review-threads
      Examples:
        | command                                                                                                         |
        | gh api graphql -f query="$q"                                                                                    |

  Rule: the opening and the signature are settings, empty by default and then unchecked

    Scenario: a custom signature posts a body it matches and denies one it does not
      Given CLAUDE_PLUGIN_OPTION_SIGNED_COMMENTS_SIGNATURE is "Signed: \S+ \(\w+\)"
      When the agent runs:
        """
        gh pr comment 1 -b "🤖 Done.

        Signed: claude-opus-5-5 (high)"
        """
      Then the guard is silent
      When the agent runs:
        """
        gh pr comment 1 -b "🤖 Done.

        🤖 claude-opus-5-5 · high · 5a74df74"
        """
      Then the guard denies, naming "the last line is not the signature"
      And the guard denies, naming "Signed: \S+ \(\w+\)"

    Scenario: {session} in the signature is this session's hex
      Given the session is "0badcafe-1234"
      And CLAUDE_PLUGIN_OPTION_SIGNED_COMMENTS_SIGNATURE is "Signed: \S+ {session}"
      When the agent runs:
        """
        gh pr comment 1 -b "🤖 Done.

        Signed: claude-opus-5-5 0badcafe"
        """
      Then the guard is silent
      When the agent runs:
        """
        gh pr comment 1 -b "🤖 Done.

        Signed: claude-opus-5-5 5a74df74"
        """
      Then the guard denies, naming "not this session's (0badcafe)"

    Scenario: a custom opening
      Given CLAUDE_PLUGIN_OPTION_SIGNED_COMMENTS_OPENING is "[agent] "
      When the agent runs:
        """
        gh pr comment 1 -b "[agent] Done.

        🤖 claude-opus-5-5 · high · 5a74df74"
        """
      Then the guard is silent
      When the agent runs:
        """
        gh pr comment 1 -b "🤖 Done.

        🤖 claude-opus-5-5 · high · 5a74df74"
        """
      Then the guard denies, naming "the first line does not start with"
      And the guard denies, naming "[agent]"

    Scenario: a signature that is not a regular expression is a deny that names the setting
      Given CLAUDE_PLUGIN_OPTION_SIGNED_COMMENTS_SIGNATURE is "🤖 (unclosed"
      When the agent runs:
        """
        gh pr comment 1 -b "🤖 Done.

        🤖 claude-opus-5-5 · high · 5a74df74"
        """
      Then the guard denies, naming "the signed_comments_signature setting"
      And the guard denies, naming "is not a regular expression"

    Scenario: an empty setting checks nothing for its part
      Given CLAUDE_PLUGIN_OPTION_SIGNED_COMMENTS_OPENING is ""
      When the agent runs:
        """
        gh pr comment 1 -b "Done.

        🤖 claude-opus-5-5 · high · 5a74df74"
        """
      Then the guard is silent
      When the agent runs `gh pr comment 1 -b "🤖 Done."`
      Then the guard denies, naming "the last line is not the signature"
      Given CLAUDE_PLUGIN_OPTION_SIGNED_COMMENTS_OPENING is "🤖 "
      And CLAUDE_PLUGIN_OPTION_SIGNED_COMMENTS_SIGNATURE is ""
      When the agent runs `gh pr comment 1 -b "Done."`
      Then the guard denies, naming "the first line does not start with"
      When the agent runs `gh pr comment 1 -b "🤖 Done."`
      Then the guard is silent

    Scenario: with both settings empty only the account is checked
      Given CLAUDE_PLUGIN_OPTION_SIGNED_COMMENTS_OPENING is ""
      And CLAUDE_PLUGIN_OPTION_SIGNED_COMMENTS_SIGNATURE is ""
      When the agent runs `gh pr comment 1 -b "Replacement is the intent"`
      Then the guard is silent
      Given GH_LOGIN is "someone"
      When the agent runs `gh pr comment 1 -b "Replacement is the intent"`
      Then the guard denies, naming "as someone, a person's account"

  Rule: a post comes from a bot's account

    Scenario: a signed post from an App's account posts, after one gh call
      When the agent runs:
        """
        gh pr comment 1 -b "🤖 Done.

        🤖 claude-opus-5-5 · high · 5a74df74"
        """
      Then the guard is silent
      And the stub "gh" was called 1 times
      And the stub "gh" was called with "query={ viewer { login __typename } }"

    Scenario: a signed post from a person's account is denied, naming the account
      Given GH_LOGIN is "someone"
      When the agent runs:
        """
        gh pr comment 1 -b "🤖 Done.

        🤖 claude-opus-5-5 · high · 5a74df74"
        """
      Then the guard denies, naming "as someone, a person's account"
      And the guard denies, naming "whose login ends in [bot]"

    Scenario: an unsigned post from a person's account is denied, naming both
      Given GH_LOGIN is "someone"
      When the agent runs `gh pr comment 1 -b "Done."`
      Then the guard denies, naming "as someone, a person's account"
      And the guard denies, naming "not signed as an agent's either"
      And the guard denies, naming "the first line does not start with"

    Scenario: gh that cannot say which account posts passes with a note
      Given GH_FAIL is "1"
      When the agent runs:
        """
        gh pr comment 1 -b "🤖 Done.

        🤖 claude-opus-5-5 · high · 5a74df74"
        """
      Then the guard warns about "gh could not say which account it posts as"

    Scenario Outline: a command that picks gh's account itself passes with a note, without reading the hook's
      The hook's gh answers with the hook's own account; this command posts as another.

      Given CLAUDE_PLUGIN_OPTION_SIGNED_COMMENTS_OPENING is ""
      And CLAUDE_PLUGIN_OPTION_SIGNED_COMMENTS_SIGNATURE is ""
      When the agent runs `<command>`
      Then the guard warns about "guard-signed-comments: allowed, but unchecked"
      And the stub "gh" was called 0 times

      Examples:
        | command                                                     |
        | env -u GH_TOKEN gh pr comment 1 -b "Done."                  |
        | env --unset=GITHUB_TOKEN gh pr comment 1 -b "Done."         |
        | GH_TOKEN=x gh pr comment 1 -b "Done."                       |
        | unset GH_TOKEN; gh pr comment 1 -b "Done."                  |
        | export GH_HOST=ghe.example.com && gh pr comment 1 -b "Done." |
        | gh auth switch && gh pr comment 1 -b "Done."                |
        | gh pr comment 1 -b "Done." --hostname ghe.example.com       |

  Scenario: a payload without an absolute working directory is denied before the guard judges
    Given the working directory is "relative/dir"
    When the agent runs `gh pr comment 1 -b "no signature"`
    Then the guard denies, naming "no working directory"
