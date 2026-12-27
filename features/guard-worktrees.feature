@python
Feature: guard-worktrees
  Opt-in: the plugin option guard_worktrees turns this guard on (see
  wiring.feature). It keeps a session's git work out of two places that are
  not its own, one Rule below for each, each with its own fixture: a $HOME
  that is itself a worktree, and a linked worktree that belongs to another
  session. Which worktrees count as a session's own is decided by a record
  the guard keeps per session.

  A branch switch in $HOME. For a $HOME that is itself a worktree (yadm, a
  bare-repo setup), a checkout or switch there changes the branch every
  shell and session on the machine sees. Every scenario in that Rule runs
  against a fake $HOME that holds a real .git, so the verdict does not
  depend on the machine's own.

  Why. A session that checks a branch out in a $HOME that is itself a
  worktree leaves it checked out for every shell and session on the machine
  until someone checks the old branch back out. Branch work belongs in a
  worktree. Editing files in $HOME is not touched: the guard fires only on a
  `checkout` or `switch`.

  `yadm`, `vcsh` and `git` are not symmetric. yadm and vcsh hardcode
  `--work-tree=$HOME` into every invocation, so `yadm checkout <branch>` is
  dangerous from any directory, a worktree under $HOME included; any `yadm`
  or `vcsh` `checkout` or `switch`
  that is not a file-restore is a hit, cwd ignored. Plain git touches $HOME's
  worktree only if the repo it discovers from the cwd (or a `-C`, `--git-dir`
  or `--work-tree` target, flag or inline `GIT_DIR=`/`GIT_WORK_TREE=`)
  resolves to $HOME. That is checked by asking git, not by testing whether
  the path sits textually under $HOME: a nested repo under $HOME stops git's
  upward search at its own `.git`, so a prefix check would wrongly deny it.
  `switch` has no file-restore form, so it denies unconditionally.
  `checkout`'s file-restore forms (`checkout -- <file>`, `checkout <ref> --
  <file>`) stay allowed; `-b` and `-B` count as a branch switch; `checkout .`
  is denied too, since it is no pathspec-restore the guard can single out.

  `checkout` or `switch` counts as git's subcommand, past git's global options
  and the repository name vcsh takes; `-C`, `--git-dir` and `--work-tree` are
  read from those options and from the words before the git (an inline
  `GIT_DIR=`, a wrapper's `-C`). So `git commit -m checkout` is no switch, and
  in `git switch -C <branch>` the `-C` creates a branch, naming no directory.
  A quoted path value the shell would not expand is read as if unquoted,
  which only ever adds denials. The command
  can move git before it runs (a `cd` or `pushd`, an exported `GIT_DIR`,
  chained `-C`s, which are cumulative as git applies them); each is followed,
  and a `--git-dir` counts when it is $HOME's repo or any repo whose work tree
  is $HOME. A checkout or switch whose directory cannot be
  resolved (a variable, `cd -`, a stale session cwd) passes with a note.

  Another session's worktree. A session that reaches into a linked git
  worktree that is not its own, in any command or file edit, is told that the
  directory belongs to a session that may be archived under it. Every scenario in that
  Rule runs against a throwaway repository with real linked worktrees,
  because the guard asks git what a path is and nothing is assumed from the
  name.

  A session worked in a sibling worktree with git -C; the owning session
  removed it mid-turn.

  So any path inside a linked worktree other than this session's own gets a
  warning, in any command, read or write; the call runs. The alternatives are all local.
  To inspect a branch, `git log|diff|show <branch>` and `git show
  <branch>:<path>`: every worktree of a repo shares its objects and refs. To
  work on a branch, make your own worktree under the scratchpad (or
  EnterWorktree(name=...) in this repo) and `git merge --ff-only <branch>`
  inside it; recovery advice used to say `git checkout <branch>`, which the
  auto-mode classifier denies outright as irreversible local destruction even
  on a clean tree. If `--ff-only` fails the histories have
  diverged: report it and stop. Worktree hygiene is the user's, not a
  session's. `EnterWorktree(path=...)` gets a warning too: the tool enters
  an existing worktree with no ownership check; `name=...` plus a
  fast-forward merge reaches the same branch in a worktree of your own.

  A worktree a subagent's brief names by its path, or by a path inside it, is
  that subagent's own here: whoever started it handed it that directory. The
  brief is what stands in the subagent's own transcript before its first
  answer; a path in a later message, in the parent's prompt or in another
  subagent's brief hands it nothing. guard-git-work-loss does not count it.

  What counts as foreign: git is asked, nothing is assumed from the path. A
  candidate resolves to a toplevel (`rev-parse --show-toplevel`) that differs
  from this session's own and is a linked worktree (its `.git` is a file, not
  a directory). The second test keeps a plain clone, $HOME and every other
  clone allowed: those are main worktrees, no session's private space.
  Sibling worktrees sit inside the repo root by path
  (`<repo>/.claude/worktrees/<name>`), so a textual "under my toplevel"
  shortcut would wrongly allow exactly the case this exists for; every
  candidate is asked. One exception, measured not assumed (2026-09-30, 187
  denials over 584 sessions, 25 of them this case): a worktree the session
  created under its own scratchpad. A linked worktree whose canonical
  toplevel has a whole path component equal to the payload's session_id is
  this session's own, wherever the scratchpad lives. No session id means
  nothing newly allowed; a bare `/tmp` never qualifies.

  "This session's own" is sticky. The cwd's toplevel alone
  moved: one `cd` into another repository and the session's own linked worktree
  was foreign, the `cd` back denied, its uncommitted work stranded. So each
  session (and each subagent, keyed on the payload's agent_id) keeps a record
  of its own linked toplevels in a per-session file under TMPDIR, named
  `languette-guard-worktrees.<session>[.<agent>]` and apart from any other
  plugin's copy: the arrival a call leaves is consumed exactly once, so with
  one shared file whichever copy ran first would spend it and the other would
  deny the session's new worktree. Own is the cwd's toplevel now plus every
  recorded one. A toplevel is recorded only when reached by a route the guard
  vouches for: the first call of the session; the call after
  EnterWorktree(name=...); a `cd` the guard allowed into a path that did
  not exist yet when checked (`git worktree add X && cd X`); or, at the
  session's next call, the path of a `git worktree add` the guard allowed,
  when nothing stood there at the add and a `.git` file made since the add
  stands there now. Only an add that runs unconditionally counts: not one
  behind `&&`, `||`, a pipe or a keyword, not one in a nested string, not one
  with an option or a word the guard cannot read, and never a path holding a
  control character; any of those records nothing. A cwd reached
  any other way (`cd "$VAR"`) is own while the shell stands in it and is
  never recorded, so an unchecked route cannot be laundered into a lasting
  allow. Each record line carries the inode of the worktree's `.git` file, so
  a worktree removed and re-created at that path by someone else is not
  inherited. A record not owned by this user, or a symlink, is ignored; any
  failure to read or write it leaves the rule exactly as strict as the cwd
  alone.

  A `cd` target is checked whatever its spelling, since a chain of one-name
  `cd <name>` once reached any sibling; within one command the scanner
  follows `cd`, and words resolve against where the shell will be and against
  the payload cwd too (the over-approximation, since a subshell's `cd` does
  not outlive it). The word after `-C` is a path whatever its spelling. Prose
  is not a command: a path mentioned inside a quoted string with whitespace
  stays one unresolvable word, and the scanner queues such a string for a
  nested scan only when its segment could execute it, so a commit message or
  note that names a worktree path passes. Known gap, deliberate: redirection
  targets are not words, so `cmd > /other/worktree/file` is not seen; the
  ordinary routes (a cd, a `-C`, an Edit, a `sed -i`, a `cp`) are all words.
  This is a gate: an unreadable payload is a deny.

  What is own, scenario by scenario. The second Rule also runs the
  session-ownership sequences (a record kept per session and per subagent, a
  scratchpad named by the session id), the other spellings of reaching in,
  and the warning's advice: which worktrees a session counts as its own, and
  what the warning tells it to do instead.

  Rule: a branch switch in a $HOME that is itself a worktree is denied

    Background:
      Given HOME is "{TMP}"
      And a git repository at "{TMP}"
      And the directory "{TMP}/subdir"
      And a git repository at "{TMP}/.claude/worktrees/fake-task"
      And a project directory

    Scenario Outline: a branch switch in $HOME is denied
      Given the working directory is "{TMP}"
      When the agent runs `<command>`
      Then the guard denies

      Examples:
        | command                                          |
        | yadm checkout some-branch                        |
        | git checkout some-branch                         |
        | yadm checkout -b new-branch                      |
        | vcsh dots checkout some-branch                   |
        | vcsh dots switch -c new-branch                   |
        | /usr/bin/vcsh dots checkout some-branch          |
        | yadm checkout -B new-branch                      |
        | echo hi && yadm checkout some-branch             |
        | git switch some-branch                           |
        | git switch -c new-branch                         |
        | git switch -C new-branch                         |
        | git switch some-branch --                        |
        | git checkout some-branch --                      |
        | yadm checkout some-branch --                     |
        | yadm checkout some-branch && ls --               |
        | yadm checkout some-branch # --                   |
        | /usr/bin/yadm checkout some-branch               |
        | ./yadm checkout some-branch                      |
        | /usr/bin/git checkout some-branch                |
        | yadm     checkout    some-branch                 |

      @also_guard-git-work-loss
      Examples:
        | command                                          |
        | yadm checkout .                                  |

    Scenario: the worktree recipe names the branch the remote HEAD names
      Given the working directory is "{TMP}"
      And the tracked file "{TMP}/f.txt" is committed
      And the remote HEAD of "{TMP}" points at "trunk"
      When the agent runs `git checkout some-branch`
      Then the guard denies, naming "worktree add -b <branch> <path> trunk"

    Scenario: the worktree recipe leaves the base to the reader where the remote HEAD's name is not a plain word
      Given the working directory is "{TMP}"
      And the tracked file "{TMP}/f.txt" is committed
      And the remote HEAD of "{TMP}" points at "trunk;x"
      When the agent runs `git checkout some-branch`
      Then the guard denies, naming "worktree add -b <branch> <path> <base>"

    Scenario: the worktree recipe leaves the base to the reader where no remote HEAD names one
      Given the working directory is "{TMP}"
      When the agent runs `git checkout some-branch`
      Then the guard denies, naming "worktree add -b <branch> <path> <base>"
      And the guard denies, naming "(Setting: guard_worktrees_checkout_home.)"

    @awk_only
    Scenario Outline: a branch switch in $HOME follows the guard's option and its checkout-home part
      Given the working directory is "{TMP}"
      And <setting> is "<value>"
      When the agent runs `git switch some-branch`
      Then the guard <verdict>

      Examples:
        | setting                                            | value | verdict   |
        | CLAUDE_PLUGIN_OPTION_GUARD_WORKTREES_CHECKOUT_HOME | true  | denies    |
        | CLAUDE_PLUGIN_OPTION_GUARD_WORKTREES_CHECKOUT_HOME | false | is silent |
        | CLAUDE_PLUGIN_OPTION_GUARD_WORKTREES               | false | is silent |

    # yadm hardcodes --work-tree=$HOME into every invocation, so where it is
    # run from does not matter.
    Scenario Outline: yadm ignores the working directory, so it is denied anywhere
      Given the working directory is "<cwd>"
      When the agent runs `<command>`
      Then the guard denies

      Examples:
        | cwd    | command                          |
        | {PROJ} | yadm checkout some-branch        |
        | /tmp   | yadm checkout some-branch        |
        | {PROJ} | yadm switch some-branch          |
        | /tmp   | vcsh dots checkout some-branch   |
        | {PROJ} | vcsh dots switch some-branch     |
        | /tmp   | sh -c 'yadm checkout some-branch' |

      @also_ask-first @also_deny-always
      Examples:
        | cwd    | command                          |
        | /nonexistent | yadm checkout some-branch  |

    Scenario Outline: plain git reaches $HOME's worktree only if git resolves there
      Given the working directory is "<cwd>"
      When the agent runs `<command>`
      Then the guard denies

      Examples:
        | cwd         | command                                                         |
        | {TMP}/subdir | git checkout some-branch                                       |
        | {PROJ}      | git -C "$HOME" switch some-branch                                |
        | {PROJ}      | git -C "$HOME" checkout some-branch                              |
        | {PROJ}      | git -C $HOME checkout some-branch                                |
        | {PROJ}      | git -C ~ checkout some-branch                                    |
        | {PROJ}      | git -C {TMP} checkout some-branch                                |
        | /tmp        | git --work-tree={TMP} checkout some-branch                       |
        | /tmp        | git --git-dir={TMP}/.git --work-tree={TMP} checkout some-branch  |
        | /tmp        | git --work-tree {TMP} checkout some-branch                       |
        | /tmp        | git --git-dir {TMP}/.git --work-tree {TMP} checkout some-branch  |
        | /tmp        | GIT_DIR={TMP}/.git GIT_WORK_TREE={TMP} git checkout some-branch  |
        | /tmp        | GIT_WORK_TREE={TMP} git checkout some-branch                     |
        | /tmp        | git --namespace=foo --work-tree={TMP} checkout some-branch       |

    # --work-tree names where files land, not which repo git runs in: the repo
    # is still found from the directory, so HEAD in $HOME's repo moves.
    Scenario Outline: --work-tree alone does not pin the repo; the directory still decides
      Given the working directory is "{TMP}"
      When the agent runs `<command>`
      Then the guard denies

      Examples:
        | command                                     |
        | git --work-tree=/tmp checkout some-branch   |
        | git --work-tree /tmp checkout some-branch   |
        | GIT_WORK_TREE=/tmp git checkout some-branch |

    Scenario: --work-tree alone from outside $HOME is allowed
      Given the working directory is "{PROJ}"
      When the agent runs `git --work-tree=/tmp checkout some-branch`
      Then the guard is silent

    # The command can move where git runs before it gets there.
    Scenario Outline: a cd, a chained -C or an exported GIT_DIR that lands in $HOME is denied
      Given the working directory is "{PROJ}"
      When the agent runs `<command>`
      Then the guard denies

      Examples:
        | command                                                                    |
        | cd ~ && git checkout some-branch                                           |
        | cd {TMP}; git switch some-branch                                           |
        | pushd {TMP}/subdir && git checkout some-branch                             |
        | cd && git checkout some-branch                                             |
        | export GIT_DIR={TMP}/.git; git checkout some-branch                        |
        | git -C {TMP}/.claude/worktrees/fake-task -C ../../.. checkout some-branch  |

    # yadm keeps its repo outside $HOME, with core.worktree pointing back at it.
    Scenario: --git-dir to a repo whose work tree is $HOME is denied
      Given a yadm-style repository at "{TMP}/.local/share/yadm/repo.git" whose work tree is "{TMP}"
      And the working directory is "/tmp"
      When the agent runs `git --git-dir={TMP}/.local/share/yadm/repo.git checkout some-branch`
      Then the guard denies

    # Where the guard can't tell which directory git runs in, it says so and
    # lets the call through.
    Scenario Outline: a directory the guard can't resolve passes with a note
      Given the working directory is "<cwd>"
      When the agent runs `<command>`
      Then the guard warns about "guard-worktrees: allowed, but unchecked"

      Examples:
        | cwd          | command                                     |
        | {PROJ}       | cd "$SOMEWHERE" && git checkout some-branch |
        | {PROJ}       | cd - && git checkout some-branch            |
        | {PROJ}       | git -C "$SOMEWHERE" -C sub checkout x       |
        | {PROJ}       | cd "$X" && cd sub && git checkout some-branch |

      @also_ask-first @also_deny-always
      Examples:
        | cwd          | command                                     |
        | /nonexistent | git checkout some-branch                    |

    # A --git-dir or --work-tree that does not resolve pins nothing: it could
    # name $HOME's repo or work tree, so it gets the note like any other
    # directory the guard can't resolve.
    Scenario Outline: a --git-dir or --work-tree that can't be resolved passes with a note
      Given the working directory is "<cwd>"
      When the agent runs `<command>`
      Then the guard warns about "guard-worktrees: allowed, but unchecked"

      Examples:
        | cwd          | command                                                     |
        | {PROJ}       | git --git-dir="$X" checkout some-branch                     |
        | {PROJ}       | git --work-tree="$X" checkout some-branch                   |
        | {PROJ}       | git --work-tree=/nonexistent checkout some-branch           |
        | {PROJ}       | git --git-dir={PROJ}/.git --work-tree="$X" checkout some-branch |
        | {PROJ}       | git --git-dir=nope/.git checkout some-branch                |

      @also_ask-first @also_deny-always
      Examples:
        | cwd          | command                                                     |
        | /nonexistent | git --git-dir=rel/.git checkout some-branch                 |

    # An unread --work-tree says nothing of the repo: git still finds it from the
    # directory, so a known directory is judged. An unread --git-dir hides the repo.
    Scenario Outline: a --work-tree that can't be resolved does not hide a switch in $HOME
      Given the working directory is "{TMP}"
      When the agent runs `<command>`
      Then the guard <verdict>

      Examples:
        | command                                          | verdict                                         |
        | git --work-tree="$X" checkout some-branch        | denies, naming "switches the branch every shell" |
        | git --git-dir="$X" checkout some-branch          | warns about "allowed, but unchecked"             |

    # Git is how every answer here is found: without it nothing is known to be
    # in $HOME.
    Scenario Outline: with no git on PATH a checkout or switch passes
      Given PATH holds only "sh"
      And CLAUDE_PLUGIN_OPTION_GUARD_WORKTREES_FOREIGN is "false"
      And the working directory is "{PROJ}"
      When the agent runs `<command>`
      Then the guard is silent

      Examples:
        | command                          |
        | git checkout some-branch         |
        | git switch some-branch           |
        | git -C {PROJ} checkout -b probe  |

    # A cd replaces the directory git is judged from. The scanner drops
    # subshell parentheses, so the last row is a known false allow; see
    # docs/agent_decisions.md.
    Scenario Outline: a cd away from $HOME is judged from where it lands
      Given the working directory is "{TMP}"
      When the agent runs `<command>`
      Then the guard is silent

      Examples:
        | command                                                     |
        | cd {PROJ} && git checkout some-branch                       |
        | cd {TMP}/.claude/worktrees/fake-task && git switch some-branch |
        | (cd {PROJ}); git checkout some-branch                       |

    # A file restore leaves the branch alone. `switch` has no such form.
    Scenario Outline: a file restore is allowed even in $HOME
      Given the working directory is "{TMP}"
      When the agent runs `<command>`
      Then the guard is silent

      Examples:
        | command                                     |
        | yadm checkout -- .npmrc                     |
        | yadm checkout main -- .npmrc                |
        | yadm checkout -- .npmrc && ls               |
        | vcsh dots checkout -- .npmrc                |

    Scenario Outline: git outside $HOME, and nothing pointing back at it, is allowed
      Given the working directory is "<cwd>"
      When the agent runs `<command>`
      Then the guard is silent

      Examples:
        | cwd                           | command                                              |
        | {PROJ}                        | git checkout some-branch                             |
        | {PROJ}                        | git switch some-branch                               |
        | {PROJ}                        | git -C {PROJ} checkout some-branch                   |
        | /tmp                          | git --git-dir={PROJ}/.git checkout some-branch       |
        | /tmp                          | GIT_DIR={PROJ}/.git git checkout some-branch         |
        | {TMP}/.claude/worktrees/fake-task | git checkout some-branch                         |
        | /tmp                          | cd {TMP}/.claude/worktrees/fake-task && git checkout some-branch |
        | /tmp                          | cd {PROJ} && git checkout some-branch                |
        | {PROJ}                        | git -C {TMP}/.claude/worktrees/fake-task checkout -b probe |
        | {PROJ}                        | git switch -C feature                                |

    # -C already says where the command runs, so a session that happens to sit
    # in $HOME is not judged for a checkout in an unrelated repo.
    Scenario Outline: -C to an unrelated repo is allowed even when the session sits in $HOME
      Given the working directory is "{TMP}"
      When the agent runs `<command>`
      Then the guard is silent

      Examples:
        | command                                 |
        | git -C {PROJ} checkout -b probe         |
        | git -C {PROJ} switch some-branch        |

    Scenario Outline: a command that is not a checkout is allowed
      Given the working directory is "{TMP}"
      When the agent runs `<command>`
      Then the guard is silent

      Examples:
        | command                                  |
        | yadm status                              |
        | vcsh dots status                         |
        | echo 'yadm checkout some-branch'         |
        | git status                               |
        | git commit -m checkout                   |
        | git log --grep switch                    |

  Rule: chezmoi's forced apply, destroy and purge ask

    Background:
      Given HOME is "{TMP}"
      And the directory "{TMP}/subdir"
      And a project directory

    # chezmoi manages $HOME as files, not as a branch, so the checkout-home part
    # asks here rather than denies. The command is read by its shape: chezmoi
    # need not be installed, nor git, and where it runs does not matter.
    #
    # --force makes chezmoi overwrite every file changed in $HOME since it last
    # wrote one, with no prompt; destroy removes a target, its source entry and
    # its state; purge deletes the source directory, uncommitted edits too.
    # `init --one-shot` sets force itself. An unforced apply or update passes:
    # chezmoi prompts before it overwrites a changed target, and with no TTY
    # that prompt fails the run instead of answering itself.
    Scenario Outline: a chezmoi call that overwrites or removes in $HOME asks
      Given the working directory is "<cwd>"
      When the agent runs `<command>`
      Then the guard asks, naming "<named>"

      Examples:
        | cwd      | command                                          | named                        |
        | {TMP}    | chezmoi apply --force                            | `chezmoi apply --force`      |
        | {PROJ}   | chezmoi apply --force                            | `chezmoi apply --force`      |
        | /tmp     | chezmoi apply --force                            | `chezmoi apply --force`      |
        | {TMP}    | chezmoi --force apply                            | `chezmoi apply --force`      |
        | {TMP}    | chezmoi apply --force=true                       | `chezmoi apply --force`      |
        | {TMP}    | chezmoi apply --force --force=false --force=1    | `chezmoi apply --force`      |
        | {TMP}    | chezmoi apply -v --force ~/.bashrc               | `chezmoi apply --force`      |
        | {TMP}    | chezmoi -S ~/dots --force apply                  | `chezmoi apply --force`      |
        | {TMP}    | chezmoi --source=~/dots apply --force            | `chezmoi apply --force`      |
        | {TMP}    | chezmoi update --force                           | `chezmoi update --force`     |
        | {TMP}    | chezmoi update --apply=true --force              | `chezmoi update --force`     |
        | {TMP}    | chezmoi init --apply --force user/dots           | `chezmoi init --force`       |
        | {TMP}    | chezmoi init -a --force user/dots                | `chezmoi init --force`       |
        | {TMP}    | chezmoi init --one-shot user/dots                | `chezmoi init --force`       |
        | {TMP}    | chezmoi destroy ~/.bashrc                        | `chezmoi destroy`            |
        | {TMP}    | chezmoi destroy --recursive ~/.config            | `chezmoi destroy`            |
        | {TMP}    | chezmoi destroy --force ~/.bashrc                | `chezmoi destroy`            |
        | {TMP}    | chezmoi purge                                    | `chezmoi purge`              |
        | {TMP}    | chezmoi purge --force                            | `chezmoi purge`              |
        | {TMP}    | /usr/local/bin/chezmoi purge                     | `chezmoi purge`              |
        | {TMP}    | echo hi && chezmoi apply --force                 | `chezmoi apply --force`      |
        | {TMP}    | sh -c 'chezmoi apply --force'                    | `chezmoi apply --force`      |
        | {TMP}    | chezmoi apply --force && chezmoi purge           | `chezmoi purge`              |
        | {TMP}    | chezmoi apply "my dir/x" --force                 | `chezmoi apply --force`      |
        | {TMP}    | chezmoi -S "my dots" apply --force               | `chezmoi apply --force`      |
        | {TMP}    | chezmoi apply "$HOME/My Docs/x" --force          | `chezmoi apply --force`      |
        | {TMP}    | chezmoi destroy "my dir/x"                       | `chezmoi destroy`            |

    Scenario Outline: a chezmoi call that changes nothing in $HOME, or only after a prompt, passes
      Given the working directory is "{TMP}"
      When the agent runs `<command>`
      Then the guard is silent

      Examples:
        | command                                          |
        | chezmoi apply                                    |
        | chezmoi apply -v ~/.bashrc                       |
        | chezmoi apply --dry-run --verbose                |
        | chezmoi apply --force=false                      |
        | chezmoi apply --force --force=false              |
        | chezmoi apply -- --force                         |
        | chezmoi update                                   |
        | chezmoi update --apply=false --force             |
        | chezmoi init user/dots                           |
        | chezmoi init --apply user/dots                   |
        | chezmoi init --force user/dots                   |
        | chezmoi diff --force                             |
        | chezmoi status                                   |
        | chezmoi add ~/.bashrc                            |
        | chezmoi managed                                  |
        | chezmoi cd                                       |
        | chezmoi data                                     |
        | echo 'chezmoi apply --force'                     |
        | echo chezmoi purge                               |
        | git commit -m 'chezmoi destroy'                  |
        | notchezmoi apply --force                         |

    Scenario: a chezmoi ask is a deny where the user cannot be asked
      Given the working directory is "{TMP}"
      And the permission mode is "dontAsk"
      When the agent runs `chezmoi apply --force`
      Then the guard denies

    @awk_only
    Scenario Outline: a chezmoi ask follows the guard's option and its checkout-home part
      Given the working directory is "{TMP}"
      And <setting> is "<value>"
      When the agent runs `chezmoi purge`
      Then the guard <verdict>

      Examples:
        | setting                                            | value | verdict   |
        | CLAUDE_PLUGIN_OPTION_GUARD_WORKTREES_CHECKOUT_HOME | true  | asks      |
        | CLAUDE_PLUGIN_OPTION_GUARD_WORKTREES_CHECKOUT_HOME | false | is silent |
        | CLAUDE_PLUGIN_OPTION_GUARD_WORKTREES               | false | is silent |

    Scenario: a chezmoi ask and a branch switch in one command is the switch's deny
      Given the working directory is "{TMP}"
      And a git repository at "{TMP}"
      When the agent runs `chezmoi purge && git switch some-branch`
      Then the guard denies

  Rule: rcm's forced rcup and rcdn, dotbot's config, homeshick's forced link and home-manager's switch and uninstall ask

    Background:
      Given HOME is "{TMP}"
      And the directory "{TMP}/subdir"
      And a project directory

    # The same ask as chezmoi's, from one table of rows (program, verb, flags).
    # Each is read by its shape; the program need not be installed.
    #
    # rcup -f replaces existing files without asking; rcdn removes everything
    # rcup installed. homeshick link --force replaces what a castle conflicts
    # with. dotbot's `force`, `relink` and `clean` are keys in the config that
    # -c names, which the command never shows, so a call that applies a config
    # asks. home-manager switch swaps the managed files for links into the
    # read-only Nix store and uninstall removes them. A dry run, help and the
    # unforced rcup and homeshick link (which prompt) pass.
    Scenario Outline: a dotfile-manager call that overwrites or removes in $HOME asks
      Given the working directory is "<cwd>"
      When the agent runs `<command>`
      Then the guard asks, naming "<named>"

      Examples:
        | cwd      | command                                          | named                        |
        | {TMP}    | rcup -f                                          | `rcup -f`                    |
        | {PROJ}   | rcup -f                                          | `rcup -f`                    |
        | /tmp     | rcup -f                                          | `rcup -f`                    |
        | {TMP}    | rcup -fv                                         | `rcup -f`                    |
        | {TMP}    | rcup -v -f -d ~/dots                             | `rcup -f`                    |
        | {TMP}    | rcup -d ~/dots -f                                | `rcup -f`                    |
        | {TMP}    | rcup -fd ~/dots                                  | `rcup -f`                    |
        | {TMP}    | rcup -f ~/.bashrc                                | `rcup -f`                    |
        | {TMP}    | /usr/bin/rcup -f                                 | `rcup -f`                    |
        | {TMP}    | rcdn                                             | `rcdn`                       |
        | {TMP}    | rcdn -v                                          | `rcdn`                       |
        | {TMP}    | rcdn -d ~/dots -t vim                            | `rcdn`                       |
        | {TMP}    | homeshick link castle --force                    | `homeshick link --force`     |
        | {TMP}    | homeshick symlink castle --force                 | `homeshick symlink --force`  |
        | {TMP}    | homeshick --force link castle                    | `homeshick link --force`     |
        | {TMP}    | homeshick link -f castle                         | `homeshick link -f`          |
        | {TMP}    | homeshick link castle --forc                     | `homeshick link --force`     |
        | {TMP}    | dotbot -c install.conf.yaml                      | `dotbot -c`                  |
        | {TMP}    | dotbot -d ~/dots -c install.conf.yaml            | `dotbot -c`                  |
        | {TMP}    | dotbot -cinstall.conf.yaml                       | `dotbot -c`                  |
        | {TMP}    | dotbot --config-file install.conf.yaml           | `dotbot --config-file`       |
        | {TMP}    | dotbot --config=install.conf.yaml                | `dotbot --config-file`       |
        | {TMP}    | ~/dots/dotbot/bin/dotbot -c install.conf.yaml    | `dotbot -c`                  |
        | {TMP}    | home-manager switch                              | `home-manager switch`        |
        | {TMP}    | home-manager switch --flake ~/dots#me            | `home-manager switch`        |
        | {TMP}    | home-manager --flake ~/dots switch               | `home-manager switch`        |
        | {TMP}    | home-manager -b bak switch                       | `home-manager switch`        |
        | {TMP}    | home-manager --option cores 4 switch             | `home-manager switch`        |
        | {TMP}    | home-manager uninstall                           | `home-manager uninstall`     |
        | {TMP}    | home-manager --builders x switch                 | `home-manager switch`        |
        | {TMP}    | home-manager --extra-substituters u switch       | `home-manager switch`        |
        | {TMP}    | home-manager --max-silent-time 5 switch         | `home-manager switch`        |
        | {TMP}    | home-manager -b switch                           | `home-manager switch`        |
        | {TMP}    | home-manager switch --dry                        | `home-manager switch`        |
        | {TMP}    | homeshick --unlisted x link castle --force       | `homeshick link --force`     |
        | {TMP}    | dotbot --version rcup -f                         | `rcup -f`                    |
        | {TMP}    | echo hi && rcdn                                  | `rcdn`                       |
        | {TMP}    | sh -c 'rcup -f'                                  | `rcup -f`                    |
        | {TMP}    | rcup -f && home-manager uninstall                | `home-manager uninstall`     |

    Scenario Outline: a dotfile-manager call that changes nothing in $HOME, or only after a prompt, passes
      Given the working directory is "{TMP}"
      When the agent runs `<command>`
      Then the guard is silent

      Examples:
        | command                                          |
        | rcup                                             |
        | rcup -v                                          |
        | rcup -d f                                        |
        | rcup -t f                                        |
        | rcup -fg                                         |
        | rcup -- -f                                       |
        | rcdn -h                                          |
        | rcdn -V                                          |
        | rcdn -g                                          |
        | lsrc                                             |
        | mkrc ~/.bashrc                                   |
        | homeshick link castle                            |
        | homeshick --force pull castle                    |
        | homeshick list                                   |
        | homeshick link -- --force                        |
        | dotbot --version                                 |
        | dotbot -h                                        |
        | dotbot -d ~/dots                                 |
        | home-manager build                               |
        | home-manager generations                         |
        | home-manager packages                            |
        | home-manager switch --dry-run                    |
        | home-manager switch -n                           |
        | home-manager uninstall -n                        |
        | home-manager --help                              |
        | echo 'rcup -f'                                   |
        | echo rcdn                                        |
        | which rcdn                                       |
        | man rcdn                                         |
        | git commit -m 'home-manager switch'              |
        | notrcdn                                          |
        | dotbot-helper -c x                               |

    Scenario: a dotfile-manager ask is a deny where the user cannot be asked
      Given the working directory is "{TMP}"
      And the permission mode is "dontAsk"
      When the agent runs `rcup -f`
      Then the guard denies

    Scenario: two dotfile-manager asks in one command give one ask naming both
      Given the working directory is "{TMP}"
      When the agent runs `rcup -f && chezmoi purge`
      Then the guard asks, naming "`rcup -f`"
      And the guard asks, naming "`chezmoi purge`"

    # A valued option the table lacks would hide the verb if it were read by position, so the
    # verb is any word before a bare --; a value spelled like it asks, the cost of failing closed.
    # home-manager's script matches options exactly, so --dry is no --dry-run.
    Scenario: a chezmoi ask and a dotfile-manager ask in one command say both hazards
      Given the working directory is "{TMP}"
      When the agent runs `chezmoi apply --force && rcdn`
      Then the guard asks, naming "`chezmoi apply --force`"
      And the guard asks, naming "`rcdn`"
      And the guard asks, naming "chezmoi's own prompt"
      And the guard asks, naming "rcdn and home-manager uninstall remove"

    Scenario: a dotfile-manager ask and a branch switch in one command is the switch's deny
      Given the working directory is "{TMP}"
      And a git repository at "{TMP}"
      When the agent runs `rcdn && git switch some-branch`
      Then the guard denies

  Rule: a reach into a linked worktree that is not the session's own gets a warning

    Background:
      Given a git repository at "{TMP}/repo"
      And a linked worktree "{TMP}/repo/.claude/worktrees/mine" of the repository at "{TMP}/repo"
      And a linked worktree "{TMP}/repo/.claude/worktrees/theirs" of the repository at "{TMP}/repo"
      And the directory "{TMP}/repo/.claude/worktrees/theirs/sub"
      And a git repository at "{TMP}/other-clone"
      And the session has a transcript
      And the working directory is "{TMP}/repo/.claude/worktrees/mine"

    @awk_only
    Scenario Outline: reaching into another worktree follows the foreign part's setting
      Given CLAUDE_PLUGIN_OPTION_GUARD_WORKTREES_FOREIGN is "<value>"
      When the agent runs `git -C ../theirs status`
      Then the guard <verdict>

      Examples:
        | value | verdict   |
        | true  | warns about "a git worktree this session does not own" |
        | false | is silent |

    Scenario Outline: reaching into another worktree gets a warning
      When the agent runs `<command>`
      Then the guard warns about "a git worktree this session does not own"

      Examples:
        | command                                              |
        | git -C {TMP}/repo/.claude/worktrees/theirs status    |
        | git -C {TMP}/repo/.claude/worktrees/theirs/sub log   |
        | git -C ../theirs status                              |
        | cd {TMP}/repo/.claude/worktrees/theirs && ls         |
        | git --work-tree={TMP}/repo/.claude/worktrees/theirs status |
        | cat {TMP}/repo/.claude/worktrees/theirs/sub/f.txt    |
        | sh -c "cd {TMP}/repo/.claude/worktrees/theirs && ls" |

    Scenario: a .. after a directory that does not exist cannot be resolved, and passes
      When the agent runs `cd {TMP}/repo/.claude/worktrees/nope/../theirs && ls`
      Then the guard is silent
      When the agent calls tool "Write" with input `{"file_path": "{TMP}/repo/.claude/worktrees/nope/../theirs/f.txt", "content": "x"}`
      Then the guard is silent

    Scenario Outline: what is not a private working directory is allowed
      When the agent runs `<command>`
      Then the guard is silent

      Examples:
        | command                                                      |
        | git -C {TMP}/repo status                                     |
        | git -C {TMP}/other-clone status                              |
        | git -C {TMP}/repo/.claude/worktrees/mine status              |
        | git show theirs:sub/f.txt                                    |
        | git log origin/main                                          |
        | ls {TMP}/repo/.claude/worktrees/                             |

    Scenario: a file edit into another worktree gets a warning, into one's own does not
      When the agent calls tool "Edit" with input `{"file_path": "{TMP}/repo/.claude/worktrees/theirs/sub/f.txt"}`
      Then the guard warns about "a git worktree this session does not own"
      When the agent calls tool "Edit" with input `{"file_path": "{TMP}/repo/.claude/worktrees/mine/f.txt"}`
      Then the guard is silent

    Scenario: EnterWorktree by path gets a warning, by name does not
      When the agent calls tool "EnterWorktree" with input `{"path": "{TMP}/repo/.claude/worktrees/mine"}`
      Then the guard warns about "EnterWorktree(path=...)"
      When the agent calls tool "EnterWorktree" with input `{"name": "fresh"}`
      Then the guard is silent

    Scenario: a worktree under the session's own scratchpad is its own
      Given the session is "aaaaaaaa-1111-4222-8333-444444444444"
      And a linked worktree "{TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt" of the repository at "{TMP}/repo"
      When the agent runs `git -C {TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt status`
      Then the guard is silent

    Scenario: another session's scratchpad worktree gets a warning
      Given a linked worktree "{TMP}/scratch/claude-tmpdir/claude-1000/proj/bbbbbbbb-1111-4222-8333-444444444444/scratchpad/wt" of the repository at "{TMP}/repo"
      When the agent runs `git -C {TMP}/scratch/claude-tmpdir/claude-1000/proj/bbbbbbbb-1111-4222-8333-444444444444/scratchpad/wt status`
      Then the guard warns about "a git worktree this session does not own"

    # Couplings are optional: the scratchpad comes from CLAUDE_CODE_TMPDIR, then
    # TMPDIR, then the state-dir fallback.
    Scenario: the warning names the recipe, with the scratchpad from CLAUDE_CODE_TMPDIR
      Given the session is "aaaaaaaa-1111-4222-8333-444444444444"
      And the directory "{TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad"
      And CLAUDE_CODE_TMPDIR is "{TMP}/scratch/claude-tmpdir"
      When the agent runs `git -C {TMP}/repo/.claude/worktrees/theirs status`
      Then the guard warns about "git --git-dir={TMP}/repo/.git worktree add {TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/<name>"

    # One cd into another repo must not warn on every later
    # call naming the session's own worktree, even the cd back.
    Scenario: a cd elsewhere does not lock the session out of its own worktree
      Given the session is "s455"
      When the agent runs `git status`
      And the working directory is "{TMP}/other-clone"
      And the agent runs `git -C {TMP}/repo/.claude/worktrees/mine status`
      Then the guard is silent
      When the agent runs `cd {TMP}/repo/.claude/worktrees/mine`
      Then the guard is silent

    Scenario: after that cd, a sibling is still foreign
      Given the session is "s455"
      When the agent runs `git status`
      And the working directory is "{TMP}/other-clone"
      And the agent runs `git -C {TMP}/repo/.claude/worktrees/theirs status`
      Then the guard warns about "a git worktree this session does not own"

    # Scar, second half: a cd of one path component was never checked,
    # so a chain of them reached any sibling unseen.
    Scenario Outline: a one-component cd is checked like any other
      Given the working directory is "<cwd>"
      When the agent runs `<command>`
      Then the guard warns about "a git worktree this session does not own"

      Examples:
        | cwd                                | command                                    |
        | {TMP}/repo/.claude/worktrees       | cd theirs                                  |
        | {TMP}/repo/.claude/worktrees       | pushd theirs                               |
        | {TMP}/repo/.claude/worktrees       | git -C theirs status                       |
        | {TMP}/repo                         | cd .claude && cd worktrees && cd theirs    |
        | {TMP}/repo/.claude/worktrees/mine  | cd .. && cat theirs/sub/f.txt              |

    Scenario Outline: a one-component cd that stays out of other worktrees is allowed
      Given the working directory is "<cwd>"
      When the agent runs `<command>`
      Then the guard is silent

      Examples:
        | cwd                                | command                       |
        | {TMP}/repo                         | cd .claude                    |
        | {TMP}/repo/.claude/worktrees/mine  | cd                            |
        | {TMP}/repo/.claude/worktrees/mine  | cd mine                       |
        | {TMP}/repo/.claude/worktrees       | git commit -m "cd theirs"     |

    # A payload with no cwd is broken, and denied; a $HOME that does not resolve
    # only leaves nothing to compare a path with.
    Scenario: a payload with no working directory is denied
      When the payload is:
        """
        {"tool_name": "Bash", "tool_input": {"command": "ls"}, "session_id": "s1"}
        """
      Then the guard denies, naming "no working directory"

    Scenario Outline: a $HOME that does not resolve passes
      Given HOME is "<home>"
      When the agent runs `ls`
      Then the guard is silent

      Examples:
        | home         |
        | /nonexistent |

      @also_ask-first @also_deny-always
      Examples:
        | home         |
        |              |

    # --- other ways of reaching in ------------------------------------------------

    Scenario Outline: other ways of reaching into another worktree get a warning
      When the agent runs `<command>`
      Then the guard warns about "a git worktree this session does not own"

      Examples:
        | command                                                           |
        | GIT_WORK_TREE={TMP}/repo/.claude/worktrees/theirs git status      |
        | sed -i s/a/b/ {TMP}/repo/.claude/worktrees/theirs/sub/f.txt       |
        | echo hi \| tee {TMP}/repo/.claude/worktrees/theirs/sub/new.txt    |
        | git worktree remove {TMP}/repo/.claude/worktrees/theirs           |

    Scenario Outline: the verdict does not depend on where the shell stands
      Given the working directory is "<cwd>"
      When the agent runs `git -C {TMP}/repo/.claude/worktrees/theirs status`
      Then the guard warns about "a git worktree this session does not own"

      Examples:
        | cwd                |
        | {TMP}/repo         |
        | {TMP}/other-clone  |
        | /tmp               |

    Scenario: a path holding a control character still gives a warning
      Given the directory "{TMP}/repo/.claude/worktrees/theirs/tab	dir"
      When the agent runs `ls '{TMP}/repo/.claude/worktrees/theirs/tab	dir'`
      Then the guard warns about "a git worktree this session does not own"

    Scenario Outline: a file tool into another worktree gets a warning, into one's own does not
      When the agent calls tool "<tool>" with input `{"file_path": "{TMP}/repo/.claude/worktrees/theirs/sub/f.txt"}`
      Then the guard warns about "a git worktree this session does not own"
      When the agent calls tool "<tool>" with input `{"file_path": "{TMP}/repo/.claude/worktrees/mine/f.txt"}`
      Then the guard is silent

      Examples:
        | tool      |
        | Write     |
        | MultiEdit |

    Scenario: NotebookEdit into another worktree gets a warning
      When the agent calls tool "NotebookEdit" with input `{"notebook_path": "{TMP}/repo/.claude/worktrees/theirs/sub/nb.ipynb"}`
      Then the guard warns about "a git worktree this session does not own"

    Scenario: a tool this guard does not gate is not judged
      When the agent calls tool "Read" with input `{"file_path": "{TMP}/repo/.claude/worktrees/theirs/sub/f.txt"}`
      Then the guard is silent

    Scenario Outline: a one-component cd is checked whatever its flavour
      Given the working directory is "{TMP}/repo/.claude/worktrees"
      When the agent runs `<command>`
      Then the guard warns about "a git worktree this session does not own"

      Examples:
        | command                  |
        | cd -P theirs && ls       |
        | sh -c "cd theirs && ls"  |

    # --- the warning's advice --------------------------------------------------------

    Scenario: EnterWorktree by path is warned about, with a fast-forward as the way to work on a branch
      When the agent calls tool "EnterWorktree" with input `{"path": "{TMP}/repo/.claude/worktrees/theirs"}`
      Then the guard warns about "git merge --ff-only <branch>"
      And the guard warns, not naming "git checkout <branch>"
      And the guard warns about "(Setting: guard_worktrees_foreign.)"

    # A worktree the session's own `git worktree add` made is its own with no cd
    # in the same command (the add scenarios below), so the advice does not ask for one.
    Scenario: the warning advises the fast-forward, and says which self-made worktrees are its own
      When the agent runs `git -C {TMP}/repo/.claude/worktrees/theirs status`
      Then the guard warns about "git merge --ff-only theirs"
      And the guard warns about "making it with a `git worktree add` of your own"
      And the guard warns, not naming "also `cd`s into it"

    Scenario: an unreadable payload is a deny
      When the payload is:
        """
        not json at all
        """
      Then the guard denies

    # --- allowed: no private working directory named -----------------------------

    Scenario Outline: what names no other worktree is allowed
      When the agent runs `<command>`
      Then the guard is silent

      Examples:
        | command                                                 |
        | git log main..theirs                                    |
        | git status --porcelain                                  |
        | cat README.md                                           |
        | cat {TMP}/repo/.claude/worktrees/mine/nothing-here.txt  |
        | git -C "$SOME_DIR" status                               |
        | ls {TMP}/repo/.claude/worktrees/*/                      |
        | cd {TMP}/other-clone                                    |

    Scenario Outline: prose that mentions another worktree's path is not a command
      When the agent runs `<command>`
      Then the guard is silent

      Examples:
        | command                                                                     |
        | git commit -m "worktree {TMP}/repo/.claude/worktrees/theirs is stale"       |
        | echo "see {TMP}/repo/.claude/worktrees/theirs for the old work"             |

      @also_guard-signed-comments
      Examples:
        | command                                                                     |
        | gh issue comment 1 -b "old work is in {TMP}/repo/.claude/worktrees/theirs"  |

    Scenario: cd - names no path, so it is allowed
      When the agent runs `cd -`
      Then the guard is silent

    # --- a worktree under the session's own scratchpad ---------------------------

    Scenario Outline: the session id in the payload decides which scratchpad worktree is its own
      Given the session is "<session>"
      And a linked worktree "{TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt" of the repository at "{TMP}/repo"
      And a linked worktree "{TMP}/scratch/claude-tmpdir/claude-1000/proj/xaaaaaaaa-1111-4222-8333-444444444444/scratchpad/wtx" of the repository at "{TMP}/repo"
      And the working directory is "<cwd>"
      When the agent runs `<command>`
      Then the guard <verdict>

      Examples:
        | session                              | cwd                               | command                                                                                                         | verdict   |
        | aaaaaaaa-1111-4222-8333-444444444444 | {TMP}/repo/.claude/worktrees/mine | cat {TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt/f.txt      | is silent |
        | aaaaaaaa-1111-4222-8333-444444444444 | {TMP}/repo/.claude/worktrees/mine | cd {TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt && git log  | is silent |
        | aaaaaaaa-1111-4222-8333-444444444444 | {TMP}/repo                        | git -C {TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt status  | is silent |
        | bbbbbbbb-1111-4222-8333-444444444444 | {TMP}/repo/.claude/worktrees/mine | git -C {TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt status  | warns about "a git worktree this session does not own" |
        | aaaaaaaa-1111-4222-8333-444444444444 | {TMP}/repo/.claude/worktrees/mine | git -C {TMP}/scratch/claude-tmpdir/claude-1000/proj/xaaaaaaaa-1111-4222-8333-444444444444/scratchpad/wtx status | warns about "a git worktree this session does not own" |
        | aaaaaaaa-1111-4222-8333-444444444444 | {TMP}/repo/.claude/worktrees/mine | git -C {TMP}/repo/.claude/worktrees/theirs status                                                              | warns about "a git worktree this session does not own" |

    Scenario: with no session id in the payload, a scratchpad worktree is foreign
      Given the payload carries no session id
      And a linked worktree "{TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt" of the repository at "{TMP}/repo"
      When the agent runs `git -C {TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt status`
      Then the guard warns about "a git worktree this session does not own"

    Scenario: TMPDIR naming the scratchpad does not stand in for the session id
      Given the payload carries no session id
      And a linked worktree "{TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt" of the repository at "{TMP}/repo"
      And TMPDIR is "{TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad"
      When the agent runs `git -C {TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt status`
      Then the guard warns about "a git worktree this session does not own"

    Scenario: the id in the payload allows its worktree whatever TMPDIR is
      Given the session is "aaaaaaaa-1111-4222-8333-444444444444"
      And a linked worktree "{TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt" of the repository at "{TMP}/repo"
      And the directory "{TMP}/plain-tmp"
      And TMPDIR is "{TMP}/plain-tmp"
      When the agent runs `git -C {TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt status`
      Then the guard is silent

    Scenario Outline: a file tool in a scratchpad worktree follows the session id
      Given the session is "aaaaaaaa-1111-4222-8333-444444444444"
      And a linked worktree "{TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt" of the repository at "{TMP}/repo"
      And a linked worktree "{TMP}/scratch/claude-tmpdir/claude-1000/proj/bbbbbbbb-1111-4222-8333-444444444444/scratchpad/wtb" of the repository at "{TMP}/repo"
      When the agent calls tool "<tool>" with input `{"file_path": "{TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt/file.txt"}`
      Then the guard is silent
      When the agent calls tool "<tool>" with input `{"file_path": "{TMP}/scratch/claude-tmpdir/claude-1000/proj/bbbbbbbb-1111-4222-8333-444444444444/scratchpad/wtb/file.txt"}`
      Then the guard warns about "a git worktree this session does not own"

      Examples:
        | tool  |
        | Edit  |
        | Write |

    Scenario: EnterWorktree by path gets a warning even for the session's own scratchpad worktree
      Given the session is "aaaaaaaa-1111-4222-8333-444444444444"
      And a linked worktree "{TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt" of the repository at "{TMP}/repo"
      When the agent calls tool "EnterWorktree" with input `{"path": "{TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt"}`
      Then the guard warns about "EnterWorktree(path=...)"

    # --- the recipe the warning prints ----------------------------------------------

    Scenario: following the printed recipe is allowed
      Given the session is "aaaaaaaa-1111-4222-8333-444444444444"
      And the working directory is "/tmp"
      When the agent runs `git --git-dir={TMP}/repo/.git worktree add {TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/fresh-wt && cd {TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/fresh-wt`
      Then the guard is silent

    Scenario: the recipe for a repository whose git dir is not under its work tree names that git dir
      Given the session is "aaaaaaaa-1111-4222-8333-444444444444"
      And the directory "{TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad"
      And CLAUDE_CODE_TMPDIR is "{TMP}/scratch/claude-tmpdir"
      And the directory "{TMP}/yhome"
      And a yadm-style repository at "{TMP}/yadm/repo.git" whose work tree is "{TMP}/yhome"
      And a linked worktree "{TMP}/ywt/theirs" of the repository at "{TMP}/yadm/repo.git"
      When the agent runs `git -C {TMP}/ywt/theirs status`
      Then the guard warns about "git --git-dir={TMP}/yadm/repo.git worktree add {TMP}/scratch/claude-tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/<name>"

    Scenario: with no CLAUDE_CODE_TMPDIR the recipe finds the scratchpad under TMPDIR
      Given the session is "aaaaaaaa-1111-4222-8333-444444444444"
      And TMPDIR is "{TMP}/tmpdir"
      And the directory "{TMP}/tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad"
      And CLAUDE_CODE_TMPDIR is unset
      When the agent runs `git -C {TMP}/repo/.claude/worktrees/theirs status`
      Then the guard warns about "worktree add {TMP}/tmpdir/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/<name>"

    # --- "own" is sticky ----------------------------------------------

    Scenario: a session that left its worktree may reach back into it by every route
      Given the session is "s1"
      When the agent runs `git status`
      And the working directory is "{TMP}/other-clone"
      And the agent runs `cd {TMP}/repo/.claude/worktrees/mine`
      Then the guard is silent
      When the agent runs `git -C {TMP}/repo/.claude/worktrees/mine status`
      Then the guard is silent
      When the agent runs `sed -i s/a/b/ {TMP}/repo/.claude/worktrees/mine/x.txt`
      Then the guard is silent
      When the agent calls tool "Edit" with input `{"file_path": "{TMP}/repo/.claude/worktrees/mine/file.txt"}`
      Then the guard is silent

    Scenario: a one-component cd back home from the worktrees directory is allowed
      Given the session is "s1b"
      When the agent runs `git status`
      And the working directory is "{TMP}/repo/.claude/worktrees"
      And the agent runs `cd mine`
      Then the guard is silent

    Scenario: with no transcript nothing is remembered
      Given the transcript is missing
      When the agent runs `git status`
      And the working directory is "{TMP}/other-clone"
      And the agent runs `git -C {TMP}/repo/.claude/worktrees/mine status`
      Then the guard warns about "a git worktree this session does not own"

    Scenario: a worktree reached by no vouched route is own only while the shell stands in it
      Given the session is "s2"
      When the agent runs `git status`
      And the working directory is "{TMP}/repo/.claude/worktrees/theirs"
      And the agent runs `git -C {TMP}/repo/.claude/worktrees/theirs status`
      Then the guard is silent
      When the working directory is "{TMP}/other-clone"
      And the agent runs `git -C {TMP}/repo/.claude/worktrees/theirs status`
      Then the guard warns about "a git worktree this session does not own"

    Scenario: a worktree the session adds and enters in one command is recorded
      Given the session is "s3"
      When the agent runs `git status`
      And the agent runs `git worktree add -b new3 {TMP}/repo/.claude/worktrees/new3 && cd {TMP}/repo/.claude/worktrees/new3`
      Then the guard is silent
      Given a linked worktree "{TMP}/repo/.claude/worktrees/new3" of the repository at "{TMP}/repo"
      When the working directory is "{TMP}/repo/.claude/worktrees/new3"
      And the agent runs `git status`
      And the working directory is "{TMP}/other-clone"
      And the agent runs `cd {TMP}/repo/.claude/worktrees/new3`
      Then the guard is silent
      When the agent runs `git -C {TMP}/repo/.claude/worktrees/mine status`
      Then the guard is silent

    Scenario Outline: a worktree the session added is its own in a later call
      Given the session is "s7"
      When the agent runs `git status`
      And the working directory is "<from>"
      And the agent runs `<add>`
      Then the guard is silent
      Given a linked worktree "{TMP}/repo/.claude/worktrees/added7" of the repository at "{TMP}/repo"
      When the working directory is "{TMP}/repo/.claude/worktrees/mine"
      And the agent runs `cd ../added7 && git status`
      Then the guard is silent
      When the working directory is "{TMP}/other-clone"
      And the agent runs `git -C {TMP}/repo/.claude/worktrees/added7 status`
      Then the guard is silent
      When the agent calls tool "Edit" with input `{"file_path": "{TMP}/repo/.claude/worktrees/added7/f.txt"}`
      Then the guard is silent
      When the agent runs `git -C {TMP}/repo/.claude/worktrees/theirs status`
      Then the guard warns about "a git worktree this session does not own"

      Examples:
        | from                              | add                                                       |
        | {TMP}/repo/.claude/worktrees/mine | git worktree add ../added7 -b added7                      |
        | {TMP}/other-clone                 | git -C {TMP}/repo worktree add -b added7 .claude/worktrees/added7 |
        | {TMP}/repo/.claude/worktrees/mine | cd ..; git worktree add --detach added7 HEAD              |
        | {TMP}/repo/.claude/worktrees/mine | git worktree add -fb added7 ../added7                     |

    Scenario: a worktree another session added is still foreign
      Given the session is "s8a"
      When the agent runs `git status`
      And the agent runs `git worktree add ../added8 -b added8`
      Then the guard is silent
      Given a linked worktree "{TMP}/repo/.claude/worktrees/added8" of the repository at "{TMP}/repo"
      And the session is "s8b"
      When the agent runs `git status`
      And the agent runs `cd ../added8`
      Then the guard warns about "a git worktree this session does not own"

    Scenario: with no transcript, an added worktree stays foreign
      Given the session is "s9"
      And the transcript is missing
      When the agent runs `git status`
      And the agent runs `git worktree add ../added9 -b added9`
      Then the guard is silent
      Given a linked worktree "{TMP}/repo/.claude/worktrees/added9" of the repository at "{TMP}/repo"
      When the agent runs `cd ../added9`
      Then the guard warns about "a git worktree this session does not own"

    Scenario: an add naming a worktree that already stood there records nothing
      Given the session is "s10"
      When the agent runs `git status`
      And the working directory is "{TMP}/repo/.claude/worktrees"
      And the agent runs `git worktree add -f theirs`
      Then the guard is silent
      When the working directory is "{TMP}/repo/.claude/worktrees/mine"
      And the agent runs `cd ../theirs`
      Then the guard warns about "a git worktree this session does not own"

    Scenario: an add that made nothing by the next call records nothing
      Given the session is "s11"
      When the agent runs `git status`
      And the agent runs `git worktree add ../added11 -b added11`
      Then the guard is silent
      When the agent runs `git status`
      Given a linked worktree "{TMP}/repo/.claude/worktrees/added11" of the repository at "{TMP}/repo"
      When the agent runs `cd ../added11`
      Then the guard warns about "a git worktree this session does not own"

    Scenario Outline: an add that may not run records nothing
      Given the session is "s12"
      When the agent runs `git status`
      And the agent runs `<add>`
      Then the guard <verdict>
      Given a linked worktree "{TMP}/repo/.claude/worktrees/added12" of the repository at "{TMP}/repo"
      When the agent runs `cd ../added12`
      Then the guard warns about "a git worktree this session does not own"

      Examples:
        | add                                                                  | verdict   |
        | git -C ../theirs status && git worktree add ../added12 -b added12    | warns about "a git worktree this session does not own" |
        | git status && git worktree add ../added12 -b added12                 | is silent |
        | false \|\| git worktree add ../added12 -b added12                    | is silent |
        | if true; then git worktree add ../added12 -b added12; fi             | is silent |
        | sh -c "git worktree add ../added12 -b added12"                       | is silent |

    Scenario Outline: an add the guard cannot parse records nothing
      Given the session is "s13"
      When the agent runs `git status`
      And the agent runs `<add>`
      Then the guard is silent
      Given a linked worktree "{TMP}/repo/.claude/worktrees/added13" of the repository at "{TMP}/repo"
      When the agent runs `cd ../added13`
      Then the guard warns about "a git worktree this session does not own"

      Examples:
        | add                                                  |
        | git worktree add --frobnicate ../added13             |
        | git worktree add -fx ../added13                      |
        | git worktree add -b added13 ../added13 HEAD extra    |

    Scenario: an add whose path holds a newline records nothing, not even the part before it
      Given the session is "s14"
      When the agent runs `git status`
      And the agent runs `git worktree add $'../added14\nx' -b added14`
      Then the guard is silent
      Given a linked worktree "{TMP}/repo/.claude/worktrees/added14" of the repository at "{TMP}/repo"
      When the agent runs `cd ../added14`
      Then the guard warns about "a git worktree this session does not own"

    Scenario: a cd that names a sibling which already existed is not recorded
      Given the session is "s3b"
      When the agent runs `git status`
      And the agent runs `cd {TMP}/repo/.claude/worktrees/theirs`
      Then the guard warns about "a git worktree this session does not own"

    Scenario: EnterWorktree by name vouches for the worktree the next call stands in
      Given the session is "s4"
      And a linked worktree "{TMP}/repo/.claude/worktrees/ent4" of the repository at "{TMP}/repo"
      When the agent runs `git status`
      And the agent calls tool "EnterWorktree" with input `{"name": "ent4"}`
      Then the guard is silent
      When the working directory is "{TMP}/repo/.claude/worktrees/ent4"
      And the agent runs `git status`
      And the working directory is "{TMP}/other-clone"
      And the agent runs `git -C {TMP}/repo/.claude/worktrees/ent4 status`
      Then the guard is silent

    Scenario: without the EnterWorktree the same arrival is not vouched for
      Given the session is "s5"
      And a linked worktree "{TMP}/repo/.claude/worktrees/ent4" of the repository at "{TMP}/repo"
      When the agent runs `git status`
      And the working directory is "{TMP}/repo/.claude/worktrees/ent4"
      And the agent runs `git status`
      Then the guard is silent
      When the working directory is "{TMP}/other-clone"
      And the agent runs `git -C {TMP}/repo/.claude/worktrees/ent4 status`
      Then the guard warns about "a git worktree this session does not own"

    Scenario: a subagent keeps a record of its own, apart from its parent's
      Given the session is "s6"
      When the agent runs `git status`
      And the call comes from subagent "agent-1"
      And the working directory is "{TMP}/repo/.claude/worktrees/theirs"
      And the agent runs `git status`
      And the working directory is "{TMP}/other-clone"
      And the agent runs `git -C {TMP}/repo/.claude/worktrees/theirs status`
      Then the guard is silent
      When the agent runs `git -C {TMP}/repo/.claude/worktrees/mine status`
      Then the guard warns about "a git worktree this session does not own"
      When the call comes from the session itself
      And the agent runs `git -C {TMP}/repo/.claude/worktrees/theirs status`
      Then the guard warns about "a git worktree this session does not own"

    # --- a worktree the subagent's brief names --------------------------------------

    Scenario Outline: a worktree the subagent's brief names by path is its own
      Given subagent "agent-1" was briefed in "{TMP}/repo" with "<brief>"
      And the call comes from subagent "agent-1"
      And the working directory is "{TMP}/other-clone"
      When the agent runs `git -C {TMP}/repo/.claude/worktrees/theirs status`
      Then the guard is silent
      When the agent runs `cd {TMP}/repo/.claude/worktrees/theirs && ls`
      Then the guard is silent
      When the agent calls tool "Edit" with input `{"file_path": "{TMP}/repo/.claude/worktrees/theirs/sub/f.txt"}`
      Then the guard is silent
      When the agent calls tool "EnterWorktree" with input `{"path": "{TMP}/repo/.claude/worktrees/theirs"}`
      Then the guard is silent
      When the agent runs `git -C {TMP}/repo/.claude/worktrees/mine status`
      Then the guard warns about "a git worktree this session does not own"

      Examples:
        | brief                                                               |
        | Work in {TMP}/repo/.claude/worktrees/theirs.                        |
        | Your worktree is `{TMP}/repo/.claude/worktrees/theirs/`: stay in it |
        | start --worktree={TMP}/repo/.claude/worktrees/theirs --new x        |
        | Fix {TMP}/repo/.claude/worktrees/theirs/sub/f.txt:12, please        |
        | Work in .claude/worktrees/theirs, not in the main checkout          |

    Scenario Outline: a brief that does not name the worktree by path hands over nothing
      Given a linked worktree "{TMP}/repo/.claude/worktrees/theirs-2" of the repository at "{TMP}/repo"
      And subagent "agent-1" was briefed in "{TMP}/repo" with "<brief>"
      And the call comes from subagent "agent-1"
      And the working directory is "{TMP}/other-clone"
      When the agent runs `git -C {TMP}/repo/.claude/worktrees/theirs status`
      Then the guard warns about "a git worktree this session does not own"

      Examples:
        | brief                                              |
        | Work in {TMP}/repo/.claude/worktrees/theirs-2      |
        | Work on the branch theirs                          |
        | Work in {TMP}/repo                                 |
        | Look through {TMP}/repo/.claude/worktrees/ for it  |

    Scenario: a workflow's subagent is handed the worktree its brief names
      Given subagent "agent-1" of workflow "wf_1" was briefed in "{TMP}/repo" with "Work in {TMP}/repo/.claude/worktrees/theirs"
      And the call comes from subagent "agent-1"
      And the working directory is "{TMP}/other-clone"
      When the agent runs `git -C {TMP}/repo/.claude/worktrees/theirs status`
      Then the guard is silent

    Scenario: a brief is handed to one subagent, not to its parent or a sibling
      Given subagent "agent-1" was briefed in "{TMP}/repo" with "Work in {TMP}/repo/.claude/worktrees/theirs"
      And subagent "agent-2" was briefed in "{TMP}/repo" with "Work on the tests"
      And the working directory is "{TMP}/other-clone"
      When the agent runs `git -C {TMP}/repo/.claude/worktrees/theirs status`
      Then the guard warns about "a git worktree this session does not own"
      When the call comes from subagent "agent-2"
      And the agent runs `git -C {TMP}/repo/.claude/worktrees/theirs status`
      Then the guard warns about "a git worktree this session does not own"

    Scenario: a path in a message after the subagent's first answer is not its brief
      Given subagent "agent-1" was briefed in "{TMP}/repo" with "Work on the tests"
      And the call comes from subagent "agent-1"
      And the working directory is "{TMP}/other-clone"
      When the agent runs `git status`
      Then the guard is silent
      Given subagent "agent-1" is then told "Work in {TMP}/repo/.claude/worktrees/theirs"
      When the agent runs `git -C {TMP}/repo/.claude/worktrees/theirs status`
      Then the guard warns about "a git worktree this session does not own"

  Rule: an unresolved directory is let through with a note only from the session's own worktree or scratchpad

    # Measured over 152 "can't tell which directory" denials: 147 would have
    # run in the session's own worktree or scratchpad, or in a clone or
    # worktree the same command made; 3 reached into another session's
    # worktree; none landed in $HOME or a main checkout. So the deny becomes a
    # note where the session already stands in its own place, and stays
    # everywhere else. Own here is stricter than the foreign control's: a
    # linked worktree the session's record holds, or anything under its
    # scratchpad; a worktree the shell merely stands in is not enough.

    Background:
      Given HOME is "{TMP}"
      And a git repository at "{TMP}"
      And a project directory
      And a git repository at "{TMP}/repo"
      And a linked worktree "{TMP}/repo/.claude/worktrees/mine" of the repository at "{TMP}/repo"
      And a linked worktree "{TMP}/repo/.claude/worktrees/theirs" of the repository at "{TMP}/repo"
      And the session is "aaaaaaaa-1111-4222-8333-444444444444"
      And the directory "{TMP}/scratch/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad"
      And CLAUDE_CODE_TMPDIR is "{TMP}/scratch"
      And the working directory is "{TMP}/repo/.claude/worktrees/mine"

    Scenario Outline: from the session's own recorded worktree, an unresolved directory is allowed with a note
      When the agent runs `git status`
      And the agent runs `<command>`
      Then the guard warns about "allowed, but unchecked"

      Examples:
        | command                                              |
        | cd "$SOMEWHERE" && git checkout some-branch          |
        | git -C "$SOMEWHERE" switch some-branch               |
        | git -C "$(pwd)" switch -c probe                      |
        | cd {TMP}/repo/.claude/worktrees/mine && cd "$X" && git checkout some-branch |
        | cd {TMP}/repo/.claude/worktrees/mine/not-yet && git checkout -b probe |
        | git clone x {TMP}/scratch/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/new && cd {TMP}/scratch/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/new && git checkout some-branch |
        | git -C ~/scratch/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/new switch -c probe |

    Scenario Outline: from under the session's own scratchpad, an unresolved directory is allowed with a note
      Given a linked worktree "{TMP}/scratch/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt" of the repository at "{TMP}/repo"
      And the working directory is "<cwd>"
      When the agent runs `cd "$SOMEWHERE" && git checkout some-branch`
      Then the guard warns about "allowed, but unchecked"

      Examples:
        | cwd                                                                                 |
        | {TMP}/scratch/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad      |
        | {TMP}/scratch/claude-1000/proj/aaaaaaaa-1111-4222-8333-444444444444/scratchpad/wt   |

    Scenario Outline: from $HOME or a main checkout it passes with the note too
      Given the working directory is "<cwd>"
      When the agent runs `git status`
      And the agent runs `<command>`
      Then the guard warns about "can't tell which directory"

      Examples:
        | cwd        | command                                       |
        | {TMP}      | cd "$SOMEWHERE" && git checkout some-branch   |
        | {TMP}      | git -C "$SOMEWHERE" switch some-branch        |
        | {PROJ}     | cd "$SOMEWHERE" && git checkout some-branch   |
        | {TMP}/repo | git -C "$SOMEWHERE" switch some-branch        |

    @also_ask-first @also_deny-always
    Scenario: from a session cwd that does not resolve it passes with the note too
      Given the working directory is "{TMP}/gone"
      When the agent runs `cd "$SOMEWHERE" && git checkout some-branch`
      Then the guard warns about "can't tell which directory"

    # A literal path that does not exist yet is not unresolved: it lands in
    # the nearest directory above it that does, and that is judged. Here
    # HOME is {TMP}, so {TMP}/gone is $HOME's. A `..` through a part that
    # does not exist yet is never judged.
    Scenario Outline: from the own worktree, a path not made yet inside another session's worktree is that worktree's
      When the agent runs `git status`
      And the agent runs `<command>`
      Then the guard warns about "a git worktree this session does not own"

      Examples:
        | command                                                                       |
        | cd {TMP}/repo/.claude/worktrees/theirs/not-yet && git checkout some-branch    |

    Scenario Outline: from the own worktree, a path not made yet passes with the note, wherever it would land
      When the agent runs `git status`
      And the agent runs `<command>`
      Then the guard warns about "can't tell which directory"

      Examples:
        | command                                                                       |
        | cd {TMP}/gone && git checkout some-branch                                     |
        | mkdir -p ~/newdir && cd ~/newdir && git checkout -b probe                     |
        | git -C $HOME/newdir checkout -b probe                                         |
        | git -C ~/newdir switch -c probe                                               |
        | mkdir -p {TMP}/repo/newsub && cd {TMP}/repo/newsub && git checkout -b probe   |
        | git -C {TMP}/repo/newsub checkout -b probe                                    |
        | cd "$X" && cd ~/newdir && git checkout -b probe                               |
        | cd {TMP}/repo/.claude/worktrees/mine/gone/../.. && git checkout -b probe      |

    # Every tilde form is read as the shell reads it: ~user from the user
    # database (the stub answers for languette-owner, whose home is $HOME),
    # ~+ from the directory the word is read in. One the guard can't follow
    # (~- is $OLDPWD, ~N the directory stack, a user the lookup can't find)
    # is never judged.
    Scenario Outline: from the own worktree, a tilde form that lands in $HOME keeps the deny
      Given the stub "getent" is first on PATH
      When the agent runs `git status`
      And the agent runs `<command>`
      Then the guard denies, naming "<why>"

      Examples:
        | command                                                    | why                             |
        | cd ~languette-owner && git checkout -b probe               | switches the branch every shell |
        | cd "$X" && cd ~languette-owner && git checkout -b probe    | switches the branch every shell |

    Scenario Outline: from the own worktree, a tilde form that can't be followed passes with the note
      Given the stub "getent" is first on PATH
      When the agent runs `git status`
      And the agent runs `<command>`
      Then the guard warns about "can't tell which directory"

      Examples:
        | command                                                    |
        | git -C ~languette-owner -C "$X" checkout -b probe          |
        | cd ~languette-owner/newdir && git checkout -b probe        |
        | cd ~nobody-by-this-name/new && git checkout -b probe       |
        | cd ~- && git checkout -b probe                             |
        | cd "$X" && cd ~- && git checkout -b probe                  |
        | git -C "$X" -C ~-/new checkout -b probe                    |
        | cd ~2 && git checkout -b probe                             |
        | cd ~ && git -C ~+/new checkout -b probe                    |

    Scenario Outline: from the own worktree, a tilde form that lands in the own worktree is allowed with a note
      Given the stub "getent" is first on PATH
      When the agent runs `git status`
      And the agent runs `<command>`
      Then the guard warns about "allowed, but unchecked"

      Examples:
        | command                                                                               |
        | cd ~languette-owner/repo/.claude/worktrees/mine/not-yet && git checkout -b probe      |
        | git -C ~+/not-yet checkout -b probe                                                   |

    # A path is judged where it lands when the guard looks; a link, move or
    # copy earlier in the same command can make it land elsewhere by the time
    # the checkout runs. So every cd or -C after one is never judged. A mkdir
    # makes only real directories, where the nearest existing one says.
    Scenario Outline: from the own worktree, a directory after a link, move or copy in the same command passes with the note
      When the agent runs `git status`
      And the agent runs `<command>`
      Then the guard warns about "can't tell which directory"

      Examples:
        | command                                                              |
        | ln -s ~ lnk && cd lnk/new && git checkout -b probe                   |
        | mkdir ~/q && ln -s ~ lnk && cd lnk && git checkout -b probe          |
        | ln -s ~ lnk && git -C lnk checkout -b probe                          |
        | mv ../lnk2 lnk && cd lnk && git checkout -b probe                    |
        | cp -P ../lnk2 lnk && git -C lnk/new checkout -b probe                |
        | git mv old lnk && cd lnk && git checkout -b probe                    |

    Scenario: from the own worktree, a directory a mkdir makes is judged where it lands
      When the agent runs `git status`
      And the agent runs `mkdir -p new/deeper && cd new/deeper && git checkout -b probe`
      Then the guard warns about "allowed, but unchecked"

    Scenario Outline: a directory named for the session outside its scratchpad gets the note
      Given a linked worktree "{TMP}/repo/.claude/worktrees/aaaaaaaa-1111-4222-8333-444444444444" of the repository at "{TMP}/repo"
      And the directory "{TMP}/repo/elsewhere/aaaaaaaa-1111-4222-8333-444444444444/w"
      And the session started in "{TMP}"
      And the working directory is "<cwd>"
      When the agent runs `cd "$X" && git checkout some-branch`
      Then the guard warns about "can't tell which directory"

      Examples:
        | cwd                                                             |
        | {TMP}/repo/.claude/worktrees/aaaaaaaa-1111-4222-8333-444444444444 |
        | {TMP}/repo/elsewhere/aaaaaaaa-1111-4222-8333-444444444444/w     |

    Scenario Outline: from the own worktree, a command that passed through another place passes with the note
      When the agent runs `git status`
      And the agent runs `<command>`
      Then the guard warns about "can't tell which directory"

      Examples:
        | command                                                  |
        | cd ~ && cd "$X" && git checkout some-branch              |
        | cd && git -C "$X" checkout some-branch                   |
        | cd {PROJ} && cd "$X" && git checkout some-branch         |
        | git -C {TMP}/repo -C "$X" checkout some-branch           |
        | cd - && git checkout some-branch                         |

    Scenario: a worktree the session's transcript does not vouch for gets the note
      Given the session started in "{TMP}"
      When the agent runs `cd "$SOMEWHERE" && git checkout some-branch`
      Then the guard warns about "can't tell which directory"
      When the working directory is "{TMP}/repo/.claude/worktrees/theirs"
      And the agent runs `cd "$SOMEWHERE" && git checkout some-branch`
      Then the guard warns about "can't tell which directory"

    Scenario: with no transcript the note is the same
      Given the transcript is missing
      When the agent runs `git status`
      And the agent runs `cd "$SOMEWHERE" && git checkout some-branch`
      Then the guard warns about "can't tell which directory"

    # The three unsafe cases measured: a checkout reaching into another
    # session's worktree, one followed by a force-push. Wherever the path
    # resolves, the foreign control's warning is given too.
    Scenario Outline: a checkout into another session's worktree gets a warning from the own worktree
      When the agent runs `git status`
      And the agent runs `<command>`
      Then the guard warns about "a git worktree this session does not own"

      Examples:
        | command                                                                         |
        | git -C {TMP}/repo/.claude/worktrees/theirs checkout some-branch                 |
        | cd {TMP}/repo/.claude/worktrees/theirs && git checkout some-branch              |
        | W={TMP}/repo/.claude/worktrees/theirs; git -C "$W" checkout some-branch         |

      @also_guard-git-work-loss
      Examples:
        | command                                                                                            |
        | cd {TMP}/repo/.claude/worktrees/theirs && git checkout some-branch && git push --force origin HEAD |

    Scenario: a note does not let a later checkout in $HOME through
      When the agent runs `git status`
      And the agent runs `cd "$X" && git checkout a; cd ~ && git checkout b`
      Then the guard denies, naming "switches the branch every shell"

    Scenario: with the checkout-home part off there is no note
      Given CLAUDE_PLUGIN_OPTION_GUARD_WORKTREES_CHECKOUT_HOME is "false"
      When the agent runs `git status`
      And the agent runs `cd "$SOMEWHERE" && git checkout some-branch`
      Then the guard is silent
