"""Every sentence a guard says to the agent or the person, in one place.

A guard names a message by code and fills its blanks: `say("loop", guard=NAME,
what=..., then=...)`. The text lives only here, so it can be read whole, worded
with one voice and reviewed as a diff. tests/test_messages.py holds the codes and
their blanks to the call sites. Standard library only.
"""

# The phrase a fail-closed deny carries, said too where no message can be: the hooks.json
# wrapper and run.py's Python floor. The doctor reads a deny that holds it as no guard's judgement.
FAILS_CLOSED = "This is a gate and fails closed"

MESSAGES = {
    # A gate that cannot run its check denies rather than guess.
    "guard_load_failed": "languette: a guard failed to load ({kind}: {err})",
    "payload_unreadable": "languette: unreadable hook payload ({err})",
    "no_cwd": (
        "languette: the hook payload has no working directory, or only a relative one, so no path in "
        "the call can be resolved. This is a gate and fails closed."
    ),
    "unknown_guard": (
        "languette: no guard is named {name}, so this hook checks nothing. This is a gate and fails "
        "closed: reinstall the plugin, or copy the entry again from hooks/hooks.json"
    ),
    # Told to the agent and the user when the call goes on though a guard's lookup timed out (run._warned).
    "lookup_timed_out": (
        "{guards}: not fully checked: a git or forge lookup timed out, so this call may be one the "
        "guard would have stopped. Check what it changes, another session's worktree included."
    ),
    # An ask where no one can answer it (languette.verdict.NO_PROMPT).
    "unattended_ask": (
        "{guard}: this needs the user's approval, and in {mode} no one is there to approve it, "
        "so it is denied instead of asked. What it would have asked: {why}"
    ),
    # Said once after every unattended_ask in a deny: the call is the user's now.
    "unattended_way": (
        "Don't work around it: if the call still needs making, the user makes it themselves. Say what "
        "it is for and hand them the exact call."
    ),
    # An ask under the asks option's deny (languette.verdict.ASKS), in any mode.
    "asks_denied": (
        "{guard}: the asks setting is `{rule}`, so this is denied instead of asked. What it would "
        "have asked: {why}"
    ),
    # An asks value that is neither: the gate stays closed, and the reason says the setting is wrong.
    "asks_unknown": (
        "{guard}: the asks setting `{rule}` is not one of {rules}, so this is denied instead of asked. "
        "Fix the setting, or empty it to be asked. What it would have asked: {why}"
    ),
    # Said once after every asks_denied in a deny: restate what the hook could not read; leave
    # the user's own call to the user.
    "asks_denied_way": (
        "No one will be asked. Where the hook says it can't tell or can't read something, write the "
        "call so it can and run it again: the branch, repo or path written out in place of a "
        "variable, no cd before it, one call in place of a loop. Where the call is the user's to "
        "approve, don't work around it: say what it is for and hand them the exact call."
    ),
    # A spend the runner could not make after the verdict (run._spend): `guard` is the first that wanted it.
    "approval_lost": (
        "{guard}: another call spent the user's approval while this one was judged (wanted by {guards}), "
        "so this call is denied. Ask the user again."
    ),
    "spend_failed": (
        "{guard}: cannot record the user's approval as spent (wanted by {guards}: {err}), so this call is "
        "denied. Ask the user to run it themselves."
    ),
    # Appended once to a deny of a command with more than one segment (languette.verdict.verdict).
    "chain_footer": (
        "One refused segment refuses the whole command, and the segments before it did not run: "
        "run each command in its own Bash call."
    ),
    "guard_crashed": "{guard}: guard crashed ({kind}: {err}), cannot inspect the command",
    "user_config_nowhere": "neither $HOME nor $XDG_CONFIG_HOME is set, so the user's {name} cannot be looked for: a gate that cannot look fails closed",
    "home_not_absolute": "{guard}: $HOME is not an absolute path, cannot resolve targets",
    "too_many": (
        "require-well-formed: this command is too big to check: {err}. Nothing ran. "
        "Every quoted string that may run as shell, and every $( ) inside double quotes, "
        "is one; the guards read only so many. Split it into several smaller commands, "
        "or put the script in a file and run that"
    ),
    "too_deep": (
        "require-well-formed: this command is too big to check: {err}. Nothing ran. "
        "Every $( ), ( ), {{ }}, backtick, if, case and do adds the depth it stands at, "
        "and so does every &&, || and | (a chain nests one level per operator). "
        "Split it into several smaller commands, or nest less"
    ),
    "unparsed": (
        "require-well-formed: this command does not parse ({rung}: {err}). Nothing ran: "
        "bad input is a deny; fix the syntax and run it again"
    ),
    # A command that needs the user's approval for each run, found in a loop or not checkable.
    "loop": (
        "{guard}: {what} inside a loop, xargs, parallel or watch runs an unknown number of times, "
        "and each run needs its own approval. {then}"
    ),
    "loop_hooks": (
        "{guard}: skipping the hooks inside a loop, xargs, parallel or watch skips the hooks an "
        "unknown number of times, and each run needs its own approval. Fix what the blocking "
        "hook reported, or run it once, on its own, after asking."
    ),
    # Stands for the command in a reason when a secret in it cannot be masked in place.
    "command_withheld": "<command withheld: it holds a secret that cannot be masked in place>",
    "approval_unshowable": (
        "{guard}: this command needs the user's approval, and it holds a secret that cannot be masked in place, so "
        "no question can show it and no approval can pay for it. Do not put the secret in a question: rewrite the "
        "command to read it from an environment variable or a file."
    ),
    "transcript_unreadable": (
        "{guard}: cannot read the session transcript to look for the user's approval, or "
        "record it as spent ({err}), so `{cmd}` is denied. {then}"
    ),
    # A target path outside the places an agent may write.
    "symlink_out": (
        "`{what} {raw}` is blocked: {abs_} resolves through a symlink to {phys}, which is not "
        "the scratchpad, /tmp or an agent worktree. {way_out}"
    ),
    # A credential in the command.
    "secrets_way_out": (
        "Keep the value out of the command: read it from the environment (`\"$TOKEN\"`), a file "
        "(`--password-file`, `gh auth login --with-token < file`) or the tool's own credential store, so the "
        "secret is not in the transcript or in what the command writes."
    ),
    "secrets_config": (
        "guard-secrets: {config} is {err}, so the project's secret patterns cannot be read. "
        "Fix the file; until then every Bash command is denied."
    ),
    "secrets_shape": (
        "guard-secrets: the command holds what looks like a credential: {found}. "
        "A secret pasted into a command is in the transcript and in anything it writes or posts. {way_out}"
    ),
    "secrets_context": (
        "guard-secrets: a value here is named as a credential: {found}. "
        "If it is a real secret, say no and keep it out of the command. {way_out}"
    ),
    # A download piped into a shell.
    "pipe_to_shell_way_out": (
        "Download it to a file, read it, then run the file: `curl -fsSLo install.sh <url>`, read "
        "install.sh, `sh install.sh`. The same install, one more command, and the script has been "
        "seen before it ran."
    ),
    "pipe_to_shell": "{why} runs whatever the server sends, unread. {way_out}",
    # A recursive delete that is not a generated directory.
    "recursive_delete": (
        "`{label}` is blocked: {why}. Resolve the target yourself and spell it out: `rm -rf` on "
        "the absolute path of a generated directory (node_modules, dist, coverage, .pio ...), the "
        "scratchpad, /tmp or an agent worktree. Anything else in a repo or under $HOME is the user's -- "
        "`git status --short` / `git clean -n` show what is there; `git rm` tracked files by path and "
        "hand the rest to the user."
    ),
    "cross_session_ask": (
        "{guard}: a message to {target}, which may be another of the user's sessions, "
        "leaves this one: {first_line}"
    ),
    "rd_quoted_space": "a quoted string with whitespace in it is not one path this hook can resolve",
    "rd_glob": "a glob or brace expansion could name anything",
    "rd_substitution": "a variable or command substitution could expand to anything",
    "rd_tab_newline": "it contains a tab or newline",
    "rd_dotdot": "a `..` segment steps out of the directory the name suggests",
    "rd_tilde": "only a leading `~/` is understood",
    "rd_cd_moved": (
        "a `cd` earlier in this command moves the working directory and the hook "
        "cannot follow it; use an absolute path"
    ),
    "rd_root": "that is the root of the filesystem",
    "rd_home": "that is $HOME itself",
    "rd_find_no_start": "with no start path find deletes under the working directory",
    "rd_no_target": (
        "no target is visible to this hook -- find -exec, xargs, brace expansion and "
        "quoted lists all look like this. Run rm on the resolved paths directly"
    ),
    "pipe_into": "a download piped into `{name}`",
    "pipe_substituted": "`{name}` run on a download substituted into its command line",
    "pipe_substituted_c": "`{name} -c` run on a download substituted into its command line",
    "pipe_eval": "`eval` of a download",
    "pipe_source": "`{name}` of a download",
    # A git checkout or a worktree the session does not own.
    "wt_checkout_home": (
        "{guard}: `checkout`/`switch` in $HOME switches the branch every shell and session on "
        "this machine sees until someone checks the old branch back out. Use a worktree "
        "instead:\n  {prog} worktree add -b <branch> <path> {base}\nthen cd into it and work there."
    ),
    "wt_home_ask": "{guard}: {said}",
    "wt_chezmoi": (
        "{hits} overwrites or removes files in $HOME without chezmoi's own prompt: a forced "
        "apply replaces every file changed there since the last sync, destroy removes the target, its "
        "source entry and its state, and purge deletes the source directory, uncommitted edits included."
    ),
    "wt_dotfiles": (
        "{hits} overwrites or removes files in $HOME without a prompt: a forced rcup or "
        "homeshick link replaces the files already there, rcdn and home-manager uninstall remove what "
        "they installed, home-manager switch replaces the managed files with links into the read-only "
        "Nix store, and dotbot applies a config whose link `force` or `relink` and `clean` do either. "
        "An edit made to one of them is lost."
    ),
    "wt_git_missing_checkout": (
        "{guard}: git is missing, so a checkout/switch can't be checked against $HOME. This is a "
        "gate and fails closed."
    ),
    "wt_home_unresolved_checkout": (
        "{guard}: $HOME does not resolve, so a git checkout/switch can't be checked against it."
    ),
    "wt_repo_unclear": (
        "{guard}: can't tell which repository or work tree this git checkout/switch runs against "
        "(a --git-dir or --work-tree that doesn't resolve), so it can't be checked against "
        "$HOME. Use an absolute path."
    ),
    "wt_dir_unclear": (
        "{guard}: can't tell which directory this git checkout/switch runs in (a cd, -C or "
        "session cwd that doesn't resolve), so it can't be checked against $HOME. Use an "
        "absolute path with git -C. An unresolved path is let through only from the session's "
        "own worktree or scratchpad, and only when every directory the command names lands "
        "there too; a path that doesn't exist yet lands in the nearest directory above it. "
        "$HOME, a main checkout, an unresolved cwd, `cd -` and `~-` keep the deny, as does any cd "
        "or -C after a ln, mv or cp in the same command: run that one as a call of its own first."
    ),
    "wt_dir_unclear_note": (
        "{guard}: allowed, but unchecked: can't tell which directory this git checkout/switch "
        "runs in (a variable, a $( ) or a path that doesn't exist yet). It went through because "
        "the session stands in its own worktree or scratchpad. Make sure it lands there too: "
        "never $HOME, a repo's main checkout or another session's worktree. An absolute path "
        "with git -C lets the guard check it."
    ),
    "wt_foreign": (
        "{guard}: `{word}` is inside {ft}, a git worktree this session does not own. A hand-off "
        "carries a branch, an issue and a PR -- never a directory; another session may still be "
        "running in there, and it may be archived out from under you mid-turn.\nTo read that branch, stay here: `git log/diff/show "
        "<branch>`, `git show <branch>:<path>` -- worktrees of a repo share objects and refs.\nTo "
        "work on it, take your own worktree, one command, from anywhere: `{recipe}`, then `git "
        "merge --ff-only {branch}` inside it. If --ff-only fails, the histories have diverged: "
        "report that and stop.\nIf you made this worktree yourself, a worktree is yours when it "
        "lives under your scratchpad, or your transcript shows you starting in it, entering it "
        "with EnterWorktree(name=...), or making it with a `git worktree add` of your own; one a "
        "script or another session made is not, nor is one made again since. The recipe above "
        "is yours both ways.\nWorktree hygiene is the "
        "user's call, not a session's."
    ),
    "wt_dotdot_missing": (
        "{guard}: `{raw}` has a `..` after a directory that does not exist, so where it lands "
        "cannot be resolved. Spell the path without `..`."
    ),
    "wt_git_missing_owner": (
        "{guard}: git is missing, so worktree ownership cannot be checked. This is a gate and "
        "fails closed."
    ),
    "wt_home_unresolved_owner": (
        "{guard}: $HOME does not resolve, so worktree ownership cannot be checked. This is a "
        "gate and fails closed."
    ),
    "wt_enter_existing": (
        "{guard}: EnterWorktree(path=...) enters a worktree that already exists, with no check "
        "on whose it is -- the tool only requires that the path appear in `git worktree list`. "
        "The session that owns it may be archived mid-turn, and the directory goes away "
        "underneath the session that attached to it.\nTake your own instead, one command, from anywhere: `{recipe}`, then `git merge "
        "--ff-only <branch>` inside it to bring the branch you are resuming into your own "
        "directory. If --ff-only fails, the histories have diverged: report that and "
        "stop.\nNothing needs the other directory -- worktrees of a repo share objects and refs, "
        "so `git log/diff/show <branch>` and `git show <branch>:<path>` read it from here."
    ),
    # A label that waives a CI gate.
    "bypass_label": (
        "{guard}: the label `{label}`, which the bypass_labels setting lists, is a human's to apply, not a "
        "session's: it waives a CI gate, "
        "and a gate whose bypass the gated party can apply is not a gate. Split the change "
        "instead, or say in the PR body why it needs the waiver and leave the label for the "
        "user to add by hand."
    ),
    "bypass_label_unseen": (
        "{guard}: {unseen}, so the guard cannot tell whether it applies a bypass label "
        "(the bypass_labels setting: {labels}). Write the label literally in the command, or leave it for the "
        "user to add."
    ),
    # Why a post's body cannot be read before it is sent (languette.bodies), said inside a guard's own message.
    "body_run_time": "the body is built at run time ({v})",
    "body_unpaired": "the body comes from a heredoc this hook could not pair with its use",
    "body_heredoc_live": (
        "the body comes from a heredoc built at run time (an unquoted delimiter and a $ or backtick); "
        "quote the delimiter, <<'EOF'"
    ),
    "body_stdin": "the body comes from stdin and no heredoc on this command feeds it",
    "body_unresolved": "is not a path this hook can resolve (a $VAR, a glob, or a relative path after a cd)",
    "body_written_again": "is changed again in this same command (written {n} times)",
    "body_appended": "is appended to in this same command, so it holds its old text as well as the heredoc's",
    "body_not_heredoc": "is changed in this same command, and not from a heredoc that it holds unchanged",
    "body_unreadable": "cannot be read",
    # A GitHub comment that is not signed as an agent's.
    "signature_not_regex": (
        "{guard}: the signed_comments_signature setting `{pattern}` is not a regular expression "
        "({err}), so no comment's signature can be checked. Fix the setting, or empty it to skip the signature check."
    ),
    "signature_unread": "{guard}: {why}\n\n{signed}",
    "signature_opaque_body": (
        "{what}, so its signature cannot be checked before it is posted. Write it literally, "
        "in a heredoc in the same command, or in a file and pass --body-file <path>."
    ),
    "signature_body_file": (
        "the body file {path} {why}, so its signature cannot be checked before it is posted. Spell "
        "out the path, or write the file from a heredoc in this same command (cat > PATH <<'EOF' "
        "... EOF), or put the body in a heredoc and pass --body-file -."
    ),
    "signature_flag_shape": "the flag `{flag}` carries the body in a shape this hook does not read",
    "signature_input_not_json": (
        "the --input payload is not JSON this hook can read, so its signature cannot be "
        "checked. Write the JSON literally in a heredoc fed to --input -."
    ),
    "signature_graphql_not_literal": (
        "the graphql body is not a string literal this hook can read, so its signature "
        "cannot be checked. Pass it as a variable (-f body=..., or from a heredoc)."
    ),
    "signature_graphql_variable": (
        "the graphql {field} comes from ${name}, which this hook cannot read, so its "
        "signature cannot be checked. Pass the body as its own variable, -f body=... or "
        "from a heredoc in the same command."
    ),
    "signature_wrong": (
        "{guard}: this may post a GitHub comment under the user's login, so it must be signed as an agent's, "
        "or a reader takes it for the user's own words. Here {problems}. {shape} The "
        "signed_comments_opening and signed_comments_signature settings say what a signed comment looks like."
    ),
    # A GitHub comment that does not come from a bot's account.
    "signature_person": (
        "{guard}: this posts to GitHub as {login}, a person's account, so a reader takes it for that "
        "person's own words. Post it through the agent's GitHub App, whose login ends in [bot].{also}"
    ),
    "signature_mcp_account": (
        "{guard}: {tool} posts with its MCP server's own token, and this hook cannot read whose account "
        "that is, so it cannot tell that a bot posts it, and the signed_comments_mcp setting is `deny`. "
        "Post it with gh, through the agent's GitHub App.{also}"
    ),
    "signature_mcp_ask": (
        "{guard}: {tool} posts with its MCP server's own token, and this hook cannot read whose account "
        "that is. Approve only if that server posts as the agent's GitHub App, whose login ends in [bot]."
    ),
    "signature_mcp_unknown": (
        "{guard}: the signed_comments_mcp setting `{rule}` is not one of {rules}, so a post through a "
        "GitHub MCP tool is denied. Fix the setting, or empty it to deny such posts."
    ),
    "signature_account_unread": (
        "{guard}: this posts to GitHub, and gh could not say which account it posts as ({got}). "
        "Approve only if it posts through the agent's GitHub App, whose login ends in [bot]."
    ),
    "signature_also": " It is not signed as an agent's either: {problems}. {shape}",
    # A command the user runs, not an agent: the host, the crontab, a protected service.
    "judged": "{guard}: {why}",
    # A deny one rule's own switch turns off, where the guard's name does not give the setting.
    "switched": "{why} (Setting: {switch}.)",
    # guard-git-work-loss's two relaxations, which hold only where an agent works: a linked worktree
    # or the session's scratchpad, never $HOME or a repo's main checkout.
    "wl_add_all_paths": (
        "`git add -A <paths>` is blocked here: it passes only in a linked worktree or the session's "
        "scratchpad, run from there with no cd or -C. Drop the -A: `git add <paths>` stages the same "
        "changes, deletions included."
    ),
    "wl_reset_upstream": (
        "{why} `git reset --hard <remote>/<this branch>` passes only when it runs on its own, from a linked "
        "worktree or the session's scratchpad with no cd or -C, on a clean tree, and the branch tracks "
        "that same name or nothing."
    ),
    "wl_stow_adopt": (
        "`stow --adopt` moves each file that conflicts from the target directory into the package, "
        "overwriting the repo's copy; it survives only if committed. Commit or stash the package first; "
        "if adopting is meant, the user confirms it."
    ),
    "cron_remove": "`crontab -r` is blocked: it deletes the whole crontab with no undo. {way_user}",
    "rule_deny": "`{cmd}` is blocked by rule `{id}` in {file}: {why}. {way_user}",
    "rules_bad": (
        "{file} is invalid: {err}. Every Bash command is denied until it is fixed, because the guard "
        "cannot tell what it was meant to cover. Fix the file, or tell the user."
    ),
    "rules_cannot_look": (
        "the payload's cwd {cwd!r} is not a directory, so the repo's list cannot be found. "
        "A gate that cannot look fails closed: retry from the project directory."
    ),
    # A rule set's messages (languette/rules/): filled with the command word matched and way_user.
    "sudo_root": (
        "`{cmd}` is blocked: it runs the command as root, and an agent works as the user, never as root. "
        "{way_user}"
    ),
    "host_power": "`{what}` is blocked: it takes the machine down, with the user's session on it. {way_user}",
    "host_ctl": (
        "`{verb}` is blocked: it takes down the host or a service the "
        "user's session runs on. {way_user}"
    ),
    "host_sysv": "`{verb}` is blocked: it takes down a service the user's session runs on. {way_user}",
    "host_fork_bomb": (
        "`:(){{ :|:& }};:` is blocked: that is the fork-bomb shape, a function that pipes itself into "
        "itself in the background, and it freezes the machine. {way_user}"
    ),
    "protected_pattern_refused": "{pattern} (a pattern languette will not run: {why})",
    "protected_stop": (
        "`{verb}` is blocked: it stops a protected service, one the user's machine "
        "depends on (the protected_services setting). {way_user}"
    ),
    "ask_first_cannot_look": "ask-first: {err}. A gate that cannot look fails closed: retry from the project directory.",
    "ask_first_invalid": (
        "ask-first: {path} is invalid: {err}. Every Bash command is denied until it is fixed, "
        "because the guard cannot tell which commands the list meant to cover. Fix it with "
        "the Edit tool, or tell the user."
    ),
    "ask_first_times": "; this command runs it {n} times and has {have} unspent",
    "ask_first_cheaper": " Cheaper forms: {cheaper}.",
    "ask_first_need": (
        "`{id}` ({path}) needs the user's approval for each run{times}. Cost: {cost}.{cheaper}"
        " If a cheaper form answers the question, use it instead. Otherwise call AskUserQuestion: "
        "give the exact command, whole and in backticks (`{cmd}`; a fenced block if it holds a "
        "backtick), why it must run now, and the cost above, with one option labelled exactly \"{label}\" and one to skip. "
        "One approval is one run of the command the question shows; ask again before running it again."
    ),
    "ask_first_unattended": (
        "`{id}` ({path}) needs the user's approval for each run, and in {mode} no one is there to "
        "approve it: AskUserQuestion is denied unseen. Cost: {cost}.{cheaper} If a cheaper form "
        "answers the question, use it instead; otherwise leave `{cmd}` for the user to run."
    ),
    "hooks_skipped": (
        "{guard}: --no-verify, -n or core.hooksPath skips this repo's hooks, and that is the user's call, not "
        "yours: a hook that blocks a commit, push or merge is telling you something. "
        "`{cmd}` skips them {runs} time{runs_s} and has {have} "
        "unspent approval{have_s}. "
        "Better, fix what the blocking hook reported and run it without the flag. "
        "If the user must have the hooks skipped, call AskUserQuestion: give the exact "
        "command and why it cannot pass the hooks, with one option labelled exactly "
        "\"{label}\" and one to decline. One approval is one run; ask again "
        "before skipping the hooks again. {way}"
    ),
    # hooks_skipped where no one can approve (languette.verdict.NO_PROMPT).
    "hooks_skipped_unattended": (
        "{guard}: --no-verify, -n or core.hooksPath skips this repo's hooks, and that is the user's call, not "
        "yours: a hook that blocks a commit, push or merge is telling you something. "
        "`{cmd}` skips them {runs} time{runs_s}. In {mode} no one is "
        "there to approve skipping them: AskUserQuestion is denied unseen. Fix what the blocking hook "
        "reported and run it without the flag. {way}"
    ),
    "disks_way_out": (
        "Work on an image file in /tmp or the scratchpad instead; a real disk is the user's to write, so "
        "hand them the exact command."
    ),
    "disks_cd_moved": (
        "a `cd` earlier in this command may move the working directory into /dev and the hook cannot "
        "follow it. Name the target by a literal absolute path (/tmp/out.txt: the hook does not expand "
        "$VAR, $(...) or ~ here), or write the file with the Write tool instead of a redirect"
    ),
    "disks_refused": "`{what}` is blocked: {why}. {way_out}",
    "disks_blocked": "`{what} {raw}` is blocked: {abs_} is {kind}. {way_out}",
    "cross_session_way_out": (
        "Ask the user to send it themselves, or from a session that has not read untrusted content; "
        "/clear starts this one afresh."
    ),
    "cross_session_deny": (
        "{guard}: a message to {target} is blocked: {why}, and in "
        "{mode} no prompt can show the user what leaves the "
        "session. {way_out}"
    ),
    "ruleset_admin": (
        "guard-bypass-ruleset: `gh pr merge --admin` merges past the PR's required reviews and checks on "
        "the user's bypass. Merge without --admin, or with --auto to merge once the checks pass. "
        "Bypassing is the user's to do, from their own terminal."
    ),
    "ruleset_head_unknown": (
        "guard-bypass-ruleset: this {prog} push sends the current branch, and the hook can't "
        "tell which branch that is (another directory, or a detached HEAD), so it can't check "
        "whether the push goes around a rule that requires a pull request. Name the branch, "
        "written out: `{prog} push {remote} <branch>`."
    ),
    "ruleset_heads_unknown": (
        "guard-bypass-ruleset: this vcsh push sends the current branch of every repository, and the "
        "hook can't tell which branches those are, so it can't check whether a push goes around a "
        "rule that requires a pull request. Push one repository at a time, its branch written out: "
        "`vcsh <repo> push <remote> <branch>`."
    ),
    "ruleset_repo_unknown": (
        "guard-bypass-ruleset: this pushes to `{branch}` through remote `{remote}`, in a repository the "
        "hook can't find (a cd or -C it can't follow, or GIT_DIR), so it can't ask GitHub whether "
        "`{branch}` requires a pull request. An agent that pushes with your credentials can use "
        "your bypass. Run it from the repository, or with -C and its path written out."
    ),
    "ruleset_needs_pr": (
        "guard-bypass-ruleset: `{branch}` on {slug} requires a pull request, and this push would go "
        "around it on the user's bypass. Push a branch and open a PR. A direct push is the user's "
        "to make, from their own terminal."
    ),
    "ruleset_needs_mr": (
        "guard-bypass-ruleset: `{branch}` on {slug} is a protected branch no role may push to, so it "
        "takes a merge request, and this push would go around it on the user's bypass. Push a branch "
        "and open a merge request. A direct push is the user's to make, from their own terminal."
    ),
    "ruleset_gitlab_silent": (
        "guard-bypass-ruleset: this pushes to `{branch}` on {slug}, and GitLab couldn't say "
        "whether `{branch}` takes a merge request (glab missing, signed out, offline or "
        "an error):\n  glab api projects/{slug_q}/protected_branches/{branch_q}\n"
        "An agent that pushes with your credentials can use your bypass."
    ),
    "ruleset_github_silent": (
        "guard-bypass-ruleset: this pushes to `{branch}` on {slug}, and GitHub couldn't say "
        "whether `{branch}` requires a pull request (gh missing, signed out, offline or "
        "an error):\n  gh api repos/{slug}/rules/branches/{branch_q}\n"
        "An agent that pushes with your credentials can use your bypass."
    ),
    "ruleset_refused": (
        "guard-bypass-ruleset: {refused}, so the hook can't check whether it goes around a rule that "
        "requires a pull request. An agent that pushes with your credentials can use your bypass."
    ),
    "dup_body_opaque": (
        "{why}, so its text cannot be checked for an issue it closes. Write it literally, in a heredoc in the "
        "same command, or in a file and pass --body-file <path>."
    ),
    "dup_body_file": (
        "--body-file {v} {got}, so the body cannot be checked for an issue it closes. Write "
        "it to that path from a heredoc in this same command, or create the file in an "
        "earlier command and retry; spell the path out, since a variable set in an earlier "
        "command is invisible here."
    ),
    "dup_repo_unknown": (
        "{guard}: this PR would close #{n}, and the hook can't tell which repo it is opened "
        "on (no --repo, and the working directory's origin is not on GitHub or GitLab, or a cd "
        "moves it), so it can't check whether an open PR already references #{n}. Pass "
        "--repo owner/name, or read the issue first."
    ),
    "dup_github_silent": (
        "{guard}: this PR would close {repo}#{n}, and GitHub couldn't say whether an open PR "
        "already references it (gh missing, signed out, offline, an error, or a "
        "timeline past {page} events):\n"
        "  gh api repos/{repo}/issues/{n}/timeline\n"
        "Read the issue before opening a second PR on it."
    ),
    "dup_gitlab_silent": (
        "{guard}: this merge request would close {repo}#{n}, and GitLab couldn't say whether an "
        "open merge request already relates to it (glab missing, signed out, offline, an error, or "
        "a page past {page} merge requests):\n"
        "  glab api projects/{path}/issues/{n}/related_merge_requests\n"
        "Read the issue before opening a second merge request on it."
    ),
    "dup_open_mr": (
        "Merge request {named} is open and already relates to {issue}, which this merge request "
        "would close too, so this command is blocked. If this one replaces it, close {pr} first "
        "or say `Supersedes {pr}` in this description. If both are wanted, drop the closing "
        "keyword here and link the issue in prose."
    ),
    "dup_open": (
        "PR {named} is open and already references {issue}, which this PR would close "
        "too, so this command is blocked. If this PR replaces it, close "
        "{pr} first or say `Supersedes {pr}` in this body. If both "
        "are wanted, drop the closing keyword here and link the issue in prose."
    ),
    "sb_unreadable": (
        "{guard}: this deletes remote branch `{b}`, but the open-PR list could not be read (no auth, no "
        "network, a 20s timeout, or not a GitHub repo), so PRs stacked on it can't be checked. Confirm by "
        "hand first:\n{list}"
    ),
    "sb_unresolved": (
        "{guard}: this deletes a remote branch named by a variable or a glob, so the branch can't be "
        "resolved and checked for open PRs stacked on it. Confirm no open PR names it as base or head:\n{list}"
    ),
    "sb_other_repo": (
        "{guard}: this deletes a remote branch in a repository other than the current directory's "
        "(`git -C`, `--git-dir`, `GIT_DIR=`), so its open PRs can't be checked from here. Confirm none "
        "names the branch as base or head:\n"
        "  gh -R <owner>/<repo> pr list --state open --json number,baseRefName,headRefName"
    ),
    "sb_no_gh": (
        "{guard}: this deletes a remote branch, but `{cli}` is not installed, so open PRs or merge requests "
        "based on it can't "
        "be checked. Deleting a branch an open PR points at closes that PR silently."
    ),
    "sb_no_timeout": (
        "{guard}: this deletes a remote branch, but neither `timeout` nor `gtimeout` is installed "
        "(macOS: `brew install coreutils`), so the open-PR list can't be read without risking a hang. "
        "Deleting a branch an open PR points at closes that PR silently. Confirm by hand first:\n{list}"
    ),
    "sb_unparsed": (
        "{guard}: deleting remote branch `{b}`, but the open-PR list could not be parsed, so "
        "PRs stacked on it can't be checked."
    ),
    "sb_advice": (
        "A stacked PR is retargeted only when its base disappears because the base PR merged. Merge "
        "bottom-up with `gh pr merge --delete-branch` (which this hook never fires on), or retarget the "
        "dependents to their next base first:\n  gh pr list --base {b} --json number,title\n"
        "  gh pr edit <n> --base <new-base>"
    ),
    "sb_advice_gl": (
        "GitLab retargets a merge request only when its target branch is deleted as part of that "
        "branch's own merge. Merge bottom-up with `glab mr merge --remove-source-branch` (which this hook "
        "never fires on), or retarget the dependents first:\n  glab mr list --target-branch {b}\n"
        "  glab mr update <n> --target-branch <new-target>"
    ),
    "sb_base_open_gl": (
        "{guard}: `{b}` is the target branch of open merge request(s):\n{prs}"
        "\nDeleting it leaves every one of them aimed at a branch that is gone -- GitLab does not "
        "retarget a merge request whose target is deleted outside its merge.\n\n{advice}"
    ),
    "sb_head_open_gl": (
        "{guard}: `{b}` is the source branch of open merge request(s):\n{prs}"
        "\nDeleting it strands them and throws the work away. Merge or close the merge request first; "
        "`glab mr merge --remove-source-branch` deletes the branch the safe way."
    ),
    "sb_base_open": (
        "{guard}: `{b}` is the base branch of open PR(s):\n{prs}"
        "\nDeleting it closes every one of them -- GitHub does not retarget a PR whose base is "
        "deleted outside a merge, and each has to be reopened and retargeted by hand.\n\n{advice}"
    ),
    "sb_head_open": (
        "{guard}: `{b}` is the head branch of open PR(s):\n{prs}"
        "\nDeleting it closes them and throws the work away. Merge or close the PR first; "
        "`gh pr merge --delete-branch` deletes the branch the safe way."
    ),
    "gi_ask": (
        "Show the human the draft and wait for their yes: call AskUserQuestion with the title or number "
        "and the repo, one option labelled exactly \"{label}\" and one to decline. One yes is one write; "
        "ask again for the next. {way}"
    ),
    # gi_ask where no one can say yes (languette.verdict.NO_PROMPT).
    "gi_ask_unattended": "In {mode} no one is there to say yes: AskUserQuestion is denied unseen. {way}",
    "gi_unreadable": "{guard}: the command could not be read ({kind}), so this call could not be checked",
    "gi_batch": "{guard}: {n} issue creates, transfers or deletes in one call. One per human turn, never a batch.",
    "gi_loop": "{guard}: an issue create, transfer or delete inside a loop. One per human turn, never a batch.",
    "gi_transcript": (
        "{guard}: cannot read the session transcript to look for the user's yes, or record it as spent ({err}). "
        "{why} {ask}"
    ),
    "gi_door": "{guard}: {why} {ask}",
    "gi_query_unread": ("the graphql query is not written out in the command (an --input or @file, or a value built at "
                        "run time), so this call counts as an issue write"),
    "infra_times": "; it runs the rule {n} times and has {have} unspent approvals",
    "infra_need": (
        "`{cmd}` {what} (`{rule}`){times}. Cost: {cost}. Instead, look first: {instead}."
        " If the user then wants this run, call AskUserQuestion: give the exact command, whole and in "
        "backticks (a fenced block if it holds a backtick), why it must run now and the cost above, with one option labelled exactly \"{label}\" "
        "and one to skip. One approval is one run of the command the question shows; ask again before "
        "running it again."
    ),
    # infra_need where no one can approve (languette.verdict.NO_PROMPT); unattended_way follows once.
    "infra_unattended": (
        "`{cmd}` {what} (`{rule}`). Cost: {cost}. Instead, look first: {instead}. In {mode} no one is "
        "there to approve it: AskUserQuestion is denied unseen."
    ),
    "rd_not_allowed": (
        "`{what}` is blocked: only the scratchpad, /tmp, agent worktrees, generated directories "
        "({names}) and what LANGUETTE_RM_ALLOW lists may be removed recursively, and {abs_} is none of "
        "those. `git status --short {raw}` and `git clean -n {raw}` show what is there; `git rm` tracked "
        "files by path, and hand anything untracked to the user -- a directory they own can hold "
        "downloads and logs no session knows about. It is theirs to remove, or to allow in "
        "LANGUETTE_RM_ALLOW, by absolute path or, below the top level of $HOME or /, by name."
    ),
    "rd_symlink_out": (
        "`{what}` is blocked: {abs_} resolves through a symlink to {phys}, which is not a generated "
        "directory, the scratchpad, /tmp, an agent worktree or anything LANGUETTE_RM_ALLOW lists. rm "
        "follows a trailing slash into the link's target."
    ),
    "rm_malformed": (
        "{guard}: LANGUETTE_RM_ALLOW is malformed ({err}). Recursive rm and find -delete are "
        "blocked until it is fixed or unset; other commands run. It must be a colon-separated "
        "list of directory names (dist) or absolute paths (/srv/scratch), using only letters, "
        "digits and . _ @ + - ; a path may not hold a . or .. segment and may not be / or $HOME."
    ),
    "perm_malformed": (
        "{guard}: LANGUETTE_PERM_ALLOW is malformed ({err}). Recursive chown, chgrp and chmod, and "
        "chmod 777, are blocked until it is fixed or unset; other commands run. It must be a "
        "colon-separated list of absolute paths (/srv/scratch), using only letters, digits and "
        ". _ @ + - ; a path may not hold a . or .. segment and may not be / or $HOME."
    ),
    "perm_way_out": (
        "Spell the files out: chmod or chown the paths themselves, without -R (`git ls-files <dir>` lists "
        "what a sweep would touch), or sweep inside the scratchpad, /tmp or an agent worktree. Anything "
        "else is the user's; a sweep over a project tree is theirs to run, or to allow with "
        "LANGUETTE_PERM_ALLOW."
    ),
    "perm_not_allowed": (
        "`{what} {raw}` is blocked: only the scratchpad, /tmp, agent worktrees and paths named "
        "in LANGUETTE_PERM_ALLOW may be swept, and {abs_} is none of those. {way_out}"
    ),
    "pt_unseen": (
        "{guard}: the flag `{unseen}` looks like it carries text to post, but this hook doesn't recognise its "
        "shape and cannot see what it holds. Recognised: --body/--title/--comment/--subject (or "
        "-b/-t/-c), --body-file/--comment-file/-F/--input <path>, --label/--add-label, gh api "
        "-f/-F/--field/--raw-field. Use one of those, or {to_private}."
    ),
    "pt_what_body": "the body or title",
    "pt_what_field": "the `{name}` field",
    "pt_what_flag": "the `{name}` value",
    "pt_opaque": (
        "{guard}: {what} is built at run time ({opaque}) and no heredoc in this command feeds it, and the hook "
        "reads the text before the command runs, so it cannot check it. Give it text it can read: a heredoc inside this command that "
        "feeds it, or a file that exists before this call (written by an earlier call or the Write tool) "
        "named by a literal path: --body-file <path>, or -F <name>=@<path> in gh api. $TMPDIR, "
        "${{TMPDIR:-/tmp}} and $(mktemp) cannot be read, and a file this same command writes with a "
        "pipe, redirect or sed is not there yet; a heredoc to a literal path in this command counts. "
        "To post without the check, {to_private}."
    ),
    "pt_stdin": (
        "{guard}: the body comes from stdin (-F - / --input -) and there is no heredoc in the command, so it "
        "cannot be checked. Put the text in a heredoc in the same command, or in a file and pass "
        "--body-file <path>. To post without the check, {to_private}."
    ),
    "pt_body_file": (
        "{guard}: --body-file {bad} cannot be read, so the text about to be posted cannot be checked. Write it "
        "to that same path from a heredoc in this same command (cat > PATH <<EOF ... EOF, or tee PATH "
        "<<EOF) -- the gate reads the heredoc body directly, so the file need not exist yet. Otherwise "
        "create the file in an earlier command and retry. The path is resolved with the $VARs this "
        "same command assigns before it, after any cd in it, with . and .. collapsed; a variable set in "
        "an earlier command is invisible here, so spell the path out. To post without the check, "
        "{to_private}."
    ),
    "pt_terms_file": (
        "{guard}: the {option} option names {path}, which {why}, so text bound for a public repo cannot be "
        "judged, and every post to one is denied until it can be. Fix the path in the plugin's {option} "
        "option (/plugin configure languette@languette) or the file; a file with no terms in it is valid. "
        "To post without the check, {to_private}."
    ),
    "pt_terms_default": (
        "{guard}: the {option} option is unset, so {path} is read, and it {why}: text bound for a public repo "
        "cannot be judged, and every post to one is denied until it can be. Fix or remove that file, or set "
        "the {option} option (/plugin configure languette@languette); a file with no terms in it is valid. "
        "To post without the check, {to_private}."
    ),
    "pt_redacted": (
        "{guard}: the text about to be posted to a public repo held private detail. It is redacted "
        "({changes}) and the call goes through with the replacements."
    ),
    "pt_by_hand": (
        "{guard}: the text about to be posted to a public repo holds private detail to redact ({changes}), "
        "and the command is too tangled to rewrite safely: the same text stands outside what is posted, or "
        "this Claude Code cannot rewrite a call. Make the substitutions by hand, writing each replacement "
        "where its term was, and resend. To post without the check, {to_private}."
    ),
    "pt_file_redact": (
        "{guard}: a file in the post ({files}) holds private detail to redact ({changes}), including "
        "a home directory, a hostname or an address, or a term of your redacted terms file. A redaction "
        "rewrites the call, never a file's contents. Make the substitutions in the file, then repeat the "
        "post, or post the text inline. To post without the check, {to_private}."
    ),
    "pt_hits": (
        "{guard}: the text about to be posted to a public repo contains blocked term(s): "
        "{hits}. Private detail does not go on public GitHub, ever -- it stays in GitHub's "
        "history. Either {to_private} and link it from here, or rewrite the body without the term. Do "
        "not paraphrase it into something recognisable."
    ),
    "rt_no_reply": (
        "{guard}: review thread {tid} has no reply from {viewer} after the bot's last comment, or from "
        "a login the review_thread_logins setting lists, so "
        "resolving it would close a finding nobody answered. {do}"
    ),
    "rt_no_link": (
        "{guard}: the reply on review thread {tid} after the bot's last comment names no commit and no "
        "link (a sha of 7 to 40 hex characters, an https:// URL, or owner/repo#n), so the dismissal "
        "rests on nothing. {do}"
    ),
    "rt_unknown_thread": (
        "{guard}: this graphql call may resolve a review thread, and the guard cannot tell which review "
        "thread ({why}), so it cannot check that a bot's finding was answered. Put the query and any "
        "thread's PRRT_ id in the command literally, pass run-time values as GraphQL variables "
        "(-f name=value), or run gh alone with an absolute path to the query file. {do}"
    ),
    "rt_bad_wrapper": (
        "{guard}: the review_thread_gh_wrappers setting holds `{entry}`, which is not one command=login "
        "(a command's name, no path and not gh, then the login it acts as; a command once), so the guard "
        "cannot tell whose reply counts. Fix the setting, or empty it to read gh alone."
    ),
    "rt_unreadable": (
        "{guard}: this resolves review thread {tid}, and GitHub could not be read to check that a "
        "bot's finding on it was answered ({got}). Approve only if the thread was answered with "
        "the fix commit or a link to the record the dismissal rests on."
    ),
    "af_cwd_not_dir": "the payload's cwd {cwd} is not a directory, so the repo's list cannot be found",
    "af_label_shared": (
        "commands[{n}].approve_label '{label}' is shared with another command; a click must approve "
        "exactly one"
    ),
    "passed": "{text}",
    "bl_alone": (
        "is read at hook time, and another command in the same call could rewrite it before gh reads it; "
        "run the gh on its own"
    ),
    "bl_home": "names a home directory the guard cannot see",
    "bl_unresolved": "is built at run time, or holds a glob",
    "bl_relative": "is a relative path, and the guard cannot tell where the command stands",
    "bl_not_read": "is not read yet",
    "unreadable_file": "cannot be read ({err})",
    "json_invalid": "not JSON ({err})",
    "json_too_deep": "not JSON (nested too deep to parse)",
    "bl_input_stdin": "the --input payload comes from stdin and no heredoc in the command feeds it",
    "bl_heredoc_live": "the heredoc feeding --input is built at run time (an unquoted delimiter and a $ or backtick)",
    "bl_input_file": "the --input file `{src}` {err}",
    "br_alias": (
        "a `-c` override of an alias or a URL rewrite can turn any subcommand into a push, or any remote "
        "into another"
    ),
    "br_sub_live": "the subcommand `{x}` is built at run time",
    "br_remote_live": "the remote `{remote}` is built at run time",
    "br_refspec_live": "the refspec `{refspec}` is built at run time, so where it lands can't be read",
    "br_merge_live": "a `gh pr merge` word is built at run time and could be `--admin`",
    "br_gh_live": "the `gh` subcommand is built at run time and could be `pr merge --admin`",
    "sec_top": "the top level must be {{\"patterns\": [...]}}",
    "sec_not_object": "{where} is not an object",
    "sec_key_empty": "{where}.{key} must be a non-empty string",
    "sec_id_dup": "{where}.id '{id}' is a duplicate",
    "sec_id_shipped": "{where}.id '{id}' is a shipped rule's id",
    "sec_regex_long": "{where}.regex is longer than {max} characters",
    "sec_regex_bad": "{where}.regex does not compile ({err})",
    "sec_regex_refused": "{where}.regex is a pattern languette will not run: {why}",
    "sec_entropy": "{where}.entropy must be a number >= 0",
    "perm_blocked": "`{target}` is blocked: {why}. {way_out}",
    "wl_add_unknown": (
        "`git add {t}` is blocked: the guard does not know that option, so it cannot tell its value from "
        "a path. Spell it as `git add -h` lists it."
    ),
    "wl_add_no_value": "`git add {t}` is blocked: that option takes no value.",
    "wl_add_u": "`git add -u` with no path is blocked: stage by path.",
    "wl_commit_a": "`git commit -a` is blocked: it is `git add -u` in disguise. Stage by path, then commit.",
    "wl_stash_pop": (
        "`git stash pop` is blocked: the stash stack is shared across worktrees and pop can take another "
        "session's entry. Use `git stash apply <sha>` and drop the entry afterwards."
    ),
    "wl_stash_clear": (
        "`git stash clear` is blocked: the stash stack is shared across worktrees; it is not all yours to "
        "clear."
    ),
    "wl_stash_drop": (
        "bare `git stash drop` drops stash@{{0}}, which may be another session's. Name the entry: `git "
        "stash drop stash@{{n}}` after finding it by tag."
    ),
    "wl_force_push": (
        "bare `git push --force` is blocked. Rebasing a session branch is the one legitimate force: use "
        "`--force-with-lease <remote> <branch>`, never to the default branch ({branches})."
    ),
    "wl_delete_protected": "`{branch}` is protected: deleting it is blocked. Rebased work reaches it through a pull request.",
    "wl_lease_protected": (
        "`{branch}` is protected: `--force-with-lease` to it rewrites shared history. Rebased work "
        "reaches it through a pull request; if a force to it is meant, the user confirms it."
    ),
    "wl_discard": (
        "`git {sub} {wh}` is blocked: it discards every uncommitted change, same as reset --hard. Restore "
        "one path at a time, or ask the user."
    ),
    "wl_clean_f": (
        "`git clean -f` is blocked: it deletes untracked files, unrecoverably. `git clean -n` to list "
        "them, then remove by path."
    ),
    "wl_branch_delete_force": "`git branch --delete --force` is blocked: same as -D.",
    "wl_reset_hard": (
        "`git reset --hard` is blocked. It discards uncommitted work, and on a shared checkout that work "
        "may not be yours. Ask the user to run it themselves, or reach for a reversible move: `git "
        "revert`, a new branch off the good commit, `git stash`, `git reset --soft`/`--mixed`."
    ),
    "wl_add_whole": "`git add {t}` is blocked: stage by path, not the whole tree.",
    "wl_branch_D": (
        "`git branch -D` is blocked: it deletes unmerged work. `git branch -d` refuses when there is "
        "something to lose; if it refuses, that is the answer."
    ),
    "wl_add_needs_value": "`git add {t}` is blocked: it wants a value and has none.",
    "wl_add_unknown_short": (
        "`git add {t}` is blocked: the guard does not know `-{ch}`, so it cannot tell its value from a "
        "path."
    ),
    "wl_add_all": (
        "`git add -A` is blocked: stage by path. Where the worktree is $HOME it stages the home "
        "directory; elsewhere it sweeps in files a parallel session is working on."
    ),
}
# Said at the end of every AskUserQuestion ask outside NO_PROMPT: the same hand-over, for a run no one is watching.
MESSAGES["ask_way"] = "No one at the prompt? " + MESSAGES["unattended_way"]


def say(code, **blanks):
    """The message `code` with its blanks filled; a blank left out is a KeyError."""
    return MESSAGES[code].format(**blanks)


def listing():
    """The catalog as a markdown page, grouped by the first word of each code."""
    groups = {}
    for code, template in MESSAGES.items():
        groups.setdefault(code.split("_")[0], []).append((code, template))
    out = ["# Messages", "",
           "Generated: regenerate with `python -m languette.messages > docs/messages.md`.", ""]
    for prefix in sorted(groups):
        out += [f"## {prefix}", "", "```"]
        out += [f"{code}: " + template.replace("\n", "\n    ") for code, template in groups[prefix]]
        out += ["```", ""]
    return "\n".join(out)


if __name__ == "__main__":
    print(listing(), end="")
