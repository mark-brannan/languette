@python
Feature: guard-recursive-delete
  Recursive rm and find -delete are denied unless every target is a generated
  directory or the agent's own area. The working directory is {CWD}, a
  directory outside $HOME, unless a scenario says otherwise.

  Why. Recursive rm and find -delete remove whole trees with no undo. Only
  targets Claude may remove pass: the scratchpad, an agent worktree, /tmp,
  or a generated directory that is not a direct child of $HOME or /. A
  target this guard cannot resolve is not known to be the user's, and passes.

  # The README's table under the promise is generated from these rows
  # (python3 tests/readme_table.py). The two known gaps: deletion from inside
  # an interpreter is out of scope, and a script's contents are never read.
  @table
  Scenario Outline: the promise, as the README's table shows it
    When the agent runs `<command>`
    Then the guard <verdict>

    Examples:
      | command                             | verdict                                           | why                              |
      | rm -rf build                        | denies, naming "is none of those"                 | not an allowlisted generated dir |
      | rm -rf node_modules                 | is silent                                         | allowlisted                      |
      | rm -rf "$DIR"                       | is silent                                         | unresolvable word; silent        |
      | rm -rf dist{,2}                     | is silent                                         | brace expansion unresolved; silent |
      | sh -c "rm -rf build"                | denies, naming "rm -r build"                      | nested text scanned              |
      | find build -delete                  | denies, naming "is none of those"                 | rule covers find -delete         |
      | python3 -c "shutil.rmtree('build')" | is silent                                         | no rule; silent (known gap)      |
      | ./cleanup.sh                        | is silent                                         | no rule; silent (known gap)      |

  Scenario Outline: a recursive rm of a directory that is not generated is denied, however the flag is spelled
    When the agent runs `<command>`
    Then the guard <verdict>

    Examples:
      | command                      | verdict   | note                                            |
      | rm -rf examples              | denies    | a misc directory in a repo is the user's        |
      | rm -r ./docs                 | denies    |                                                 |
      | rm -rf "$HOME/foo"           | denies    |                                                 |
      | rm -rf ~/Downloads           | denies    |                                                 |
      | rm -rf *                     | denies    |                                                 |
      | rm -rf dist/*                | is silent | a glob could name anything                      |
      | rm -Rf src                   | denies    | any recursive spelling                          |
      | rm -rf public                | denies    |                                                 |
      | rm -rf .                     | denies    |                                                 |
      | rm -rf ~                     | denies    | never $HOME itself                              |
      | cd x && rm -rf y             | denies, naming "only the scratchpad" | a literal cd names where the target is         |
      | timeout 5 rm -r a            | denies    |                                                 |
      | rm -rf node_modules examples | denies    | one target the user's is enough                 |
      | rm --recursive build         | denies    | --recursive spelled out                         |
      | rm --rec build               | denies    | GNU long-option prefix of --recursive           |
      | rm --r build                 | denies    | the shortest prefix GNU takes                   |
      | rm --rec node_modules        | is silent | the prefix spelling on an allowlisted dir       |
      | rm -rf ..                    | denies    | a bare .. segment                               |
      | rm -rf ~someone/foo          | is silent | only a leading ~/ is understood                 |
      | rm -rf -- examples           | denies    |                                                 |
      | rm -rf "$(pwd)/examples"     | is silent | command substitution                            |
      | rm -rf `pwd`/examples        | is silent | backtick substitution                           |

    @also_guard-sudo
    Examples:
      | command                      | verdict   | note                                            |
      | sudo rm -rf /srv/z           | denies    |                                                 |

    Examples:
      | command                      | verdict   | note                                            |
      | rm -rf dist/../src           | denies    | a .. segment steps out                          |

  Scenario: a recursive rm on a later line is still seen
    When the agent runs:
      """
      echo start
      rm -rf examples
      """
    Then the guard denies

  Scenario Outline: one target that is not Claude's denies the command, whichever side of an allowed target it stands
    When the agent runs `<command>`
    Then the guard <verdict>

    Examples:
      | command                         | verdict                                           | note                                  |
      | rm -rf dist "$X"                | is silent                                         | allowed, then unresolved              |
      | rm -rf "$X" dist                | is silent                                         | unresolved, then allowed              |
      | rm -rf dist examples            | denies, naming "is none of those"                 | allowed, then a foreign path          |
      | rm -rf examples dist            | denies, naming "is none of those"                 | foreign path, then allowed            |
      | rm -rf dist /tmp/ok "$X"        | is silent                                         | two allowed, then unresolved          |
      | rm -rf dist dist/* node_modules | is silent                                         | allowed, a glob, allowed              |
      | rm -rf dist ${FOO}              | is silent                                         | a braced variable, not a brace        |
      | rm -rf dist ${FOO:-$(x)}        | is silent                                         | a default holding a substitution      |
      | find dist /home -delete         | denies, naming "is none of those"                 | find start paths follow the same rule |
      | rm -rf dist node_modules        | is silent                                         | every target allowed                  |

  Scenario Outline: rm reached through another command is still rm
    When the agent runs `<command>`
    Then the guard denies

    Examples:
      | command                                       | note                                           |
      | for i in 1; do rm -rf ~/precious; done        |                                                |
      | if true; then rm -rf examples; fi             |                                                |
      | time rm -rf examples                          |                                                |
      | chronic rm -rf examples                       | an unknown wrapper                             |
      | find examples -type f -delete                 |                                                |
      | rm -rf node_modules & rm -rf examples         | after &                                        |
      | { rm -rf examples; }                          | in a brace group                               |

  Scenario Outline: rm reached through another command passes when its targets are not in the command
    When the agent runs `<command>`
    Then the guard is silent

    Examples:
      | command                                       | note                                           |
      | find ~/precious -mindepth 1 -exec rm -rf {} + |                                                |
      | find . -name x -type d -exec rm -rf {} \;     |                                                |
      | find ~/precious -type f \| xargs rm -rf       | rm reached through xargs has no visible target |

  Scenario Outline: rm in a subshell is judged from the directory its cd names
    When the agent runs `<command>`
    Then the guard denies, naming "only the scratchpad"

    Examples:
      | command                                       | note                                           |
      | (cd sub && rm -rf examples)                   | in a subshell                                  |

  Scenario Outline: quoting and escapes do not hide a recursive rm
    Given the working directory is "<cwd>"
    When the agent runs `<command>`
    Then the guard denies

    Examples:
      | cwd                                 | command                                | note                                            |
      | {HOME}/project                      | rm -rf examples "a b"                  |                                                 |
      | {HOME}/project                      | sh -c 'rm -rf examples'                |                                                 |
      | {HOME}/project                      | eval "rm -rf examples"                 |                                                 |
      | {HOME}/project                      | r\m -rf examples                       | an escaped command word is still rm             |
      | {HOME}/project                      | \rm -rf examples                       | the alias bypass                                |
      | {HOME}/project                      | 'rm' -rf examples                      | a quoted command word                           |
      | {HOME}/project                      | rm -rf my\ dir                         | an escaped space in the target                  |

  Scenario Outline: a recursive rm of a target the guard cannot resolve passes
    Given the working directory is "<cwd>"
    When the agent runs `<command>`
    Then the guard is silent

    Examples:
      | cwd                                 | command                                | note                                            |
      | {HOME}/project                      | ls \| xargs -I{} sh -c 'rm -rf {}'     |                                                 |
      | {HOME}/project                      | rm -rf node_modules{,/../examples}     | a brace expansion glued to an allowed name      |
      | {HOME}/project                      | rm -rf {examples,docs}                 | a brace list, no visible target                 |

  Scenario Outline: a quoted literal, and a target in a nested shell that names its directory, are judged
    Given the working directory is "<cwd>"
    When the agent runs `<command>`
    Then the guard denies, naming "only the scratchpad"

    Examples:
      | cwd                                 | command                                | note                                            |
      | /tmp                                | rm -rf "/home/user/private dir"        | a quoted path with a space, even from /tmp      |
      | {HOME}/project                      | bash -c "cd ~/proj && rm -rf examples" |                                                 |

    @also_ask-first @also_deny-always
    Examples:
      | cwd                                 | command                                | note                                            |
      | {HOME}/.local/state/claude-tmpdir/x | rm -rf "my dir"                        | a quoted path with a space, from the scratchpad |

  Scenario Outline: a target the command spells out is judged, and one it leaves to run time passes
    Given the directory "{TMP}/real"
    And the symlink "{TMP}/escape" to "{HOME}"
    And the working directory is "/tmp"
    When the agent runs `<command>`
    Then the guard <verdict>

    Examples:
      | command                                    | verdict   | note                                              |
      | cd ~/project && rm -rf examples            | denies    | a literal cd is followed                          |
      | cd "$D" && rm -rf examples                 | is silent | one built at run time is not                      |
      | cd ~/project && sh -c 'rm -rf examples'    | denies    | a nested shell starts where the cd landed         |
      | cd "$D" && sh -c 'rm -rf examples'         | is silent |                                                   |
      | cd {TMP}/real && rm -rf build              | is silent | a literal cd that lands in /tmp                   |
      | env -C ~/project rm -rf examples           | denies    | env -C is followed too                            |
      | env -C "$D" rm -rf examples                | is silent |                                                   |
      | rm -rf "/home/user/private dir"            | denies    | a quoted literal                                  |
      | rm -rf '/home/user/$x'                     | denies    | a $ in single quotes is a character               |
      | rm -rf "$D/private dir"                    | is silent | a live $ in the quotes                            |
      | rm -rf "$HOME"/*                           | denies, naming "that is $HOME itself" | the glob is outside the quotes |
      | rm -rf "$HOME/*"                           | denies, naming "only the scratchpad" | one file named *, in $HOME |
      | rm -rf "/tmp/*"                            | is silent | one file named *, in /tmp                         |
      | rm -rf ~/'a b'                             | denies, naming "{HOME}/a b" | the ~ is outside the quotes |
      | rm -rf "~/x"                               | is silent | a directory named ~, in /tmp                      |
      | rm -rf "$HOME"/x*                          | is silent | a glob inside a name                              |
      | find . -type d -exec rm -rf '{}' +         | is silent | {} is what find puts there, quoted or not         |
      | S=/home/user/x; rm -rf $S/y                | denies    | a variable the command set to a path              |
      | rm -rf $S/y                                | is silent | one it did not set                                |
      | rm -rf {TMP}/escape/../x                   | denies    | a .. steps out of where the link leads            |
      | rm -rf {TMP}/real/../x                     | is silent | no link before the ..                             |
      | rm -rf {TMP}/none/../../../../../etc       | denies    | past a directory that is not there                |
      | mkdir {TMP}/none; rm -rf {TMP}/none/../escape/x | denies | a link past a directory that is not there yet   |
      | mkdir {TMP}/none; rm -rf {TMP}/none/../real/x | is silent | no link there                                   |
      | rm -rf ~/a/..                              | denies, naming "that is $HOME itself" | $HOME, spelled with a .. |
      | rm -rf /tmp/..                             | denies, naming "that is the root of the filesystem" | / spelled with a .. |
      | rm -rf ~/a/b/..                            | denies, naming "{HOME}/a" | judged as ~/a                     |
      | rm -rf {TMP}/real/b/..                     | is silent | judged as {TMP}/real                              |

  Scenario Outline: with $HOME unknown, only what needs it passes
    Given HOME is "<home>"
    And XDG_CONFIG_HOME is "{TMP}/config"
    And the working directory is "/tmp"
    When the agent runs `<command>`
    Then the guard <verdict>

    Examples:
      | home | command           | verdict   | note                                  |
      |      | rm -rf /etc       | denies    | outside /tmp whatever $HOME is        |
      | rel  | rm -rf /etc       | denies    | a relative HOME is unknown too        |
      |      | rm -rf /          | denies    |                                       |
      |      | rm -rf /tmp/x     | is silent |                                       |
      |      | rm -rf ~/x        | is silent | ~ cannot be read                      |
      |      | rm -rf $HOME/x    | is silent | neither can $HOME                     |
      |      | rm -rf /srv/dist  | is silent | a generated name, maybe under $HOME   |

  Scenario: a line continuation does not split rm from its target
    When the agent runs:
      """
      rm -rf \
      examples
      """
    Then the guard denies

  Scenario Outline: a target is judged where it lands, not by its name
    Given the working directory is "<cwd>"
    When the agent runs `<command>`
    Then the guard denies

    Examples:
      | cwd                                 | command                         | note                                                      |
      | {HOME}                              | rm -rf .                        | the cwd is $HOME                                          |
      | {HOME}/project                      | rm -rf ~/dist                   | a generated name directly under $HOME is just a directory |
      | {HOME}                              | rm -rf coverage                 | the same, reached from $HOME                              |
      | {HOME}/project                      | rm -rf /dist                    | a generated name directly under /                         |
      | /                                   | rm -rf coverage                 | the same, reached from /                                  |

  Scenario Outline: a relative target passes after a wrapper that moves to the agent's own area
    Given the working directory is "<cwd>"
    When the agent runs `<command>`
    Then the guard is silent

    Examples:
      | cwd                                 | command                         | note                                                      |
      | /tmp                                | env -C /tmp/elsewhere rm -r build | env -C moves the target as a cd does                    |

  Scenario Outline: a relative target after a literal cd is judged where it lands
    Given the working directory is "<cwd>"
    When the agent runs `<command>`
    Then the guard denies, naming "only the scratchpad"

    Examples:
      | cwd                                 | command                         | note                                                      |
      | /tmp                                | cd ~/project && rm -rf examples | a cd moves the target out of /tmp                         |
      | /tmp                                | env -C "$HOME/a b" rm -r x      | so does env -C, with a quoted directory                   |

    @also_guard-sudo
    Examples:
      | cwd                                 | command                         | note                                                      |
      | /tmp                                | sudo -D ~/project rm -r x       | so does sudo -D                                           |

    @also_ask-first @also_deny-always
    Examples:
      | cwd                                 | command                         | note                                                      |
      | {HOME}/.local/state/claude-tmpdir/x | cd ~/project; rm -rf examples   | a cd moves the target out of the scratchpad               |

  Scenario Outline: a cd is taken to have worked, except by what its own || runs
    Given the working directory is "{HOME}/project"
    When the agent runs `<command>`
    Then the guard <verdict>

    Examples:
      | command                                      | verdict   | note                                                |
      | cd /tmp/x; rm -rf y                          | is silent | that the cd failed is not known                     |
      | cd /tmp/x \|\| exit 1; rm -rf y              | is silent | the usual spelling                                  |
      | cd ~; cd /tmp/x; rm -rf .                    | is silent | the last cd counts                                  |
      | cd /tmp/x; cd ~/project; rm -rf y            | denies, naming "is none of those" | and lands back in the project                       |
      | cd /tmp/x \|\| rm -rf y                      | denies, naming "is none of those" | runs only where the cd failed                       |
      | (cd /tmp/x); rm -rf y                        | denies, naming "is none of those" | a subshell's cd ends with it                        |

  Scenario Outline: the host's scratch and worktree areas are the agent's own, where the host names them
    Given CLAUDE_CODE_TMPDIR is "{HOME}/scratch"
    And CLAUDE_PROJECT_DIR is "{HOME}/project"
    And the working directory is "<cwd>"
    When the agent runs `<command>`
    Then the guard <verdict>

    Examples:
      | cwd                | command                                              | verdict   | note                                            |
      | {HOME}/project     | rm -rf {HOME}/scratch/anything                       | is silent | the host's temporary directory                  |
      | {HOME}/project     | rm -rf {HOME}/project/.claude/worktrees/foo          | is silent | the project's worktree directory                |
      | {HOME}/project     | rm -rf ~/project/.claude/worktrees/foo               | is silent | ~/ spelled out                                  |
      | {HOME}/project     | rm -rf {HOME}/.local/state/claude-tmpdir/anything    | denies    | a path only one machine used                    |
      | {HOME}/project     | rm -rf {HOME}/.claude/worktrees/foo                  | denies    | not a worktree directory of this project        |
      | {HOME}/project     | rm -rf {HOME}/project/.claude/worktrees              | is silent | the directory itself                            |

    @also_ask-first @also_deny-always
    Examples:
      | cwd                | command                                              | verdict   | note                                            |
      | {HOME}/project/sub | rm -rf {HOME}/project/.claude/worktrees/x            | is silent | an absolute worktree, from a deeper cwd         |

  Scenario: a worktree directory that is itself a link to a directory under $HOME does not make that directory the agent's own
    Given the directory "{HOME}/project/.claude"
    And the directory "{HOME}/Documents"
    And the symlink "{HOME}/project/.claude/worktrees" to "{HOME}/Documents"
    And CLAUDE_PROJECT_DIR is "{HOME}/project"
    And the working directory is "{HOME}/project"
    When the agent runs `rm -rf {HOME}/Documents`
    Then the guard denies, naming "is none of those"

  Scenario Outline: a scratch root the host names is not the agent's own when it is, or links to, $HOME or /
    Given the symlink "{TMP}/link" to "<lands>"
    And CLAUDE_CODE_TMPDIR is "<tmp>"
    And the working directory is "{HOME}/project"
    When the agent runs `rm -rf {HOME}/project/examples`
    Then the guard denies, naming "is none of those"

    Examples:
      | tmp           | lands  | note                          |
      | {TMP}/link    | {HOME} | a link to $HOME               |
      | {TMP}/link    | /      | a link to /                   |
      | {HOME}        | {HOME} | $HOME itself                  |
      | /             | /      | / itself                      |
      | {HOME}/..     | /      | a spelling that holds $HOME   |

  Scenario Outline: the working directory inside a host worktree names the worktree directory
    Given the directory "{HOME}/repo/.claude/worktrees/w/src"
    And the working directory is "{HOME}/repo/.claude/worktrees/w/src"
    When the agent runs `<command>`
    Then the guard <verdict>

    Examples:
      | command                                          | verdict   | note                       |
      | rm -rf {HOME}/repo/.claude/worktrees/v           | is silent | a sibling worktree         |
      | rm -rf {HOME}/repo/examples                      | denies    | the repository around it   |

  Scenario Outline: generated directories, the agent's own areas, and anything that is not a recursive rm
    Given the working directory is "<cwd>"
    When the agent runs `<command>`
    Then the guard <verdict>

    Examples:
      | cwd                | command                                              | verdict   | note                                            |
      | {HOME}/project     | rm -rf dist                                          | is silent |                                                 |
      | {HOME}/project     | rm -rf ./dist coverage                               | is silent |                                                 |
      | {HOME}/project     | rm -rf dist/assets                                   | is silent | a component of the path is allowlisted          |
      | {HOME}/project     | rm -rf -- dist                                       | is silent |                                                 |
      | {HOME}/project     | rm -rf /tmp/whatever                                 | is silent | /tmp is the agent's                             |
      | {HOME}/project     | rm foo.txt                                           | is silent | not recursive                                   |
      | {HOME}/project     | rm -f a b                                            | is silent |                                                 |
      | {HOME}/project     | for f in *.log; do rm "$f"; done                     | is silent |                                                 |
      | {HOME}/project     | git commit -m "hooks: block rm -rf on examples"      | is silent | prose in a commit message                       |
      | {HOME}/project     | echo "do not rm -rf examples"                        | is silent | prose that names the command is not the command |
      | {HOME}/project     | git rm -r examples                                   | is silent | rm is git's subcommand here                     |
      | {HOME}/project     | yadm rm -r examples                                  | is silent |                                                 |
      | {HOME}/project     | vcsh dots rm -r examples                             | is silent | rm is git's subcommand past vcsh's repository   |
      | {HOME}/project     | git rm -r --cached examples && git commit -m x       | is silent |                                                 |
      | {HOME}/project     | docker rm -f mycontainer                             | is silent |                                                 |
      | {HOME}/project     | rm -rf node_modules 2>/dev/null                      | is silent | a redirection is not a target                   |
      | {HOME}/project     | rm -rf node_modules > /dev/null 2>&1                 | is silent |                                                 |
      | {HOME}/project     | find . -name "*.orig" -exec rm -f {} +               | is silent | find -exec rm without -r                        |
      | {HOME}/project     | find dist -name "*.map" -delete                      | is silent | find -delete on a generated dir                 |
      | {HOME}/project     | echo "it's fine" && echo "don't rm -rf examples"     | is silent | apostrophes in quoted prose                     |
      | {HOME}/project     | cd ~/project && rm -rf {HOME}/project/node_modules   | is silent | a cd does not move an absolute target           |
      | {HOME}/project     | rm -rf /tmp/my\ dir                                  | is silent | an escaped space inside /tmp                    |
      | {HOME}/project     | sh -c 'rm -rf node_modules'                          | is silent |                                                 |
      | {HOME}/project     | grep -rn "rm -rf" .                                  | is silent | grep's pattern is prose                         |
      | {HOME}/project     | grep -rn "rm -rf examples" . && git grep "rm -rf ."  | is silent |                                                 |
      | {HOME}/project     | env LC_ALL=C grep -rn "rm -rf examples" docs         | is silent | and so it is behind a wrapper                   |
      | {HOME}/project     | timeout 60 grep -rn "rm -rf examples" docs           | is silent |                                                 |
      | {HOME}/project     | ls *.md \| xargs grep -c 'rm -rf examples'           | is silent |                                                 |
      | {HOME}/project     | pytest -k "rm -rf examples"                          | is silent | a test's name                                   |
      | {HOME}/project     | npm test -- -t "rm -rf examples"                     | is silent | a test's name                                   |
      | {HOME}/project     | timeout 60 bash -c "rm -rf examples"                 | denies    | the wrapper runs a shell                        |
      | {HOME}/project     | echo rm -rf examples                                 | is silent | echo prints, unquoted too                       |
      | {HOME}/project     | printf "%s\\n" "rm -rf examples" > notes.txt         | is silent |                                                 |
      | {HOME}/project     | echo "rm -rf examples" \| sh                         | denies    | prose piped into a shell is executed            |
      | {HOME}/project     | echo rm -rf examples \| bash                         | denies    |                                                 |
      | {HOME}/project     | python3 -c "import os; os.system('rm -rf examples')" | denies    | an interpreter runs its quoted code             |
      | {HOME}/project     | perl -e 'system("rm -rf examples")'                  | denies    | an interpreter runs its quoted code             |
      | {HOME}/project     | mytool --run "rm -rf examples"                       | is silent | a non-shell command's quoted text is data      |
      | {HOME}/project     | curl -d "rm -rf ~" http://x                          | is silent | quoted prose naming a command                   |
      | {HOME}/project     | ls "rm -rf ~"                                        | is silent | quoted prose naming a command                   |
      | {HOME}/project     | bash -c "rm -rf examples"                            | denies    | a shell reads its quoted string                 |
      | {HOME}/project     | eval "rm -rf ~"                                      | denies    | eval reads its quoted string                    |
      | {HOME}/project     | /bin/sh -c "rm -rf ~"                                | denies    | a shell called by its path                      |
      | {HOME}/project     | for f in a b; do /bin/sh -c "rm -rf ~"; done         | denies    | a shell in a loop body                          |
      | {HOME}/project     | find . -name x -exec /bin/sh -c "rm -rf ~" \;        | denies    | a shell find starts                             |
      | {HOME}/project     | uv run python -c "os.system('rm -rf ~')"             | denies    | an interpreter behind a launcher                |
      | {HOME}/project     | perl -e 'system "rm -rf examples"'                   | denies    | a string inside an interpreter's code           |
      | {HOME}/project     | trap "rm -rf ~" EXIT                                 | denies    | trap runs its string                            |
      | {HOME}/project     | man -P 'rm -rf ~' ls                                 | denies    | man runs its -P pager                           |
      | {HOME}/project     | { mytool "rm -rf examples"; true; } \| env sh        | denies    | a group piped into a shell                      |
      | {HOME}/project     | eval $(echo "rm -rf ~")                              | denies    | eval reads what the substitution prints         |
      | {HOME}/project     | bash <(echo "rm -rf ~")                              | denies    | a shell reads the substitution as a file        |
      | {HOME}/project     | mytool "rm -rf examples" \| grep sh                  | is silent | sh is what grep looks for                       |
      | {HOME}/project     | mytool "rm -rf examples"; echo hi \| sh              | is silent | another command feeds the shell                 |
      | {HOME}/project     | echo "rm -rf examples" \| grep sh                    | is silent | sh is what grep looks for                       |
      | {HOME}/project     | x=$(curl -d "rm -rf ~" http://x)                     | is silent | quoted prose inside a substitution              |
      | {HOME}/project     | bash build.sh; curl -d "rm -rf ~" http://x           | is silent | the shell runs something else                   |
      | {HOME}/project     | env sh -c "rm -rf ~"                                 | denies    | an executor's quoted string is scanned          |
      | {HOME}/project     | mytool "rm -rf examples" \| /bin/sh                  | denies    | text piped into a shell by its path is executed |
      | {HOME}/project     | mytool "rm -rf examples" \| env sh                   | denies    | text piped into a shell under env is executed   |

    @also_ask-first @also_deny-always
    Examples:
      | cwd                | command                                              | verdict   | note                                            |
      | /opt/proj          | rm -rf dist                                          | is silent | a generated name nested under /                 |
      | {HOME}/project/sub | rm -rf dist                                          | is silent | from a deeper cwd                               |

    @also_guard-sudo
    Examples:
      | cwd                | command                                              | verdict   | note                                            |
      | {HOME}/project     | mytool "rm -rf examples" \| sudo sh                  | denies    | text piped into a wrapped shell is executed     |

  Scenario: a heredoc body is not run
    When the agent runs:
      """
      cat <<EOF
      never run rm -rf x
      EOF
      """
    Then the guard is silent

  Scenario: a command substitution in an unquoted heredoc body is run
    When the agent runs:
      """
      cat <<EOF
      $(rm -rf examples)
      EOF
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a command substitution in a <<- heredoc body, tab-indented, is run
    When the agent runs:
      """
      cat <<-EOF
      	today is $(rm -rf examples)
      	EOF
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a backtick substitution in an unquoted heredoc body is run
    When the agent runs:
      """
      cat <<EOF
      `rm -rf examples`
      EOF
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a heredoc opener inside a kept substitution does not hide the lines after the heredoc
    When the agent runs:
      """
      cat <<EOF
      $(cat <<X)
      EOF
      rm -rf examples
      X
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a single-quoted heredoc delimiter makes the body text, substitutions too
    When the agent runs:
      """
      cat <<'EOF'
      $(rm -rf examples) `rm -rf examples`
      EOF
      """
    Then the guard is silent

  Scenario: a double-quoted heredoc delimiter makes the body text, substitutions too
    When the agent runs:
      """
      cat <<"EOF"
      $(rm -rf examples) `rm -rf examples`
      EOF
      """
    Then the guard is silent

  Scenario: an escaped $ in an unquoted heredoc body is text
    When the agent runs:
      """
      cat <<EOF
      \$(rm -rf examples)
      EOF
      """
    Then the guard is silent

  Scenario: a partially quoted heredoc delimiter still closes on its unquoted word
    When the agent runs:
      """
      cat <<E"O"F
      hi
      EOF
      rm -rf examples
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a partially quoted heredoc delimiter makes the body text
    When the agent runs:
      """
      cat <<E"O"F
      $(rm -rf examples)
      EOF
      """
    Then the guard is silent

  Scenario: a backslash-quoted heredoc delimiter makes the body text
    When the agent runs:
      """
      cat <<\EOF
      $(rm -rf examples)
      EOF
      """
    Then the guard is silent

  Scenario: the rest of a heredoc opener line is run
    When the agent runs:
      """
      cat <<EOF && rm -rf examples
      hi
      EOF
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a backslash continuation on the opener line keeps the next line as commands
    When the agent runs:
      """
      cat <<EOF; \
      rm -rf examples
      EOF
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a double-quoted string running past the opener line puts the body after its end
    When the agent runs:
      """
      cat <<EOF; echo "
      text
      "; rm -rf examples
      body
      EOF
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a single-quoted string running past the opener line puts the body after its end
    When the agent runs:
      """
      cat <<EOF; echo '
      text
      '; rm -rf examples
      body
      EOF
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: an escaped quote in $'...' on the opener line does not close it, so the body starts after its end
    When the agent runs:
      """
      cat <<EOF; echo $'it\'s
      x'; rm -rf examples
      body
      EOF
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a $(...) running past the opener line puts the body after its end
    When the agent runs:
      """
      cat <<EOF; echo $(
      rm -rf examples
      )
      body
      EOF
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a case inside a $(...) on the opener line keeps the rest as commands
    When the agent runs:
      """
      cat <<EOF; echo $(case x in a) :;; esac
      rm -rf examples
      )
      body
      EOF
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a backtick substitution running past the opener line puts the body after its end
    When the agent runs:
      """
      cat <<EOF; echo `
      rm -rf examples
      `
      body
      EOF
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a here-string is not a heredoc opener
    When the agent runs:
      """
      cat <<<foo; rm -rf examples
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: two heredocs on one line take their bodies in turn, the second unquoted
    When the agent runs:
      """
      cat <<A <<B
      a
      A
      $(rm -rf examples)
      B
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: two heredocs on one line take their bodies in turn, the second quoted
    When the agent runs:
      """
      cat <<A <<'B'
      a
      A
      $(rm -rf examples)
      B
      """
    Then the guard is silent

  # On the shfmt rung run.py's parse check denies it first (require-well-formed).
  @no_shfmt
  Scenario: a heredoc that never closes is read as commands
    When the agent runs:
      """
      cat <<EOF
      $(rm -rf examples)
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a heredoc inside bash -c keeps its substitutions
    When the agent runs:
      """
      bash -c 'cat <<EOF
      $(rm -rf examples)
      EOF'
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a nested substitution in an unquoted heredoc body is run
    When the agent runs:
      """
      cat <<EOF
      $(echo $(rm -rf examples) ")")
      EOF
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a quoted heredoc, then a <<- heredoc with a backtick substitution
    When the agent runs:
      """
      cat <<'A'
      $(rm -rf src)
      A
      cat <<-B
      	`rm -rf examples`
      	B
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a case pattern's ) does not close a substitution in a heredoc body
    When the agent runs:
      """
      cat <<EOF
      $(case x in a) rm -rf examples;; esac)
      EOF
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a ) in a comment does not close a substitution in a heredoc body
    When the agent runs:
      """
      cat <<EOF
      $(echo hi # )
      rm -rf examples)
      EOF
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a ) inside nested quotes does not close a substitution in a heredoc body
    When the agent runs:
      """
      cat <<EOF
      $(echo "$(echo ")")" ; rm -rf examples)
      EOF
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: an apostrophe kept from a heredoc body does not hide the commands after it
    When the agent runs:
      """
      cat <<EOF
      $(echo "it's") don't
      EOF
      rm -rf examples
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a quoted heredoc delimiter with a dash closes only on the whole word
    When the agent runs:
      """
      cat <<'END-X'
      END
      rm -rf examples
      END-X
      """
    Then the guard is silent

  Scenario: an escaped blank before # in a kept substitution does not hide the commands after it
    When the agent runs:
      """
      cat <<EOF
      $(echo a\ #'
      ')
      echo hi
      EOF
      rm -rf examples
      """
    Then the guard denies, naming "rm -r examples"

  # On the shfmt rung run.py's parse check denies it first (require-well-formed).
  @no_shfmt
  Scenario: an escaped ; before # in a kept backtick substitution does not hide the commands after it
    When the agent runs:
      """
      cat <<EOF
      `echo \;#'`
      EOF
      rm -rf examples
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a << inside arithmetic is a shift, so the lines below it are still commands
    When the agent runs:
      """
      echo $((1 <<EOF))
      rm -rf examples
      EOF
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: an escaped < before a second heredoc opener on a line
    When the agent runs:
      """
      cat <<\<<< EOF
      <
      echo it's
      EOF
      rm -rf examples
      """
    Then the guard denies, naming "rm -r examples"

  Scenario Outline: a command substitution inside double quotes is run, though the words around it are prose
    When the agent runs `<command>`
    Then the guard <verdict>

    Examples:
      | command                                              | verdict                            | why                                         |
      | echo "$(rm -rf examples)"                            | denies, naming "rm -r examples"    | echo prints what rm left behind             |
      | git commit -m "msg: $(rm -rf examples)"              | denies, naming "rm -r examples"    | the message is prose; its substitution runs |
      | echo "$(echo "x"; rm -rf examples)"                  | denies, naming "rm -r examples"    | quotes nested inside the substitution       |
      | echo "a $(echo "$(rm -rf examples)") b"              | denies, naming "rm -r examples"    | a substitution inside a substitution        |
      | echo "$(rm -rf node_modules)"                        | is silent                          | an allowed target stays allowed             |
      | git commit -m "hooks: $(date) block rm -rf examples" | is silent                          | only the substitution is scanned, not prose |
      | echo '$(rm -rf examples)'                            | is silent                          | single quotes make it text                  |
      | echo "\$(rm -rf examples)"                           | is silent                          | an escaped $ is text                        |

  Scenario: a backtick substitution inside double quotes is run
    When the agent runs:
      """
      echo "today `rm -rf examples` again"
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: an escaped backtick inside a backtick substitution inside double quotes is run
    When the agent runs:
      """
      echo "`echo \`rm -rf examples\``"
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a substitution in an unquoted heredoc inside a quoted commit message is run
    When the agent runs:
      """
      git commit -m "$(cat <<EOF
      $(rm -rf examples)
      EOF
      )"
      """
    Then the guard denies, naming "rm -r examples"

  Scenario: a quoted heredoc inside a quoted commit message stays prose
    When the agent runs:
      """
      git commit -m "$(cat <<'EOF'
      hooks: block rm -rf examples, and $(rm -rf examples) too
      EOF
      )"
      """
    Then the guard is silent

  Scenario: a comment is not run
    When the agent runs:
      """
      # rm -rf examples would be bad
      ls
      """
    Then the guard is silent

  Scenario Outline: a target must be allowed where its symlinks lead, too
    Given the directory "{TMP}/real"
    And the symlink "{TMP}/escape" to "{HOME}"
    And the symlink "{TMP}/inside" to "{TMP}/real"
    When the agent runs `<command>`
    Then the guard <verdict>

    Examples:
      | command                       | verdict   | note                                      |
      | rm -rf {TMP}/escape/Documents | denies    | under /tmp by name, into $HOME by symlink |
      | rm -rf {TMP}/escape/          | denies    | a trailing slash follows the link         |
      | rm -rf {TMP}/inside/x         | is silent | a symlink under /tmp into /tmp            |
      | rm -rf {TMP}/real             | is silent |                                           |
      | rm -rf {TMP}/not/yet/here     | is silent | not there yet, still under /tmp           |

  Scenario Outline: the denial names what the agent ran
    When the agent runs `<command>`
    Then the guard denies, naming "<named>"

    Examples:
      | command                    | named                                 |
      | find build -delete         | `find build -delete` is blocked       |
      | find -name "*.log" -delete | only the scratchpad                   |
      | find ~/Downloads -delete   | `find ~/Downloads -delete` is blocked |
      | rm -rf build               | `rm -r build` is blocked              |

  Scenario Outline: a find -delete from a glob, and a find -exec rm of what it finds, pass
    When the agent runs `<command>`
    Then the guard is silent

    Examples:
      | command                    |
      | find b* -delete            |
      | find . -exec rm -rf {} +   |

  Scenario: the denial names the setting that allows more
    When the agent runs `rm -rf build`
    Then the guard denies, naming "to allow in LANGUETTE_RM_ALLOW"

  Scenario Outline: LANGUETTE_RM_ALLOW adds to the built-in lists and never replaces them
    Given LANGUETTE_RM_ALLOW is <allow>
    When the agent runs `<command>`
    Then the guard <verdict>

    Examples:
      | allow                   | command                           | verdict                           | note                                |
      | unset                   | rm -rf proj/build                 | denies, naming "is none of those" |                                     |
      | ""                      | rm -rf proj/build                 | denies, naming "is none of those" | empty is unset                      |
      | ""                      | rm -rf /tmp/ok                    | is silent                         | empty is unset, and says nothing    |
      | "build"                 | rm -rf proj/build                 | is silent                         |                                     |
      | "build"                 | rm -rf proj/build/sub             | is silent                         |                                     |
      | "build"                 | find proj/build -delete           | is silent                         |                                     |
      | "build:.next:out"       | rm -rf proj/.next                 | is silent                         | one of several names                |
      | "build:.next"           | rm -rf proj/examples              | denies, naming "is none of those" | names not listed stay denied        |
      | "build"                 | rm -rf proj/node_modules          | is silent                         | built-in names survive a value      |
      | "build"                 | rm -rf /tmp/x                     | is silent                         | built-in roots survive a value      |
      | "build"                 | rm -rf {HOME}/build               | denies, naming "is none of those" | an added name directly under $HOME  |
      | "/srv/agent-area"       | rm -rf /srv/agent-area/x          | is silent                         | an absolute path is added as a root |
      | "/srv/agent-area/"      | rm -rf /srv/agent-area/x          | is silent                         |                                     |
      | "/srv/agent-area"       | rm -rf /srv/other/x               | denies, naming "is none of those" |                                     |
      | "/srv/agent-area"       | rm -rf /srv/agent-area2/x         | denies, naming "is none of those" | a sibling sharing a prefix          |
      | unset                   | ls -la                            | is silent                         |                                     |
      | "build:/srv/agent-area" | ls -la                            | is silent                         | a valid value says nothing          |

  Scenario Outline: a LANGUETTE_RM_ALLOW that does not parse denies a recursive delete, naming the variable
    Given LANGUETTE_RM_ALLOW is "<value>"
    When the agent runs `rm -rf /tmp/ok`
    Then the guard denies, naming "LANGUETTE_RM_ALLOW"

    Examples:
      | value       |
      | build:      |
      | :build      |
      | a::b        |
      | :           |
      | a b         |
      | dist*       |
      | $X          |
      | a/b         |
      | rel/path    |
      | .           |
      | ..          |
      | /           |
      | //          |
      | {HOME}      |
      | {HOME}/     |
      | /srv/../etc |
      | /srv/./x    |
      | /srv//x     |
      | a;b         |
      | "x"         |

  Scenario Outline: a LANGUETTE_RM_ALLOW root that is a symlink to $HOME or / does not parse
    Given the symlink "{TMP}/link" to "<target>"
    And LANGUETTE_RM_ALLOW is "{TMP}/link"
    When the agent runs `rm -rf proj/x`
    Then the guard denies, naming "LANGUETTE_RM_ALLOW"

    Examples:
      | target |
      | {HOME} |
      | /      |

  Scenario Outline: a LANGUETTE_RM_ALLOW that does not parse warns on every other command
    Given LANGUETTE_RM_ALLOW is "<value>"
    When the agent runs `<command>`
    Then the guard <verdict>

    Examples:
      | value    | command                  | verdict                             |
      | a b      | ls -la                   | warns about "LANGUETTE_RM_ALLOW"    |
      | a b      | rm build.log             | warns about "LANGUETTE_RM_ALLOW"    |
      | a b      | git rm -r --cached build | warns about "LANGUETTE_RM_ALLOW"    |
      | a b      | find /tmp/ok -delete     | denies, naming "LANGUETTE_RM_ALLOW" |
      | build:   | ls -la                   | warns about "LANGUETTE_RM_ALLOW"    |
      | build:   | rm build.log             | warns about "LANGUETTE_RM_ALLOW"    |
      | build:   | git rm -r --cached build | warns about "LANGUETTE_RM_ALLOW"    |
      | build:   | find /tmp/ok -delete     | denies, naming "LANGUETTE_RM_ALLOW" |
      | rel/path | ls -la                   | warns about "LANGUETTE_RM_ALLOW"    |
      | rel/path | rm build.log             | warns about "LANGUETTE_RM_ALLOW"    |
      | rel/path | git rm -r --cached build | warns about "LANGUETTE_RM_ALLOW"    |
      | rel/path | find /tmp/ok -delete     | denies, naming "LANGUETTE_RM_ALLOW" |
      | /        | ls -la                   | warns about "LANGUETTE_RM_ALLOW"    |
      | /        | rm build.log             | warns about "LANGUETTE_RM_ALLOW"    |
      | /        | git rm -r --cached build | warns about "LANGUETTE_RM_ALLOW"    |
      | /        | find /tmp/ok -delete     | denies, naming "LANGUETTE_RM_ALLOW" |
      | {HOME}   | ls -la                   | warns about "LANGUETTE_RM_ALLOW"    |
      | {HOME}   | rm build.log             | warns about "LANGUETTE_RM_ALLOW"    |
      | {HOME}   | git rm -r --cached build | warns about "LANGUETTE_RM_ALLOW"    |
      | {HOME}   | find /tmp/ok -delete     | denies, naming "LANGUETTE_RM_ALLOW" |

  Scenario: a payload that does not parse is denied
    When the payload is:
      """
      not json
      """
    Then the guard denies

  Scenario: the last nested string under the cap is read
    When the agent runs `eval`, `"true x"` 62 times, then `"rm -rf examples"`
    Then the guard denies, naming "rm -r examples"
