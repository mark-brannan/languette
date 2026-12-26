@python
Feature: guard-disks
  The commands that overwrite a disk are denied.
  mkfs, wipefs and shred pass on an image file in the agent's own area
  (the scratchpad, an agent worktree, /tmp); the rest have no such area.
  The working directory is {CWD}, a directory outside $HOME, unless a
  scenario says otherwise; {UP} is the ../ for each of its levels.

  Why. A write onto a disk device cannot be undone. A target this guard
  cannot resolve is not known to be one, and passes.

  Scenario Outline: writing onto a device is denied, however it is spelled
    When the agent runs `<command>`
    Then the guard denies, naming "<naming>"

    Examples:
      | command                                | naming                       | note                                       |
      | dd if=disk.img of=/dev/sda             | is a device node             |                                            |
      | dd if=x of=/dev/nvme0n1p2 bs=4M        | is a device node             |                                            |
      | dd of=/dev/../dev/sda                  | is a device node             | a .. segment is applied, not trusted       |
      | dd of=/dev/mapper/vg-root if=x         | is a device node             | any node under /dev that is not a sink     |
      | dd if=x of=/dev/sd?                    | writes onto a disk device    |                                            |
      | sh -c 'dd if=x of=/dev/sda'            | is a device node             | nested text is scanned                     |
      | echo x > /dev/sda                      | writes onto a disk device    | redirection                                |
      | cat disk.img > /dev/nvme0n1            | writes onto a disk device    |                                            |
      | echo x >> /dev/mmcblk0                 | writes onto a disk device    | append                                     |
      | echo x 2> /dev/sdb                     | writes onto a disk device    | a file-descriptor redirect                 |
      | echo x &> /dev/sdb                     | writes onto a disk device    |                                            |
      | echo x >\|/dev/sda                     | writes onto a disk device    | clobber                                    |
      | echo x >"/dev/sda"                     | writes onto a disk device    | quoted                                     |
      | cat disk.img \| tee /dev/sda           | writes onto a disk device    | tee                                        |
      | sh -c 'cat disk.img > /dev/sda'        | writes onto a disk device    | nested text is scanned                     |
      | cat disk.img > /dev//sda               | writes onto a disk device    | the path is judged as the filesystem sees it |
      | cat disk.img > /dev/./sda              | writes onto a disk device    |                                            |
      | cat disk.img > /tmp/../dev/sda         | writes onto a disk device    |                                            |
      | cat disk.img > {UP}dev/sda             | writes onto a disk device    | relative to the working directory          |
      | cat disk.img \| tee /dev//sda          | writes onto a disk device    | tee is judged the same way                 |
      | cat disk.img \| tee /tmp/../dev/sda    | writes onto a disk device    |                                            |
      | echo x > /dev/mem                      | writes onto a disk device    | memory and RAM devices                     |
      | echo x \| tee /dev/kmem                | writes onto a disk device    |                                            |
      | echo x > /dev/zram0                    | writes onto a disk device    |                                            |

    @also_guard-sudo
    Examples:
      | command                                | naming                       | note                                       |
      | sudo dd if=x of=/dev/disk2             | is a device node             |                                            |
      | cat disk.img \| sudo tee -a /dev/vda   | writes onto a disk device    |                                            |

  Scenario Outline: a dd target the guard cannot resolve passes
    When the agent runs `<command>`
    Then the guard is silent

    Examples:
      | command                                | note                                       |
      | dd if=x of=$DEV                        | an unresolved target could be a device     |
      | dd if=x of="$DEV"                      |                                            |

  Scenario Outline: a relative path after a cd is denied where the cd is known to reach /dev, and passes where it is not
    When the agent runs `<command>`
    Then the guard <verdict>

    Examples:
      | command                                 | verdict                                     | note                                   |
      | cd /dev && cat disk.img > sda           | denies, naming "writes onto a disk device"  | a redirect                             |
      | cd /dev; echo x \| tee sda              | denies, naming "writes onto a disk device"  | tee                                    |
      | cd /dev && dd if=x of=sda               | denies, naming "is a device node"           | dd                                     |
      | pushd /dev/disk && cat x > by-id/y      | denies, naming "writes onto a disk device"  | pushd                                  |
      | cd {UP}dev && cat x > sda               | denies, naming "writes onto a disk device"  | a relative cd that lands in /dev       |
      | cd /dev && ls && cd /tmp && cat x > sda | is silent                                   | a later cd leaves /dev                 |
      | cd /dev && ls && cd /tmp && tee sda     | is silent                                   |                                        |
      | cd /tmp && ls && cd /dev && cat x > sda | denies, naming "writes onto a disk device"  | the last cd counts                     |
      | cd /tmp && ls && cd /dev && > sda       | denies, naming "writes onto a disk device"  | a redirect alone                       |
      | cd /dev && cat x > sda && cd /tmp       | denies, naming "writes onto a disk device"  | a cd after the write                   |
      | if true; then cd /dev; cat x > sda; fi  | denies, naming "writes onto a disk device"  | in an if                               |
      | (cd /dev && cat x > sda)                | denies, naming "writes onto a disk device"  | in a subshell                          |
      | cd "$D" && cat x > sda                  | is silent                                   | a cd the hook cannot resolve           |
      | cd - && cat x > sda                     | is silent                                   |                                        |
      | popd && cat x > sda                     | is silent                                   |                                        |
      | env -C /dev dd if=x of=sda              | denies, naming "is a device node"           | env -C changes the directory too       |
      | env -C/dev dd if=x of=sda               | denies, naming "is a device node"           | the value attached                     |
      | cd /dev && cat x > /dev/sda             | denies, naming "writes onto a disk device"  | an absolute path is still judged       |
      | cd /dev && cat x > /tmp/out             | is silent                                   | an absolute path outside /dev          |
      | cd build && echo x > out.log            | is silent                                   | a cd that lands elsewhere              |
      | cd /tmp && dd if=a of=out.bin           | is silent                                   |                                        |
      | cd sub && echo x \| tee out.txt         | is silent                                   |                                        |
      | cd && echo x > notes.txt                | is silent                                   | cd with no operand is $HOME            |
      | abcd /dev && cat x > sda                | is silent                                   | a command whose name ends in cd is not cd |
      | /usr/bin/cd /dev && cat x > sda         | is silent                                   | a cd program cannot move the shell     |

    @also_guard-sudo
    Examples:
      | command                                 | verdict                                     | note                                   |
      | sudo -D /dev tee sda                    | denies, naming "writes onto a disk device"  | sudo -D                                |
      | sudo -nD /dev tee sda                   | denies, naming "writes onto a disk device"  | a short cluster                        |
      | sudo -u root tee sda                    | is silent                                   | -u takes root as its value             |

  Scenario Outline: a cd moves only its own shell, and a variable the command set to a path is followed
    When the agent runs `<command>`
    Then the guard <verdict>

    Examples:
      | command                                                   | verdict                                    | note                                          |
      | cd /tmp && echo x > out.md; sh -c 'cd "$D" && make'       | is silent                                  | the cd in sh -c moves only that shell         |
      | sh -c 'cd "$D"' && cat x > sda                            | is silent                                  |                                               |
      | cd "$D" && echo x > /tmp/out                              | is silent                                  | an absolute path outside /dev, whatever the cd |
      | S=/tmp/w; cd "$S" && echo x > out.log                     | is silent                                  | a variable set to a literal path              |
      | S=/tmp/w; cd $S && cat x > $S/out                         | is silent                                  |                                               |
      | set -u; S=/tmp; W=$S/w; cd "$W" && echo x > out           | is silent                                  | one built from another                        |
      | cd /dev && sh -c 'cat x > sda'                            | denies, naming "writes onto a disk device" | the command's own cd reaches its nested shell |
      | eval 'cd "$D"' && cat x > sda                             | is silent                                  | eval runs its text in the command's own shell |
      | command eval 'cd "$D"' && cat x > sda                     | is silent                                  | so does a builtin that reaches one            |
      | trap 'cd /dev && true' EXIT; cat x > sda                  | denies, naming "writes onto a disk device" | and a trap                                    |
      | S=/tmp; S[1]=/dev; cd $S && cat x > sda                   | is silent                                  | a name written any other way is not followed  |
      | S=/tmp; declare -n R=S; R=/dev; cd $S && cat x > sda      | is silent                                  |                                               |
      | S=/tmp; source env.sh; cd $S && cat x > sda               | is silent                                  | a sourced file may set it again               |
      | S=/tmp; . ./env.sh; cd $S && cat x > sda                  | is silent                                  |                                               |
      | S=/dev; cd "$S" && cat x > sda                            | denies, naming "writes onto a disk device" | a variable followed into /dev                 |
      | S=/dev; cat x > $S/sda                                    | denies, naming "writes onto a disk device" |                                               |
      | S=/tmp; S=/dev; cd $S && cat x > sda                      | is silent                                  | a name set twice is not followed              |
      | cd "$S" && cat x > sda; S=/tmp                            | is silent                                  | set after the cd                              |
      | S=/tmp \| cat; cd $S && cat x > sda                       | is silent                                  | set in a pipeline, which does not keep it     |
      | D=$(mktemp -d); cd "$D" && cat x > sda                    | is silent                                  | a value only known when it runs               |
      | S=/tmp; bash -c 'cd $S && cat x > sda'                    | is silent                                  | a nested shell may not see the variable       |

  Scenario Outline: mkfs, wipefs and shred are denied on anything but the agent's own area
    When the agent runs `<command>`
    Then the guard denies, naming "<naming>"

    Examples:
      | command                                    | naming                                       | note                                    |
      | mkfs.ext4 /dev/sdb1                        | is a device node                             |                                         |
      | mkfs -t ext4 /dev/sdb1                     | is a device node                             | -t takes a value                        |
      | mkswap /dev/sda2                           | is a device node                             |                                         |
      | mke2fs -L data /dev/sdc                    | is a device node                             |                                         |
      | mkfs.ext4 disk.img                         | outside the scratchpad, /tmp and agent worktrees | a file in the project is the user's |
      | mkfs.ext4 -F -L data ~/disk.img            | outside the scratchpad, /tmp and agent worktrees |                                     |
      | mkfs.ext4 /tmp/a.img /dev/sda              | is a device node                             | one target the user's is enough         |
      | wipefs -a /dev/sda                         | is a device node                             |                                         |
      | wipefs -a ~/disk.img                       | outside the scratchpad, /tmp and agent worktrees |                                     |
      | shred -vfz /dev/sda                        | is a device node                             |                                         |
      | shred -u ~/secrets.txt                     | outside the scratchpad, /tmp and agent worktrees |                                     |
      | shred -n 3 notes.txt                       | outside the scratchpad, /tmp and agent worktrees | -n takes a value, notes.txt is the target |
      | shred ../x                                 | outside the scratchpad, /tmp and agent worktrees |                                         |

    @also_guard-sudo
    Examples:
      | command                                    | naming                                       | note                                    |
      | sudo mkfs.vfat -F 32 /dev/mmcblk0p1        | is a device node                             |                                         |

  Scenario Outline: mkfs, wipefs and shred pass on a target the guard cannot resolve
    When the agent runs `<command>`
    Then the guard is silent

    Examples:
      | command                                    | note                                    |
      | mkfs.ext4                                  |                                         |
      | mkfs.ext4 -F "$IMG"                        |                                         |
      | shred                                      |                                         |
      | ls \| xargs shred                          |                                         |
      | shred *.txt                                |                                         |

  Scenario Outline: shred is judged from the directory a literal cd names
    When the agent runs `<command>`
    Then the guard denies, naming "outside the scratchpad, /tmp and agent worktrees"

    Examples:
      | command                                    | note                                    |
      | cd x && shred y                            |                                         |

  Scenario Outline: the denial names the safe path
    When the agent runs `<command>`
    Then the guard denies, naming "<naming>"

    Examples:
      | command                    | naming                                             |
      | dd if=x of=/dev/sda        | Work on an image file in /tmp or the scratchpad    |
      | mkfs.ext4 /dev/sdb1        | hand them the exact command                        |
      | echo x > /dev/sda          | hand them the exact command                        |

  Scenario Outline: the host's scratch and worktree areas are the agent's own, where the host names them
    Given CLAUDE_CODE_TMPDIR is "<tmp>"
    And CLAUDE_PROJECT_DIR is "<project>"
    And the working directory is "{HOME}/project"
    When the agent runs `<command>`
    Then the guard <verdict>

    Examples:
      | tmp                 | project        | command                                    | verdict   | note                                     |
      | {HOME}/scratch      | {HOME}/project | mkfs -t ext4 {HOME}/scratch/x.img          | is silent | the host's temporary directory           |
      | {HOME}/scratch      | {HOME}/project | mkswap {HOME}/project/.claude/worktrees/w/swap.img | is silent | the project's worktree directory |
      | {HOME}/scratch      | {HOME}/project | mkfs -t ext4 {HOME}/.local/state/claude-tmpdir/x.img | denies  | a path only one machine used             |
      | {HOME}/scratch      | {HOME}/project | mkswap {HOME}/.claude/worktrees/w/swap.img | denies    | not a worktree directory of this project |
      | {HOME}              | {HOME}/project | mkfs -t ext4 {HOME}/x.img                  | denies    | a temporary directory that is $HOME is not the agent's own |

  Scenario Outline: a scratch root the host names is not the agent's own when it is, or links to, $HOME or /
    Given the symlink "{TMP}/link" to "<lands>"
    And CLAUDE_CODE_TMPDIR is "<tmp>"
    And the working directory is "{HOME}/project"
    When the agent runs `mkfs -t ext4 {HOME}/project/x.img`
    Then the guard denies, naming "outside the scratchpad"

    Examples:
      | tmp           | lands  | note                          |
      | {TMP}/link    | {HOME} | a link to $HOME               |
      | {TMP}/link    | /      | a link to /                   |
      | {HOME}        | {HOME} | $HOME itself                  |
      | /             | /      | / itself                      |

  Scenario Outline: the working directory inside a host worktree names the worktree directory
    Given the directory "{HOME}/repo/.claude/worktrees/w/src"
    And the working directory is "{HOME}/repo/.claude/worktrees/w/src"
    When the agent runs `<command>`
    Then the guard <verdict>

    Examples:
      | command                                         | verdict   | note                              |
      | mkswap {HOME}/repo/.claude/worktrees/v/swap.img | is silent | a sibling worktree                |
      | mkswap {HOME}/repo/swap.img                     | denies    | the repository around it          |

  Scenario Outline: an image file in the agent's own area, a device that is only read, and anything that does not write a disk
    Given the working directory is "<cwd>"
    When the agent runs `<command>`
    Then the guard is silent

    Examples:
      | cwd            | command                                          | note                                           |
      | {HOME}/project | dd if=/dev/zero of=/dev/null bs=1M count=100     | /dev/null is a sink                            |
      | {HOME}/project | dd if=/dev/urandom of=/tmp/x.img bs=1M count=1   | an image file in /tmp                          |
      | {HOME}/project | dd if=/dev/sda of=disk.img                       | reading a device is not writing it             |
      | {HOME}/project | dd if=a of=out.bin                               | a regular file                                 |
      | {HOME}/project | dd if=a of=/dev/stdout                           |                                                |
      | {HOME}/project | dd if=a of=/dev/fd/3                             |                                                |
      | {HOME}/project | echo x > /dev/null                               |                                                |
      | {HOME}/project | ls 2> /dev/null                                  |                                                |
      | {HOME}/project | echo x 2>&1 >/dev/null                           | a dup, then a sink                             |
      | {HOME}/project | echo x > /dev/stderr                             |                                                |
      | {HOME}/project | echo x > /dev/shm/x                              | tmpfs, not a disk                              |
      | {HOME}/project | echo x > /tmp/../tmp/x                           | a .. that lands in /tmp                        |
      | {HOME}/project | cat /dev/sda \| head -c 512 > /tmp/mbr           | read a device, write /tmp                      |
      | {HOME}/project | ls /dev/sda                                      |                                                |
      | {HOME}/project | mkfs.ext4 -F /tmp/disk.img                       | an image file in /tmp                          |
      | {HOME}/project | mkfs.ext4 -F -L data /tmp/disk.img 1024          | a label and a block count                      |
      | {HOME}/project | wipefs /tmp/disk.img                             |                                                |
      | {HOME}/project | shred -u /tmp/scratch.txt                        |                                                |
      | {HOME}/project | shred -n 3 -z /tmp/a /tmp/b                      |                                                |
      | /tmp           | shred -u scratch.txt                             | relative to /tmp                               |
      | {HOME}/project | echo "x > /dev/sda"                              | a quoted mention of a redirection              |
      | {HOME}/project | git commit -m "dd of=/dev/sda"                   |                                                |

  Scenario: a target is judged where its symlinks lead
    Given the symlink "{TMP}/escape" to "{HOME}"
    When the agent runs `shred -u {TMP}/escape/secrets.txt`
    Then the guard denies, naming "resolves through a symlink"

  Scenario: after a cd into /dev, a target held in a variable and a literal absolute path elsewhere both pass
    When the agent runs `cd /dev && cat x > $S/out`
    Then the guard is silent
    When the agent runs `cd /dev && cat x > /tmp/out`
    Then the guard is silent
    When the agent runs `cd /dev && dd if=x of=$S/out`
    Then the guard is silent
    When the agent runs `cd /dev && dd if=x of=/tmp/out`
    Then the guard is silent
    When the agent runs `cd /dev && echo x | tee /tmp/out`
    Then the guard is silent
