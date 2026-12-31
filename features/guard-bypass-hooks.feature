@python
Feature: guard-bypass-hooks
  A git hook that blocks a commit or push is telling the agent something, and
  skipping the repo's hooks is the user's call, never the agent's. So
  --no-verify on commit, push, merge, pull, rebase and am, -n on commit and
  am, and `git -c core.hooksPath=...` are denied, and run only after the user
  answered an AskUserQuestion with the label "Skip hooks once". One answer
  allows one run. On push -n is --dry-run, and on merge, pull and rebase it is
  --no-stat; those pass. A git wrapper such as yadm or vcsh counts as git; of vcsh's own verbs only
  commit, pull, push, foreach and run (with a git call after them) are read as git, the rest are not.
  A git alias, and core.hooksPath
  set by `git config`, are not seen. Each
  scenario runs in a fresh git repo with CLAUDE_PROJECT_DIR set to it and an
  empty transcript, unless it says otherwise.

  Background:
    Given a project directory
    And the working directory is "{PROJ}"

  Scenario: the reason says whose call it is, what to do instead, and how to ask
    When the agent runs `git push --no-verify`
    Then the guard denies, naming "skips this repo's hooks"
    And the guard denies, naming "AskUserQuestion"
    And the guard denies, naming "Skip hooks once"
    And the guard denies, naming "fix what the blocking hook reported"

  # dontAsk denies AskUserQuestion unseen; bypassPermissions still shows it.
  Scenario Outline: where no one can approve, the deny leaves the run to the user
    Given the permission mode is "<mode>"
    When the agent runs `git push --no-verify`
    Then the guard denies, naming "<says>"

    Examples:
      | mode              | says                                           |
      | dontAsk           | In dontAsk no one is there to approve it       |
      | dontAsk           | the user makes it themselves                   |
      | dontAsk           | Fix what the blocking hook reported            |
      | bypassPermissions | call AskUserQuestion                           |
      | bypassPermissions | No one at the prompt? Don't work around it    |

  Scenario: in dontAsk the deny does not send the agent to AskUserQuestion
    Given the permission mode is "dontAsk"
    When the agent runs `git push --no-verify`
    Then the guard denies, not naming "call AskUserQuestion"

  Scenario Outline: a subagent, which has no AskUserQuestion, is told to hand the call back
    Given the call comes from subagent "a1"
    When the agent runs `git push --no-verify`
    Then the guard denies, <says>

    Examples:
      | says                                               |
      | naming "A subagent can't ask for that approval"    |
      | naming "The session that started you can ask"      |
      | not naming "call AskUserQuestion"                  |

  @also_guard-secrets
  Scenario Outline: a credential in the denied command is not quoted back whole
    When the agent runs `<command>`
    Then the guard denies, naming "git push --no-verify"
    And the guard denies, not naming "<secret>"

    Examples:
      | command                                                           | secret                                       | note           |
      | GH_TOKEN=ghp_WIGVIY73i8FbiZaMfOrZmcKUHMmOPgxrVYyx git push --no-verify | ghp_WIGVIY73i8FbiZaMfOrZmcKUHMmOPgxrVYyx | gitleaks:allow |

  Scenario Outline: skipping the hooks is denied however it is spelled
    When the agent runs `<command>`
    Then the guard denies

    Examples:
      | command                                      | note                                  |
      | git commit --no-verify -m x                  | commit                                |
      | git commit -m x --no-verify                  | flag after the message                |
      | git commit -n -m x                           | -n is --no-verify on commit           |
      | git commit -nm x                             | -n in a cluster                       |
      | git commit -nm"fix bug"                      | a quoted message attached to the cluster |
      | git commit -anm'wip: a b'                    | a quoted message attached to a longer one |
      | git commit -nm"$MSG"                         | the message is unknown, -n is not     |
      | git commit --mess x --no-verify              | flag after an abbreviated --message   |
      | git commit --mess=x --no-verify              | the same, its value attached          |
      | git commit -m "a b" --no-verify              | a quoted message before the flag      |
      | git -C /tmp/repo commit -n -m x              | global option with a value            |
      | git --config-env core.hooksPath=X commit --no-verify | global option with a separate value |
      | git --attr-source HEAD commit -n -m x        | global option with a separate value   |
      | yadm commit -n -m x                          | yadm is git                           |
      | vcsh dots commit -n -m x                     | vcsh is git                           |
      | vcsh run dots git commit --no-verify         | vcsh run, then git                    |
      | git -c "core.hooksPath=/tmp/my hooks" commit -m x | a quoted value holding whitespace |
      | vcsh run dots git -c core.hooksPath=x commit | git options after vcsh run's git      |
      | vcsh dots -c core.hooksPath=x commit -m x    | git options after the repository      |
      | vcsh commit --no-verify                      | vcsh commit runs git commit in every repository |
      | vcsh ci -n -m x                              | ci is vcsh's abbreviation of commit    |
      | vcsh foreach commit --no-verify              | foreach puts git before its arguments, in every repository |
      | vcsh foreach -p commit -n -m x               | -p only prefixes the repository name  |
      | vcsh foreach -c core.hooksPath=x commit      | git options come before the subcommand |
      | vcsh foreach --no-pager commit -n            | a flag option, then the subcommand    |
      | vcsh foreach -g git -c core.hooksPath=x commit | git options after -g's git          |
      | vcsh foreach -g git commit --no-verify       | -g runs the command as it is, here git |
      | vcsh foreach -gp git commit -n -m x          | clustered flags                       |
      | bash -c "git commit -n -m x"                 | bash -c nests                         |
      | git add f && git commit -n -m x              | later in a chain                      |
      | git merge --no-verify feature                | merge                                 |
      | git merge feature --no-verify                | merge, flag last                      |
      | git merge -m x --no-verify feature           | merge, after a message                |
      | git pull --no-verify                         | pull merges                           |
      | git pull --rebase origin main --no-verify    | pull, flag last                       |
      | git rebase --no-verify main                  | rebase                                |
      | git rebase -i --onto main --no-verify topic  | rebase, after a value option          |
      | git am --no-verify fix.patch                 | am                                    |
      | git am -n fix.patch                          | -n is --no-verify on am               |
      | git am -3n fix.patch                         | -n in a cluster on am                 |
      | git -c core.hooksPath=/dev/null commit -m x  | hooks moved away                      |
      | git -c core.hooksPath status                 | a bare key sets it to true            |
      | git -c user.name=x -c core.hooksPath=h merge t | the second -c                       |
      | git -C /tmp/r -c core.hooksPath=h commit -m x | after -C                             |
      | git --config-env=core.hooksPath=HP commit -m x | --config-env, attached              |
      | yadm -c core.hooksPath=x commit -m x         | yadm is git                           |
      | vcsh -c core.hooksPath=x dots commit -m x   | vcsh is git                           |

    @also_guard-sudo
    Examples:
      | command                                      | note                                  |
      | sudo git commit -n -m x                      | sudo                                  |

    Examples:
      | command                                      | note                                  |
      | git push --no-verify                         | the plain case                        |
      | git push origin main --no-verify             | flag after the refspec                |
      | git push --no-verify origin main             | flag before the remote                |
      | git push --no-veri                           | an unambiguous prefix                 |
      | git -c user.name=x push --no-verify          | global -c                             |
      | git --git-dir=/x/.git push --no-verify       | global option with an attached value  |
      | yadm push --no-verify                        | yadm is git                           |
      | vcsh dots push --no-verify                   | vcsh is git                           |
      | vcsh run dots git push --no-verify           | vcsh run, then git                    |
      | /usr/bin/git push --no-verify                | git by path                           |
      | sh -c 'git push --no-verify'                 | sh -c nests                           |
      | env X=1 git push --no-verify                 | env prefix                            |
      | X=1 git push --no-verify                     | assignment prefix                     |
      | timeout 5m git push --no-verify              | timeout wrapper                       |
      | sh -c 'env X=1 git push --no-verify'         | wrapper inside sh -c                  |
      | cd /tmp; git push --no-verify                | later in a ; chain                    |
      | echo git push --no-verify \| sh              | echo into a shell                     |
      | git -c core.hooksPath= push                  | hooks path emptied                    |
      | git -c CORE.HOOKSPATH=x push                 | config keys ignore case               |
      | git --config-env core.hooksPath=HP push      | --config-env, separate                |
      | sh -c 'git -c core.hooksPath=/dev/null push' | sh -c nests                           |

    @also_guard-git-work-loss
    Examples:
      | command                                      | note                                  |
      | git commit -anm x                            | -n in a longer cluster                |

  Scenario Outline: other git commands, and text that merely names the flag, are not skipping hooks
    When the agent runs `<command>`
    Then the guard is silent

    Examples:
      | command                                             | note                                |
      | git push -n                                         | -n is --dry-run on push             |
      | git push -n origin main                             | --dry-run                           |
      | git push --dry-run                                  | spelled out                         |
      | git commit -m "never use --no-verify"               | a message that names the flag       |
      | git commit -m '--no-verify'                         | a message that is the flag          |
      | git commit -m -n                                    | a message that is -n                |
      | git commit -m"do not use -n"                        | an attached message that names -n   |
      | git commit --mess --no-verify                       | --mess is --message, and the flag its value |
      | git commit -uno -m x                                | -u's attached value                 |
      | git commit -S"Jane <jane@example.org>" -m x         | -S's attached value                 |
      | git commit -"$FLAGS"n -m x                          | n may be part of a value            |
      | git commit -m x -m "and git push --no-verify"       | a second message                    |
      | vcsh clone -n url                                   | a vcsh verb is not a git call       |
      | vcsh list-untracked                                 | a vcsh verb is not a git call       |
      | vcsh run dots ls -n                                 | vcsh run of a command that is not git |
      | vcsh pull -n                                        | vcsh pull takes no arguments for git |
      | vcsh init commit --no-verify                        | init is a vcsh verb, not a repository |
      | vcsh foreach git commit -n -m x                     | foreach adds git itself: git git is no commit |
      | vcsh foreach -g ls -n                               | foreach -g of a command that is not git |
      | git commit -F msg.txt                               | message from a file                 |
      | git commit --message=--no-verify                    | attached message                    |
      | git commit --amend --no-edit                        | --no-edit is not --no-verify        |
      | git commit -s -m x                                  | other short flags                   |
      | git merge --no-veri feature                         | --no-verify or --no-verify-signatures: git refuses it |
      | git log --no-verify                                 | not commit or push                  |
      | git status -n                                       | not commit or push                  |
      | echo git push --no-verify                           | echo with no shell                  |
      | grep -rn 'git commit -n' docs                       | grep prose                          |
      | cat hooks/pre-push                                  | cat reads a hook                    |
      | sh -c 'git commit -m "no --no-verify here"'         | a message inside sh -c              |
      | npm run lint --no-verify                            | not git                             |
      | git merge -n feature                                | -n is --no-stat on merge            |
      | git pull -n                                         | -n is --no-stat on pull             |
      | git rebase -n main                                  | -n is --no-stat on rebase           |
      | git merge --no-verify-signatures feature            | a different flag                    |
      | git merge -m --no-verify feature                    | a message that is the flag          |
      | git rebase --exec --no-verify main                  | the --exec value                    |
      | git cherry-pick -n abc123                           | -n is --no-commit                   |
      | git -c core.editor=vim commit -m x                  | another config key                  |
      | git -c core.hooksPathology=1 commit -m x            | a longer key                        |
      | git --config-env=core.editor=ED commit -m x         | --config-env, another key           |
      | git commit -m "git -c core.hooksPath=x push"        | a message that names it             |
      | echo -c core.hooksPath=x                            | not git                             |

    Examples:
      | command                                             | note                                |
      | git push origin main                                | an ordinary push                    |
      | git push -o --no-verify                             | --no-verify is the push option      |

    @also_guard-git-work-loss
    Examples:
      | command                                             | note                                |
      | git commit -am "git commit -n"                      | message in a cluster                |

  Scenario: -n in a cluster that reads the message from a heredoc
    When the agent runs:
      """
      git commit -nF- <<'EOF'
      fix bug
      EOF
      """
    Then the guard denies

  Scenario: a heredoc commit message that names the flag is text
    When the agent runs:
      """
      git commit -F - <<'EOF'
      Do not push with --no-verify; git commit -n skips hooks.
      EOF
      """
    Then the guard is silent

  Scenario: a command substitution heredoc message that names the flag is text
    When the agent runs:
      """
      git commit -m "$(cat <<'EOF'
      docs: explain git push --no-verify
      EOF
      )"
      """
    Then the guard is silent

  Rule: an approval allows one run

    Scenario: approved once
      Given the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `git push --no-verify`?", "header": "Hooks", "multiSelect": false, "options": [{"label": "Skip hooks once", "description": "skip once"}, {"label": "Fix it", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Run `git push --no-verify`?\"=\"Skip hooks once\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `git push --no-verify`
      Then the guard is silent

    Scenario: approved for push, used on commit -n
      Given the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `git push --no-verify`?", "header": "Hooks", "multiSelect": false, "options": [{"label": "Skip hooks once", "description": "skip once"}, {"label": "Fix it", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Run `git push --no-verify`?\"=\"Skip hooks once\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `git commit -n -m x`
      Then the guard is silent

    Scenario: approved, then spent on the first call
      Given the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `git push --no-verify`?", "header": "Hooks", "multiSelect": false, "options": [{"label": "Skip hooks once", "description": "skip once"}, {"label": "Fix it", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Run `git push --no-verify`?\"=\"Skip hooks once\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `git push --no-verify`
      And the agent runs it again
      Then the guard denies, naming "0 unspent"

    Scenario: already spent
      Given the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `git push --no-verify`?", "header": "Hooks", "multiSelect": false, "options": [{"label": "Skip hooks once", "description": "skip once"}, {"label": "Fix it", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Run `git push --no-verify`?\"=\"Skip hooks once\". You can now continue with the user's answers in mind."}]}}
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_R", "name": "Bash", "input": {"command": "git push --no-verify"}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_R", "content": "done"}]}}
        """
      When the agent runs `git push --no-verify`
      Then the guard denies

    Scenario: second approval after the first is spent
      Given the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `git push --no-verify`?", "header": "Hooks", "multiSelect": false, "options": [{"label": "Skip hooks once", "description": "skip once"}, {"label": "Fix it", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Run `git push --no-verify`?\"=\"Skip hooks once\". You can now continue with the user's answers in mind."}]}}
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_B", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `git push --no-verify`?", "header": "Hooks", "multiSelect": false, "options": [{"label": "Skip hooks once", "description": "skip once"}, {"label": "Fix it", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_B", "content": "User has answered your questions: \"Run `git push --no-verify`?\"=\"Skip hooks once\". You can now continue with the user's answers in mind."}]}}
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_R", "name": "Bash", "input": {"command": "git push --no-verify"}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_R", "content": "done"}]}}
        """
      When the agent runs `git push --no-verify`
      Then the guard is silent

    Scenario: user chose another option
      Given the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `git push --no-verify`?", "header": "Hooks", "multiSelect": false, "options": [{"label": "Skip hooks once", "description": "skip once"}, {"label": "Fix it", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Run `git push --no-verify`?\"=\"Fix it\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `git push --no-verify`
      Then the guard denies

    Scenario: label not exact
      Given the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `git push --no-verify`?", "header": "Hooks", "multiSelect": false, "options": [{"label": "Skip hooks once", "description": "skip once"}, {"label": "Fix it", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Run `git push --no-verify`?\"=\"Skip hooks once later\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `git push --no-verify`
      Then the guard denies

    Scenario: a dry run needs no approval and spends none
      Given the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `git push --no-verify`?", "header": "Hooks", "multiSelect": false, "options": [{"label": "Skip hooks once", "description": "skip once"}, {"label": "Fix it", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Run `git push --no-verify`?\"=\"Skip hooks once\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `git push -n`
      And the agent runs `git push --no-verify`
      Then the guard is silent

    Scenario: ask-first's own label approves nothing here
      Given the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `git push --no-verify`?", "header": "Hooks", "multiSelect": false, "options": [{"label": "Skip hooks once", "description": "skip once"}, {"label": "Fix it", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Run `git push --no-verify`?\"=\"Run e2e\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `git push --no-verify`
      Then the guard denies

    Scenario Outline: one approval covers one run
      Given the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `git push --no-verify`?", "header": "Hooks", "multiSelect": false, "options": [{"label": "Skip hooks once", "description": "skip once"}, {"label": "Fix it", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Run `git push --no-verify`?\"=\"Skip hooks once\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `<command>`
      Then the guard <verdict>

      Examples:
        | command                                  | verdict                       |
        | git commit -n -m x && git push --no-verify | denies, naming "2 times"      |
        | git push --no-verify; git push --no-verify | denies                        |
        | git commit -n -m x && git push           | is silent                     |
        | sh -c "git push --no-verify"             | is silent                     |

    Scenario Outline: two runs with two approvals
      Given the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `git push --no-verify`?", "header": "Hooks", "multiSelect": false, "options": [{"label": "Skip hooks once", "description": "skip once"}, {"label": "Fix it", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Run `git push --no-verify`?\"=\"Skip hooks once\". You can now continue with the user's answers in mind."}]}}
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_B", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `git push --no-verify`?", "header": "Hooks", "multiSelect": false, "options": [{"label": "Skip hooks once", "description": "skip once"}, {"label": "Fix it", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_B", "content": "User has answered your questions: \"Run `git push --no-verify`?\"=\"Skip hooks once\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `<command>`
      Then the guard is silent

      Examples:
        | command                                    |
        | git commit -n -m x && git push --no-verify |

    Scenario Outline: a run inside a loop or xargs is denied whatever was approved
      Given the transcript holds:
        """
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_A", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `git push --no-verify`?", "header": "Hooks", "multiSelect": false, "options": [{"label": "Skip hooks once", "description": "skip once"}, {"label": "Fix it", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_A", "content": "User has answered your questions: \"Run `git push --no-verify`?\"=\"Skip hooks once\". You can now continue with the user's answers in mind."}]}}
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_B", "name": "AskUserQuestion", "input": {"questions": [{"question": "Run `git push --no-verify`?", "header": "Hooks", "multiSelect": false, "options": [{"label": "Skip hooks once", "description": "skip once"}, {"label": "Fix it", "description": ""}]}]}}]}}
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_B", "content": "User has answered your questions: \"Run `git push --no-verify`?\"=\"Skip hooks once\". You can now continue with the user's answers in mind."}]}}
        """
      When the agent runs `<command>`
      Then the guard denies, naming "loop"

      Examples:
        | command                                                      |
        | while true; do git commit -n -m x; done                      |

      Examples:
        | command                                                      |
        | for r in a b; do git push --no-verify $r; done              |
        | echo a b \| xargs -n1 git push --no-verify                   |

    Scenario Outline: with the transcript missing, only a skipped hook is denied
      Given the transcript is missing
      When the agent runs `<command>`
      Then the guard <verdict>

      Examples:
        | command              | verdict                                       |
        | git push --no-verify | denies, naming "cannot read the session transcript" |
        | git push             | is silent                                     |
