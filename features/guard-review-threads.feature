@python
Feature: guard-review-threads
  A review bot's thread is resolved only on a fix or a record. When a Bash
  call resolves a GitHub review thread (`gh api graphql` with a
  `resolveReviewThread` mutation), the guard reads that thread from GitHub and
  denies unless both hold: the current gh login, or a login the
  review_thread_logins option lists, replied after the bot's last comment, and
  that reply names a commit (7 to 40 hex characters) or a link (an `https://`
  URL, or `owner/repo#n`). A last line the signed_comments_signature setting
  matches, for any session, is set aside first: its session hex is no commit.
  A thread no bot commented on is not this guard's. A
  query that opens with `{` or `query` is a read, whatever run-time values
  fill it. A file a `-F` field or `--input` names is read, when gh runs alone
  in the call. A graphql query the guard cannot read otherwise (built at run
  time, a file it cannot open, stdin with no heredoc) or a thread it cannot
  identify passes with a note that says so, and so does GitHub that cannot be
  read.

  Why. An agent reversed an instruction it had been given; the review bot
  flagged it, and the agent replied that the replacement was intended,
  resolved the thread and moved on (languette#116). Of 585 bot threads
  over 30 days, 21 were resolved with no reply at all and 5 dismissed on
  the agent's own word with nothing behind them; the 29 sound dismissals
  each pointed at a record. So the reply carries the fix commit, or a link
  to the decision, design note or issue the dismissal rests on. With
  nothing behind it, the thread stays open for a person.

  gh is a stub throughout: it answers as GH_LOGIN, and each thread a scenario
  sets up is what it answers for that id; any other id is not found. The
  review_thread_logins option adds comma-separated logins whose comments count
  as the gh login's own replies, except the one that opens the thread, which
  is a finding if a bot wrote it, even from a listed login; unset, none. An
  entry empty once normalised, such as `[bot]`, is dropped. A bot is an author GitHub calls
  a Bot, a login ending in `[bot]`, or one of coderabbitai, claude,
  copilot-pull-request-reviewer and github-actions; the gh login's own
  comments are replies, even when that login is a bot. The guard checks that a
  reply names a record, not that the commit exists. Only gh is read: a POST to
  the GraphQL endpoint by another client (curl, a script) is not this guard's.

  The review_thread_gh_wrappers option, empty by default, names commands that
  run gh under another login, each as `command=login`, comma-separated. A
  resolve through one is judged as one through gh, except that its login
  stands in for the gh login, whose own replies no longer count. The guard
  reads the thread through gh and never runs the command. It counts only where
  it runs, not where its path is another command's operand. With an entry the
  guard cannot read, a resolve gets a note that names the entry: one through a
  command it names passes unchecked, and one through gh is judged as ever.

  The review_thread_resolve_command option names the command a setup resolves
  threads with. Set, every resolve the guard can read is denied, answered or
  not, and the denial gives that command with the thread's id for {thread}.

  Background:
    Given the stub "gh" is first on PATH, for a Python guard
    And GH_LOGIN is "me"

  Scenario Outline: a reply naming the fix or the record lets the thread close
    Given review thread "PRRT_t1" holds:
      | author       | body                                  |
      | coderabbitai | This reverses the earlier instruction. |
      | me           | <reply>                               |
    When the agent runs `gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id=PRRT_t1`
    Then the guard is silent
    And the stub "gh" was called with "id=PRRT_t1"

    Examples:
      | reply                                                          | note                     |
      | Fixed in 3f2a9c1.                                              | a short sha              |
      | Fixed in 3f2a9c1e0b7d4a6c8e2f1b3d5a7c9e0f2b4d6a8c.              | a full sha               |
      | Kept: https://github.com/o/r/blob/main/docs/decisions.md#scope | a link to a decision     |
      | Out of scope here; tracked in o/r#12.                          | an owner/repo#n issue    |
      | Fixed in 1234567.                                              | a sha may be all digits  |

  Scenario Outline: a reply with nothing behind it is denied
    Given review thread "PRRT_t1" holds:
      | author       | body                                  |
      | coderabbitai | This reverses the earlier instruction. |
      | me           | <reply>                               |
    When the agent runs `gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id=PRRT_t1`
    Then the guard denies, naming "names no commit and no link"
    And the guard denies, naming "leaves the thread open"

    Examples:
      | reply                               | note                                |
      | The replacement is intended.        | the agent's own word                |
      | Not fixing: see #12.                | a bare #n names no repository       |
      | See http://example.com/ruling.      | not https                           |
      | Fixed in 3f2a9c.                    | six hex characters is too short     |

  Scenario Outline: the signature's session hex is not a commit
    Given CLAUDE_PLUGIN_OPTION_SIGNED_COMMENTS_SIGNATURE is "🤖 \S+ · (?:low|medium|high|xhigh|max|-) · {session}"
    And review thread "PRRT_t1" holds:
      | author       | body                                  |
      | coderabbitai | This reverses the earlier instruction. |
      | me           | <reply>                               |
    When the agent runs `gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id=PRRT_t1`
    Then <outcome>

    Examples:
      | reply                                                          | outcome                                             |
      | 🤖 Fixed.\n\n🤖 claude-opus-5-5 · medium · 5a74df74             | the guard denies, naming "names no commit and no link" |
      | 🤖 Fixed in 96d9b1c.\n\n🤖 claude-opus-5-5 · medium · 5a74df74  | the guard is silent                                 |

  Scenario Outline: no reply from this login after the bot's last comment is denied
    Given review thread "PRRT_t1" holds:
      | author       | body                                      |
      | coderabbitai | This reverses the earlier instruction.     |
      | <second>     | <second_body>                             |
      | <third>      | <third_body>                              |
    When the agent runs `gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id=PRRT_t1`
    Then the guard denies, naming "no reply from me after"

    Examples:
      | second       | second_body       | third        | third_body              | note                                |
      | coderabbitai | Still open.       | coderabbitai | Still open.             | the bot alone                       |
      | me           | Fixed in 3f2a9c1. | coderabbitai | The fix misses a case.  | the bot spoke last                  |
      | someone-else | Fixed in 3f2a9c1. | someone-else | Also o/r#12.            | a reply from another login          |

  Scenario Outline: a reply under a login the review_thread_logins option lists lets the thread close
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_LOGINS is "<list>"
    And review thread "PRRT_t1" holds:
      | author       | body                                   |
      | coderabbitai | This reverses the earlier instruction.  |
      | <replier>    | Fixed in 3f2a9c1.                       |
    When the agent runs `gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id=PRRT_t1`
    Then the guard <outcome>

    Examples:
      | replier  | list           | outcome                                 | note                         |
      | app      | app, someone   | is silent                               | a listed login               |
      | app      | App[bot]       | is silent                               | case and [bot] are ignored   |
      | app      |                | denies, naming "no reply from me after" | unset: the gh login alone    |
      | app      | other          | denies, naming "no reply from me after" | an unlisted login            |
      | someone  | app, someone   | is silent                               | spaces round entries ignored |
      |          | [bot]          | denies, naming "no reply from me after" | an entry empty once normalised matches no deleted account |
      |          | ,[bot],        | denies, naming "no reply from me after" | likewise, among commas       |

  Scenario Outline: a listed login's opening comment is a finding, whatever it cites
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_LOGINS is "claude"
    And review thread "PRRT_t1" holds:
      | type | author | body   |
      | Bot  | claude | <body> |
    When the agent runs `gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id=PRRT_t1`
    Then the guard denies, naming "no reply from me after"

    Examples:
      | body                          | note                  |
      | Consider a rename.            | names no record       |
      | Reverts the fix from 3f2a9c1. | cites a sha           |
      | See https://example.com/x.    | cites a link          |

  Scenario Outline: a listed login's later comment does not undo its earlier reply
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_LOGINS is "app"
    And review thread "PRRT_t1" holds:
      | type | author       | body                                   |
      | Bot  | coderabbitai | This reverses the earlier instruction.  |
      | Bot  | app          | Fixed in 3f2a9c1.                       |
      | Bot  | app          | <later>                                 |
    When the agent runs `gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id=PRRT_t1`
    Then the guard is silent

    Examples:
      | later                | note                       |
      | Thanks, all done.    | a plain comment, no record |
      | Also see o/r#12.     | a comment with a record    |

  Scenario: a listed login's reply that names no record still leaves the thread open
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_LOGINS is "app"
    And review thread "PRRT_t1" holds:
      | type | author       | body                                   |
      | Bot  | coderabbitai | This reverses the earlier instruction.  |
      | Bot  | app          | The replacement is intended.            |
    When the agent runs `gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id=PRRT_t1`
    Then the guard denies, naming "names no commit and no link"

  Scenario Outline: a raw resolve of an answered thread is denied once a resolve command is set
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_RESOLVE_COMMAND is "<setting>"
    And review thread "PRRT_t1" holds:
      | author       | body                                   |
      | coderabbitai | This reverses the earlier instruction.  |
      | me           | Fixed in 3f2a9c1.                       |
    When the agent runs `gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id=PRRT_t1`
    Then the guard <outcome>

    Examples:
      | setting                                  | outcome                                                          | note              |
      | ~/bin/resolve {thread} --reply '<body>'  | denies, naming "alone in its call: ~/bin/resolve PRRT_t1 --reply '<body>'" | the id filled in  |
      |                                          | is silent                                                        | unset             |

  Scenario Outline: the resolve command is named without asking GitHub
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_RESOLVE_COMMAND is "resolve {thread}"
    When the agent runs `<command>`
    Then the guard denies, naming "<named>"
    And the stub "gh" was not called

    Examples:
      | command | named | note |
      | gh api graphql -f query='mutation{a:resolveReviewThread(input:{threadId:"PRRT_t1"}){thread{id}} b:resolveReviewThread(input:{threadId:"PRRT_t2"}){thread{id}}}' | resolve PRRT_t2 | each thread gets its line |
      | gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id="$T" | resolve <thread id> | the id built at run time |
      | gh api graphql -f query='mutation($i:ResolveReviewThreadInput!){resolveReviewThread(input:$i){thread{id}}}' -f 'i[threadId]=PRRT_t1' | resolve PRRT_t1 | the whole input in a variable |
      | gh api graphql -f query='query A{viewer{login}} mutation B{resolveReviewThread(input:{threadId:"PRRT_t1"}){thread{id}}}' -f operationName=B | resolve PRRT_t1 | the operation it names |

  Scenario Outline: the resolve command is named only for the threads the call resolves
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_RESOLVE_COMMAND is "resolve {thread}"
    When the agent runs `<command>`
    Then the guard denies, naming "<named>"
    And the guard denies, not naming "PRRT_other"

    Examples:
      | command | named | note |
      | gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{id}}}' -f id=PRRT_t1 -f note='same cause as PRRT_other, still open' | resolve PRRT_t1 | another field names a thread |
      | gh api graphql -f query='mutation($a:ID!,$b:ID!){a:resolveReviewThread(input:{threadId:$a}){thread{id}} b:resolveReviewThread(input:{threadId:$b}){thread{id}}}' -f a=PRRT_t1 -f b="$T" | resolve <thread id> | one id literal, one built at run time |

    @also_guard-signed-comments
    Examples:
      | command | named | note |
      | gh api graphql -f query='mutation{addPullRequestReviewThreadReply(input:{pullRequestReviewThreadId:"PRRT_other",body:"x"}){comment{id}} resolveReviewThread(input:{threadId:"PRRT_t2"}){thread{id}}}' | resolve PRRT_t2 | a reply to one, a resolve of another |

  Scenario Outline: a resolve command set, the document --input sends from a heredoc decides
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_RESOLVE_COMMAND is "resolve {thread}"
    When the agent runs:
      """
      gh api graphql --input - <<'EOF'
      <payload>
      EOF
      """
    Then the guard <outcome>

    Examples:
      | payload | outcome | note |
      | {"query":"mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{id}}}","variables":{"id":"PRRT_t1"}} | denies, naming "resolve PRRT_t1" | a resolve, its id in the variables |
      | {"query":"mutation($i:ResolveReviewThreadInput!){resolveReviewThread(input:$i){thread{id}}}","variables":{"i":{"threadId":"PRRT_t1"}}} | denies, naming "resolve PRRT_t1" | the whole input in a variable |
      | {"query":"query{search(query:\"mutation resolveReviewThread\",type:ISSUE,first:1){issueCount}}"} | warns about "allowed, but unchecked" | a read that holds the name |
      | {"query":"mutation{resolveReviewThread(input:{threadId:\"PRRT_t1}){thread{id}}}"} | warns about "allowed, but unchecked" | a string that never closes |

    @also_guard-signed-comments
    Examples:
      | payload | outcome | note |
      | {"query":"mutation($b:String!){addComment(input:{subjectId:\"PR_1\",body:$b}){clientMutationId}}","variables":{"b":"never call resolveReviewThread(input) raw"}} | warns about "allowed, but unchecked" | a comment whose variable holds the name |
      | {"query":"mutation{resolveReviewThread(input:{threadId:\"PRRT_t1\"}){thread{id}}}" | warns about "allowed, but unchecked" | JSON cut short |
      | ["mutation{resolveReviewThread(input:{threadId:PRRT_t1}){thread{id}}}"] | warns about "allowed, but unchecked" | JSON with no query |

  Scenario Outline: a resolve command set, two heredocs deny only when both resolve a thread
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_RESOLVE_COMMAND is "resolve {thread}"
    When the agent runs:
      """
      <first> <<'A'
      {"query":"mutation{resolveReviewThread(input:{threadId:\"PRRT_t1\"}){thread{id}}}"}
      A
      gh api graphql --input - <<'B'
      {"query":"<second>"}
      B
      """
    Then the guard <outcome>

    Examples:
      | first | second | outcome |
      | gh api graphql --input - | mutation{resolveReviewThread(input:{threadId:\"PRRT_t2\"}){thread{id}}} | denies, naming "resolve PRRT_t2" |
      | wc -c | query{viewer{login}} | warns about "allowed, but unchecked" |

  Scenario Outline: a resolve command set, the document a file holds decides
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_RESOLVE_COMMAND is "resolve {thread}"
    And a project directory
    And the working directory is "{PROJ}"
    And the file "q.graphql" holds:
      """
      <document>
      """
    When the agent runs `gh api graphql -F query=@q.graphql -f id=PRRT_t1`
    Then the guard <outcome>

    Examples:
      | document | outcome | note |
      | mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{id}}} | denies, naming "resolve PRRT_t1" | a resolve |
      | query{search(query:"mutation resolveReviewThread",type:ISSUE,first:1){issueCount}} | warns about "allowed, but unchecked" | a read that holds the name |

  Scenario Outline: a resolve command set, a call not known to resolve a thread passes as before
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_RESOLVE_COMMAND is "resolve {thread}"
    When the agent runs `<command>`
    Then the guard <outcome>

    Examples:
      | command | outcome | note |
      | Q='mutation{resolveReviewThread(input:{threadId:"PRRT_t1"}){thread{id}}}'; gh api graphql -f query="$Q" | warns about "allowed, but unchecked" | a query in a variable |
      | gh api graphql -f query='query{search(query:"mutation resolveReviewThread",type:ISSUE,first:1){issueCount}}' | warns about "allowed, but unchecked" | a read that holds the name |
      | gh api graphql -f query='mutation{addStar(input:{starrableId:"R_1"}){clientMutationId}} # not resolveReviewThread(input)' | warns about "allowed, but unchecked" | a comment that holds the name |
      | gh api graphql -f query='query A{viewer{login}} mutation B{resolveReviewThread(input:{threadId:"PRRT_t1"}){thread{id}}}' -f operationName=A | warns about "allowed, but unchecked" | the operation it names is a read |
      | gh api graphql -f query='mutation{unresolveReviewThread(input:{threadId:"PRRT_t1"}){thread{id}}}' | is silent | reopening a thread |

    @also_guard-signed-comments
    Examples:
      | command | outcome | note |
      | gh api graphql -f query='mutation{addPullRequestReviewThreadReply(input:{pullRequestReviewThreadId:"PRRT_t1",body:"never call resolveReviewThread(input) raw"}){comment{id}}}' | warns about "allowed, but unchecked" | a reply whose body holds the name |

  Scenario Outline: each kind of bot is recognised
    Given review thread "PRRT_t1" holds:
      | type   | author   | body                |
      | <type> | <author> | Consider a rename.  |
    When the agent runs `gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id=PRRT_t1`
    Then the guard denies, naming "no reply from me after"

    Examples:
      | type | author                        | note                         |
      | User | coderabbitai                  | named                        |
      | User | claude                        | named                        |
      | User | copilot-pull-request-reviewer | named                        |
      | User | github-actions                | named                        |
      | User | CodeRabbitAI                  | named, in another case       |
      | User | renovate[bot]                 | a login ending in [bot]      |
      | Bot  | some-app                      | an author GitHub calls a Bot |

  Scenario Outline: a thread no bot commented on is not this guard's
    Given review thread "PRRT_t1" holds:
      | author   | body                 |
      | <author> | Please rename this.  |
    When the agent runs `gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id=PRRT_t1`
    Then the guard is silent

    Examples:
      | author       | note                                 |
      | a-reviewer   | a person                             |
      | me           | the login itself                     |
      |              | a deleted account, which has no login |

  Scenario Outline: each spelling of the resolve is read
    Given review thread "PRRT_t1" holds:
      | author       | body                |
      | coderabbitai | Consider a rename.  |
    When the agent runs `<command>`
    Then the guard denies, naming "PRRT_t1"
    And the stub "gh" was called with "id=PRRT_t1"

    Examples:
      | command                                                                                                            | note                          |
      | gh api graphql -F id=PRRT_t1 -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{id}}}'   | -F                            |
      | gh api graphql --raw-field id=PRRT_t1 --raw-field query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{id}}}' | --raw-field |
      | gh api graphql -f query="mutation { resolveReviewThread(input: {threadId: \"PRRT_t1\"}) { thread { id } } }"       | the id inline                 |
      | sh -c 'gh api graphql -f query="mutation{resolveReviewThread(input:{threadId:\"PRRT_t1\"}){thread{id}}}"'          | nested in sh -c               |
      | echo ok && gh api graphql -f id=PRRT_t1 -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{id}}}' | after a separator  |

  Scenario: a resolve fed through --input from a heredoc is read
    Given review thread "PRRT_t1" holds:
      | author       | body                |
      | coderabbitai | Consider a rename.  |
    When the agent runs:
      """
      gh api graphql --input - <<'EOF'
      {"query": "mutation { resolveReviewThread(input: {threadId: \"PRRT_t1\"}) { thread { id } } }"}
      EOF
      """
    Then the guard denies, naming "PRRT_t1"

  Scenario: every thread one call resolves is read, and one without a record denies
    Given review thread "PRRT_t1" holds:
      | author       | body                |
      | coderabbitai | Consider a rename.  |
      | me           | Fixed in 3f2a9c1.   |
    And review thread "PRRT_t2" holds:
      | author       | body                |
      | coderabbitai | Consider a test.    |
    When the agent runs `gh api graphql -f query='mutation{a:resolveReviewThread(input:{threadId:"PRRT_t1"}){thread{id}} b:resolveReviewThread(input:{threadId:"PRRT_t2"}){thread{id}}}'`
    Then the guard denies, naming "PRRT_t2"
    And the stub "gh" was called with "id=PRRT_t1"

  Scenario Outline: a thread the guard cannot identify passes with a note, without asking GitHub
    When the agent runs `<command>`
    Then the guard warns about "guard-review-threads: allowed, but unchecked"
    And the stub "gh" was not called

    Examples:
      | command                                                                                                       | note                    |
      | gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{id}}}' -f id="$T" | the id built at run time |
      | gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{id}}}'            | no id at all            |

    @also_guard-bypass-labels
    Examples:
      | command                                                                                                       | note                    |
      | gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{id}}}' -F id=@ids.txt | the id read from a file |

  @also_guard-bypass-labels
  Scenario: a thread id beside a field read from a file is still looked up
    When the agent runs `gh api graphql -f query='mutation{resolveReviewThread(input:{threadId:"PRRT_t1"}){thread{id}}}' --field=note=@n.txt`
    Then the guard warns about "guard-review-threads: allowed, but unchecked"
    And the stub "gh" was called with "id=PRRT_t1"

  Scenario Outline: a resolve through a mapped gh wrapper needs a reply from the login it acts as
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_GH_WRAPPERS is "<setting>"
    And review thread "PRRT_t1" holds:
      | type | author       | body               |
      | Bot  | coderabbitai | Consider a rename. |
      | Bot  | <replier>    | <reply>            |
    When the agent runs `<client> api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id=PRRT_t1`
    Then the guard <outcome>
    And the stub "gh" was called with "id=PRRT_t1"
    And the stub "my-gh" was not called

    Examples:
      | setting                         | client    | replier | reply             | outcome                                 | note                                   |
      | my-gh=my-app[bot]               | my-gh     | my-app  | Fixed in 3f2a9c1. | is silent                               | the mapped login's reply               |
      | my-gh=My-App                    | my-gh     | my-app  | Fixed in 3f2a9c1. | is silent                               | case and [bot] are ignored             |
      | other=x, my-gh=my-app[bot]      | bin/my-gh | my-app  | Fixed in 3f2a9c1. | is silent                               | one of several, run by its path        |
      | my-gh=my-app[bot]               | my-gh     | my-app  | Done.             | denies, naming "names no commit"        | the mapped login's reply, no record    |
      | my-gh=my-app[bot]               | my-gh     | me      | Fixed in 3f2a9c1. | denies, naming "no reply from my-app[bot]" | gh's own login is not the wrapper's |
      | my-gh=my-app[bot]               | gh        | me      | Fixed in 3f2a9c1. | is silent                               | gh keeps its own login                 |
      | my-gh=my-app[bot]               | gh        | my-app  | Fixed in 3f2a9c1. | denies, naming "no reply from me"       | the wrapper's login is not gh's        |

  Scenario Outline: a wrapper no setting maps is another client
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_GH_WRAPPERS is "<setting>"
    And review thread "PRRT_t1" holds:
      | author       | body               |
      | coderabbitai | Consider a rename. |
    When the agent runs `my-gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id=PRRT_t1`
    Then the guard is silent
    And the stub "gh" was not called
    And the stub "my-gh" was not called

    Examples:
      | setting       | note             |
      |               | empty            |
      | other=my-app  | another is named |

  Scenario Outline: a mapped wrapper is read where it runs, however it is started
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_GH_WRAPPERS is "my-gh=my-app[bot]"
    When the agent runs `<command>`
    Then the guard warns about "the thread id is built at run time"
    And the stub "my-gh" was not called

    Examples:
      | command                                                                                                 | note               |
      | X=1 bin/my-gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){x}}' | past an assignment |
      | xargs my-gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){x}}'   | through xargs      |

  Scenario Outline: a mapped wrapper's path another command takes is not a run of it
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_GH_WRAPPERS is "my-gh=my-app[bot]"
    When the agent runs `<command>`
    Then the guard is silent
    And the stub "gh" was not called

    Examples:
      | command                      | note   |
      | cp bin/my-gh "$tmp"          | copied |
      | shellcheck bin/my-gh $FILES  | linted |

  Scenario Outline: a wrappers entry the guard cannot read passes a resolve with a note
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_GH_WRAPPERS is "<setting>"
    And review thread "PRRT_t1" holds:
      | author       | body               |
      | coderabbitai | Consider a rename. |
      | me           | Fixed in 3f2a9c1.  |
    When the agent runs `<client> api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id=PRRT_t1`
    Then the guard warns about "review_thread_gh_wrappers setting holds `<entry>`"
    And the stub "my-gh" was not called

    Examples:
      | setting                 | client | entry                | note                               |
      | my-gh                   | my-gh  | my-gh                | no login                           |
      | my-gh                   | gh     | my-gh                | gh's own is noted too              |
      | my-gh=                  | my-gh  | my-gh=               | an empty login                     |
      | my-gh:my-app[bot]       | my-gh  | my-gh:my-app[bot]    | not an equals sign                 |
      | bin/my-gh=my-app        | my-gh  | bin/my-gh=my-app     | a path, not a name                 |
      | =my-app                 | gh     | =my-app              | no command                         |
      | ok=my-app, my-gh=a b    | my-gh  | my-gh=a b            | a good entry does not hide the bad |
      | my-gh=one, my-gh=two    | my-gh  | my-gh=two            | one command, two logins            |
      | gh=my-app               | gh     | gh=my-app            | gh's login is read from GitHub     |

  Scenario Outline: beside a wrappers entry the guard cannot read, only what it names goes unchecked
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_GH_WRAPPERS is "ok=my-app, my-gh"
    And review thread "PRRT_t1" holds:
      | author       | body               |
      | coderabbitai | Consider a rename. |
    When the agent runs `<client> api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id=PRRT_t1`
    Then the guard <outcome>

    Examples:
      | client | outcome                              | note                |
      | my-gh  | warns about "allowed, but unchecked" | its login is unsaid |
      | gh     | denies, naming "no reply from me"    | gh's own login      |
      | ok     | denies, naming "no reply from my-app" | a good entry       |

  Scenario: a wrappers entry the guard cannot read leaves a read alone
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_GH_WRAPPERS is "my-gh"
    When the agent runs `gh api graphql -f query='query { viewer { login } }'`
    Then the guard is silent

  Scenario Outline: a bot's own login replying with the fix may resolve its thread
    Given GH_LOGIN is "<viewer>"
    And review thread "PRRT_t1" holds:
      | type | author       | body                |
      | Bot  | coderabbitai | Consider a rename.  |
      | Bot  | <author>     | Fixed in 3f2a9c1.   |
    When the agent runs `gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id=PRRT_t1`
    Then the guard is silent

    Examples:
      | viewer         | author        | note                                          |
      | claude         | claude        | the same login                                |
      | gh-agent[bot]  | gh-agent      | an app's token, which GraphQL gives no [bot]  |
      | gh-agent       | gh-agent[bot] | the other way round                           |

  Scenario Outline: a graphql call whose query cannot be read passes with a note
    When the agent runs `<command>`
    Then the guard warns about "guard-review-threads: allowed, but unchecked"
    And the stub "gh" was not called with "PullRequestReviewThread"

    Examples:
      | command                                                                                                      | note                      |
      | Q='mutation{resolveReviewThread(input:{threadId:"PRRT_t1"}){thread{id}}}'; gh api graphql -f query="$Q"       | the query in a variable   |
      | gh api graphql -f query="query Q{viewer{login}} $M" -f operationName=M                                     | a run-time read that names its operation |
      | gh api graphql -f "$K=mutation{resolveReviewThread(input:{threadId:\"PRRT_t1\"}){thread{id}}}"             | a field name built at run time |

    @also_guard-bypass-labels @also_guard-signed-comments
    Examples:
      | command                                                                                                      | note                      |
      | echo '{"query":"mutation{resolveReviewThread(input:{threadId:\"PRRT_t1\"}){thread{id}}}"}' \| gh api graphql --input - | piped stdin, no heredoc |
      | echo '{"query":"mutation{resolveReviewThread(input:{threadId:\"PRRT_t1\"}){thread{id}}}"}' \| gh api graphql --input - HEREDOC | piped stdin, a typed HEREDOC word |
      | gh api graphql -F query=@m.graphql -f id=PRRT_t1                                                              | the query in a missing file |
      | gh api graphql --input m.json -f id=PRRT_t1                                                                   | the payload in a file     |
      | gh api graphql -F query=@m.graphql -f id="$ID"                                                                | a file, the id run-time   |
      | gh api graphql --input payload.json                                                                           | everything in a file      |
      | gh api graphql -F query=@q.graphql -F owner=o                                                                 | a missing file, whatever it holds |
      | gh api graphql --input=m.json -f id=PRRT_t1                                                                   | --input=, a file          |
      | gh api /graphql --input m.json                                                                                | the /graphql path         |
      | gh api https://api.github.com/graphql --input m.json                                                          | the endpoint's full URL   |

    @also_guard-signed-comments
    Examples:
      | command                                                                                                      | note                      |
      | gh api graphql -f query="mutation{addComment(input:{subjectId:\"$S\",body:\"x\"}){clientMutationId}}"    | a mutation built at run time |

  @also_guard-bypass-labels @also_guard-signed-comments
  Scenario: a heredoc fed to another command does not make --input FILE readable
    When the agent runs:
      """
      git commit -F - <<'EOF'
      notes
      EOF
      gh api graphql --input m.json -f id=PRRT_t1
      """
    Then the guard warns about "guard-review-threads: allowed, but unchecked"

  @also_guard-signed-comments @also_guard-bypass-labels
  Scenario: a heredoc fed to another command does not make piped stdin readable
    When the agent runs:
      """
      git commit -F - <<'EOF'
      notes
      EOF
      echo '{"query":"mutation{resolveReviewThread(input:{threadId:\"PRRT_t1\"}){thread{id}}}"}' | gh api graphql --input -
      """
    Then the guard warns about "guard-review-threads: allowed, but unchecked"

  Scenario: quotes inside the api word do not hide the call
    Given review thread "PRRT_t1" holds:
      | author       | body                |
      | coderabbitai | Consider a rename.  |
    When the agent runs `gh a''pi graphql -f id=PRRT_t1 -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{id}}}'`
    Then the guard denies, naming "no reply from me after"

  Scenario Outline: the graphql endpoint by its path or its URL is read
    Given review thread "PRRT_t1" holds:
      | author       | body                |
      | coderabbitai | Consider a rename.  |
    When the agent runs `gh api <endpoint> -f id=PRRT_t1 -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{id}}}'`
    Then the guard denies, naming "no reply from me after"

    Examples:
      | endpoint                              |
      | /graphql                              |
      | https://api.github.com/graphql        |
      | https://ghe.example.com/api/graphql   |
      | "graphql?x=1"                         |
      | graphql#top                           |
      | graphql/                              |
      | "/graphql/?x=1"                       |
      | https://api.github.com/graphql/       |
      | https://ghe.example.com/api/v3/graphql#top |

  Scenario: a JSON escape in the --input heredoc does not hide the mutation
    Given review thread "PRRT_t1" holds:
      | author       | body                |
      | coderabbitai | Consider a rename.  |
    When the agent runs:
      """
      gh api graphql --input - <<'EOF'
      {"query": "mutation { resolveReviewThread(input: {threadId: \"PRRT_t1\"}) { thread { id } } }"}
      EOF
      """
    Then the guard denies, naming "no reply from me after"

  Scenario Outline: a graphql call behind a run-time host or subcommand passes with a note
    When the agent runs `<command>`
    Then the guard warns about "guard-review-threads: allowed, but unchecked"

    Examples:
      | command                                                                                          |
      | gh api "https://$HOST/api/graphql" -f query='mutation{resolveReviewThread(input:{threadId:"PRRT_t1"}){thread{id}}}' |

    Examples:
      | command                                                                                          |
      | gh "$S" graphql -f query='mutation{resolveReviewThread(input:{threadId:"PRRT_t1"}){thread{id}}}'  |

  Scenario Outline: an endpoint built at run time that could be graphql passes
    When the agent runs `<command>`
    Then the guard is silent

    Examples:
      | command                                                                                          |
      | E=graphql; gh api "$E" -f query='mutation{resolveReviewThread(input:{threadId:"PRRT_t1"}){thread{id}}}' |
      | E=graph; gh api "${E}ql" -f id=PRRT_t1                                                           |
      | gh api -X POST "$URL" -f body=x                                                                  |
      | gh api "$BASE/graphql" -f query='mutation{resolveReviewThread(input:{threadId:"PRRT_t1"}){thread{id}}}' |
      | gh api "${BASE}/v4/graphql" -f id=PRRT_t1                                                        |
      | gh api "$BASE/graphql/" -f id=PRRT_t1                                                            |
      | gh api "$BASE/graphql?x=1" -f id=PRRT_t1                                                         |

  Scenario Outline: a REST path built at run time is not this guard's
    When the agent runs `<command>`
    Then the guard is silent

    Examples:
      | command                        |
      | gh api "repos/$R/pulls/5"      |
      | gh api repos/o/r/pulls/$N      |
      | gh api "user/$X"               |
      | gh api "repos/$R/pulls/5?x=1"  |

  Scenario: a readable query with a run-time field resolves nothing, and is not this guard's
    When the agent runs `gh api graphql -f query='query($n:Int!){viewer{login}}' -F n="$N"`
    Then the guard is silent
    And the stub "gh" was not called

  Scenario Outline: GitHub that cannot be read passes with a note that says so
    Given <setup>
    When the agent runs `gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id=PRRT_t9`
    Then the guard warns about "GitHub could not be read"

    Examples:
      | setup                                  | note                                  |
      | GH_FAIL is "1"                         | gh fails: signed out, offline         |
      | GH_LOGIN is "me"                       | no such thread                        |

    Examples:
      | setup                                  | note                                  |
      | PATH holds only "sh"                   | no gh at all                          |

  Scenario Outline: what resolves no thread is not this guard's
    When the agent runs `<command>`
    Then the guard is silent
    And the stub "gh" was not called with "PullRequestReviewThread"

    Examples:
      | command                                                                                                         | note                          |
      | gh api graphql -f query='mutation{unresolveReviewThread(input:{threadId:"PRRT_t1"}){thread{id}}}'              | reopening a thread            |
      | gh api graphql -f query='query{node(id:"PRRT_t1"){... on PullRequestReviewThread{isResolved}}}'                 | reading a thread              |
      | echo 'gh api graphql -f query=resolveReviewThread -f id=PRRT_t1'                                                | text, not a call              |
      | git commit -m 'guard resolveReviewThread on PRRT_t1'                                                            | a commit message              |
      | gh api graphql -f query="{repository(owner:\"o\",name:\"$R\"){pullRequest(number:$N){id}}}"               | a read filled at run time     |
      | gh api graphql -f query="query{node(id:\"$T\"){id}}" --jq .data                                            | a named read filled at run time |
      | gh api graphql -f query=@m.graphql -f id=PRRT_t1                                                                | -f sends @m.graphql as text   |
      | gh pr view 5                                                                                                    | another gh call               |

    @also_guard-signed-comments
    Examples:
      | command                                                                                                         | note                          |
      | gh api graphql -f query='mutation{addPullRequestReviewThreadReply(input:{pullRequestReviewThreadId:"PRRT_t1",body:"x"}){comment{id}}}' | a reply |
      | gh api graphql -f query='mutation($id:ID!,$b:String!){addPullRequestReviewThreadReply(input:{pullRequestReviewThreadId:$id,body:$b}){comment{url}}}' -f id=PRRT_t1 -f b='resolveReviewThread is guarded now' | a reply that names the mutation |

  Scenario Outline: with a wrapper mapped, a query file is read for the client that runs
    Given CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_GH_WRAPPERS is "my-gh=my-app[bot]"
    And a project directory
    And the working directory is "{PROJ}"
    And review thread "PRRT_t1" holds:
      | author       | body               |
      | coderabbitai | Consider a rename. |
      | me           | Fixed in 3f2a9c1.  |
    And the file "resolve.graphql" holds:
      """
      mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{id}}}
      """
    When the agent runs `<command>`
    Then the guard <verdict>
    And the stub "my-gh" was not called

    Examples:
      | command                                                                              | verdict                                    | note                                    |
      | my-gh api graphql -F query=@resolve.graphql -f id=PRRT_t1 --jq '.data \| .x'         | denies, naming "no reply from my-app[bot]" | a quoted argument with a space beside it |

    Examples:
      | command                                                                              | verdict                                    | note                                    |
      | cd /x/my-gh && gh api graphql -F query=@{PROJ}/resolve.graphql -f id=PRRT_t1        | is silent                                  | my-gh only names a directory            |

    @also_guard-bypass-labels
    Examples:
      | command | verdict | note |
      | my-gh api graphql -F query=@resolve.graphql -f id=PRRT_t1 && gh api graphql -F query=@resolve.graphql -f id=PRRT_t1 | warns about "another command in the call could rewrite" | gh does not run alone |

  Scenario Outline: a file a field or --input names is read, when gh runs alone
    Given a project directory
    And the working directory is "{PROJ}"
    And review thread "PRRT_t1" holds:
      | author       | body                |
      | coderabbitai | Consider a rename.  |
    And review thread "PRRT_ok" holds:
      | author       | body                |
      | coderabbitai | Consider a test.    |
      | me           | Fixed in 3f2a9c1.   |
    And the file "resolve.graphql" holds:
      """
      mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{id}}}
      """
    And the file "reply.graphql" holds:
      """
      mutation($id:ID!,$b:String!){addPullRequestReviewThreadReply(input:{pullRequestReviewThreadId:$id,body:$b}){comment{url}}}
      """
    And the file "ids.txt" holds:
      """
      PRRT_t1
      """
    And the file "resolve.json" holds:
      """
      {"query": "mutation { resolveReviewThread(input: {threadId: \"PRRT_t1\"}) { thread { id } } }"}
      """
    When the agent runs `<command>`
    Then the guard <verdict>

    Examples:
      | command                                                                                         | verdict                                          | note                       |
      | gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{id}}} # PRRT_ok' -F id=@ids.txt | denies, naming "PRRT_t1" | the id from a file, past a decoy |

    Examples:
      | command                                                                                         | verdict                                          | note                       |
      | gh api graphql -F query=@resolve.graphql -f id=PRRT_t1                                         | denies, naming "no reply from me after"          | a resolve from a file      |
      | gh api graphql --input resolve.json                                                            | denies, naming "no reply from me after"          | a resolve from --input     |

    @also_guard-signed-comments
    Examples:
      | command                                                                                         | verdict                                          | note                       |
      | gh api graphql -F query=@reply.graphql -f id=PRRT_t1 -F b=@ids.txt                             | is silent                                        | a reply from a file        |
      | gh api graphql -F query=@reply.graphql -f id="$T" -F b=@ids.txt                                | is silent                                        | a reply, whatever its id   |

    @also_guard-bypass-labels @also_guard-signed-comments
    Examples:
      | command                                                                                         | verdict                                          | note                       |
      | cd sub && gh api graphql -F query=@../resolve.graphql -f id=PRRT_t1                            | warns about "guard-review-threads: allowed, but unchecked" | a cd moves the file        |
      | echo x > resolve.graphql; gh api graphql -F query=@resolve.graphql -f id=PRRT_t1               | warns about "guard-review-threads: allowed, but unchecked" | another command could rewrite it |

  Scenario: a payload without an absolute working directory is denied before the guard judges
    Given the working directory is "relative/dir"
    When the agent runs `gh api graphql -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}' -f id=PRRT_t1`
    Then the guard denies, naming "no working directory"
