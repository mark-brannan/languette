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
    # Why no AskUserQuestion reaches the user from this call (languette.verdict.no_approver).
    "no_approver_mode": "In {mode} no one is there to approve it: AskUserQuestion is denied unseen.",
    "no_approver_subagent": "A subagent can't ask for that approval: it has no AskUserQuestion.",
    # The way on after no_approver_subagent, as unattended_way is after no_approver_mode.
    "subagent_way": (
        "Don't work around it: finish what doesn't need it, then say in your report what the call is "
        "for, with the exact call. The session that started you can ask the user."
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
    # The notes one guard gives on one call it passed, each a message of its own.
    "notes": "{notes}",
    "guard_crashed": (
        "{guards}: crashed ({kind}: {err}), so this call was not checked for what it guards against. The bug is in "
        "languette, not in the call, which may go ahead. Check yourself what it changes."
    ),
    "syntax_check_backed_up": (
        "require-well-formed: crashed ({kind}: {err}), but its backup reads this command as well formed, so it may go "
        "ahead. The bug is in languette, not in the command: tell the user."
    ),
    "backup_timed_out": (
        "require-well-formed: crashed ({kind}: {err}), and its backup did not finish ({why}), so nothing checked whether "
        "this command is broken. It may go ahead. The crash is a bug in languette, not in the command: tell the user."
    ),
    "backup_refused": (
        "require-well-formed: crashed ({kind}: {err}), and its backup says this command is broken ({why}). Nothing "
        "ran. If part of it is meant as plain text, quote or escape it; otherwise fix it and run it again. The crash "
        "is a bug in languette: tell the user"
    ),
    "syntax_check_crashed": (
        "require-well-formed: crashed ({kind}: {err}), and its backup could not read this command either, so nothing "
        "can tell whether it is broken, and it did not run. The bug is in languette, so rewriting the command will not help. Tell the user, who can turn this "
        "check off until it is fixed: languette config require_well_formed=false"
    ),
    "user_config_nowhere": "neither $HOME nor $XDG_CONFIG_HOME is set, so the user's {name} cannot be looked for: a gate that cannot look fails closed",
    "not_read": (
        "require-well-formed: allowed, but no guard checked this command: {err}. Check yourself what it "
        "deletes, pushes and posts."
    ),
    "too_deep": (
        "require-well-formed: this command is too big to check: {err}. Nothing ran. "
        "Every $( ), ( ), {{ }}, backtick, if, case and do adds the depth it stands at, "
        "and so does every &&, || and | (a chain nests one level per operator). "
        "Split it into several smaller commands, or nest less"
    ),
    "unparsed": (
        "require-well-formed: are you sure? This command looks broken ({rung}: {err}). Nothing ran. "
        "If part of it is meant as plain text, quote or escape it; otherwise fix it and run it again"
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
    "rd_root": "that is the root of the filesystem",
    "rd_home": "that is $HOME itself",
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
    "wt_dir_unclear_note": (
        "{guard}: allowed, but unchecked: can't tell which directory or repository this git "
        "checkout/switch runs in (a variable, a $( ), `cd -` or a path that doesn't exist yet). Make "
        "sure it is not $HOME, a repo's main checkout or another session's worktree. An absolute path "
        "with git -C lets the guard check it."
    ),
    "wt_foreign": (
        "{guard}: allowed, but `{word}` is inside {ft}, a git worktree this session does not own. Another "
        "session may still be running in there, and it may be archived out from under you mid-turn. Unless "
        "you were sent there, change nothing in it.\nTo read that branch, stay here: `git log/diff/show "
        "<branch>`, `git show <branch>:<path>` -- worktrees of a repo share objects and refs.\nTo "
        "work on it, take your own worktree, one command, from anywhere: `{recipe}`, then `git "
        "merge --ff-only {branch}` inside it. If --ff-only fails, the histories have diverged: "
        "report that and stop.\nIf you made this worktree yourself, a worktree is yours when it "
        "lives under your scratchpad, the brief you were started with as a subagent names its path, "
        "or your transcript shows you starting in it, entering it "
        "with EnterWorktree(name=...), or making it with a `git worktree add` of your own; one a "
        "script or another session made is not, nor is one made again since. The recipe above "
        "is yours both ways.\nWorktree hygiene is the "
        "user's call, not a session's."
    ),
    "wt_enter_existing": (
        "{guard}: allowed, but EnterWorktree(path=...) enters a worktree that already exists, with no check "
        "on whose it is -- the tool only requires that the path appear in `git worktree list`. "
        "The session that owns it may be archived mid-turn, and the directory goes away "
        "underneath the session that attached to it.\nUnless you were sent there, take your own instead, one command, from anywhere: `{recipe}`, then `git merge "
        "--ff-only <branch>` inside it to bring the branch you are resuming into your own "
        "directory. If --ff-only fails, the histories have diverged: report that and "
        "stop.\nReading needs no other directory -- worktrees of a repo share objects and refs, "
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
        "{guard}: allowed, but unchecked: {unseen}, so the guard cannot tell whether it applies a bypass "
        "label (the bypass_labels setting: {labels}). One of those is the user's to add, never a session's."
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
    "signature_unread": "{guard}: allowed, but unchecked: {why}\n\n{signed}",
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
        "{guard}: allowed, but unchecked: this posts to GitHub, and gh could not say which account it posts "
        "as ({got}). It should post through the agent's GitHub App, whose login ends in [bot]."
    ),
    "signature_also": " It is not signed as an agent's either: {problems}. {shape}",
    # A command the user runs, not an agent: the host, the crontab, a protected service.
    "judged": "{guard}: {why}",
    # The last line of every deny, added where the runner writes it (run._out).
    "versioned": "{why}\n\nlanguette {version}",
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
        "`{id}` ({path}) needs the user's approval for each run. {nobody} Cost: {cost}.{cheaper} If a "
        "cheaper form answers the question, use it instead; otherwise leave `{cmd}` unrun."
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
    # hooks_skipped where no one can be asked (languette.verdict.no_approver).
    "hooks_skipped_unattended": (
        "{guard}: --no-verify, -n or core.hooksPath skips this repo's hooks, and that is the user's call, not "
        "yours: a hook that blocks a commit, push or merge is telling you something. "
        "`{cmd}` skips them {runs} time{runs_s}. {nobody} Fix what the blocking hook "
        "reported and run it without the flag. {way}"
    ),
    "disks_way_out": (
        "Work on an image file in /tmp or the scratchpad instead; a real disk is the user's to write, so "
        "hand them the exact command."
    ),
    "disks_refused": "`{what}` is blocked: {why}. {way_out}",
    "disks_blocked": "`{what} {raw}` is blocked: {abs_} is {kind}. {way_out}",
    "cross_session_way_out": (
        "Ask the user to send it themselves, or from a session that has not read untrusted content; "
        "/clear starts this one afresh."
    ),
    "cross_session_deny": (
        "{guard}: a message to {target} is blocked: this session read untrusted content ({read}), and in "
        "{mode} no prompt can show the user what leaves the "
        "session. {way_out}"
    ),
    "ruleset_admin": (
        "guard-bypass-ruleset: `gh pr merge --admin` merges past the PR's required reviews and checks on "
        "the user's bypass. Merge without --admin, or with --auto to merge once the checks pass. "
        "Bypassing is the user's to do, from their own terminal."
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
    "dup_body_opaque": (
        "{guard}: allowed, but unchecked: {why}, so the body was not read for an issue it closes. If it "
        "closes one, check that no other open PR already does."
    ),
    "dup_body_file": (
        "{guard}: allowed, but unchecked: --body-file {v} {got}, so the body was not read for an issue it "
        "closes. If it closes one, check that no other open PR already does."
    ),
    "dup_repo_unknown": (
        "{guard}: allowed, but unchecked: this PR would close #{n}, and the hook can't tell which repo it is "
        "opened on (no --repo, and the working directory's origin is not on GitHub or GitLab, or a cd "
        "moves it). Check that no other open PR already references #{n}."
    ),
    "dup_github_silent": (
        "{guard}: allowed, but unchecked: this PR would close {repo}#{n}, and GitHub couldn't say whether an "
        "open PR already references it (gh missing, signed out, offline, an error, or a "
        "timeline past {page} events):\n"
        "  gh api repos/{repo}/issues/{n}/timeline"
    ),
    "dup_gitlab_silent": (
        "{guard}: allowed, but unchecked: this merge request would close {repo}#{n}, and GitLab couldn't say "
        "whether an open merge request already relates to it (glab missing, signed out, offline, an error, or "
        "a page past {page} merge requests):\n"
        "  glab api projects/{path}/issues/{n}/related_merge_requests"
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
        "{guard}: allowed, but unchecked: this deletes remote branch `{b}`, and the open-PR list could not be "
        "read (no auth, no network, a 20s timeout, or not a GitHub repo). Deleting a branch an open PR points "
        "at closes that PR silently; check:\n{list}"
    ),
    "sb_unresolved": (
        "{guard}: allowed, but unchecked: this deletes a remote branch named by a variable or a glob. Deleting "
        "a branch an open PR points at closes that PR silently; check that none names it as base or head:\n{list}"
    ),
    "sb_other_repo": (
        "{guard}: allowed, but unchecked: this deletes a remote branch in a repository other than the current "
        "directory's (`git -C`, `--git-dir`, `GIT_DIR=`). Deleting a branch an open PR points at closes that "
        "PR silently; check that none names it as base or head:\n"
        "  gh -R <owner>/<repo> pr list --state open --json number,baseRefName,headRefName"
    ),
    "sb_no_gh": (
        "{guard}: allowed, but unchecked: this deletes a remote branch, and `{cli}` is not installed, so open "
        "PRs or merge requests based on it can't be listed. Deleting a branch an open PR points at closes that "
        "PR silently."
    ),
    "sb_unparsed": (
        "{guard}: allowed, but unchecked: this deletes remote branch `{b}`, and the open-PR list could not be "
        "parsed. Deleting a branch an open PR points at closes that PR silently."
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
    # gi_ask where no one can be asked (languette.verdict.no_approver).
    "gi_ask_unattended": "{nobody} {way}",
    "gi_batch": "{guard}: {n} issue creates, transfers or deletes in one call. One per human turn, never a batch.",
    "gi_loop": "{guard}: an issue create, transfer or delete inside a loop. One per human turn, never a batch.",
    "gi_transcript": (
        "{guard}: cannot read the session transcript to look for the user's yes, or record it as spent ({err}). "
        "{why} {ask}"
    ),
    "gi_door": "{guard}: {why} {ask}",
    "infra_times": "; it runs the rule {n} times and has {have} unspent approvals",
    "infra_need": (
        "`{cmd}` {what} (`{rule}`){times}. Cost: {cost}. Instead, look first: {instead}."
        " If the user then wants this run, call AskUserQuestion: give the exact command, whole and in "
        "backticks (a fenced block if it holds a backtick), why it must run now and the cost above, with one option labelled exactly \"{label}\" "
        "and one to skip. One approval is one run of the command the question shows; ask again before "
        "running it again."
    ),
    # infra_need where no one can be asked (languette.verdict.no_approver), whose way follows once.
    "infra_unattended": (
        "`{cmd}` {what} (`{rule}`). Cost: {cost}. Instead, look first: {instead}. {nobody}"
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
        "{guard}: allowed, but unchecked: the flag `{unseen}` looks like it carries text to post, in a shape "
        "this hook doesn't read. Make sure that text holds no private detail."
    ),
    "pt_what_body": "the body or title",
    "pt_what_field": "the `{name}` field",
    "pt_what_flag": "the `{name}` value",
    "pt_opaque": (
        "{guard}: allowed, but unchecked: {what} is built at run time ({opaque}), so the hook could not read it. "
        "Make sure that text holds no private detail."
    ),
    "pt_stdin": (
        "{guard}: allowed, but unchecked: the body comes from stdin (-F - / --input -) and there is no heredoc in "
        "the command. Make sure that text holds no private detail."
    ),
    "pt_body_file": (
        "{guard}: allowed, but unchecked: --body-file {bad} cannot be read before the command runs. Make sure "
        "that text holds no private detail."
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
        "{guard}: the text about to be posted to a public repo holds private detail to redact, given here by its "
        "line in your redacted terms file and what to write instead ({changes}), and the command is too tangled "
        "to rewrite safely: the same text stands outside what is posted, "
        "part of what is posted cannot be read, or this Claude Code cannot rewrite a call. Make the substitutions by hand, writing each replacement "
        "where its term was, and resend. To post without the check, {to_private}."
    ),
    "pt_file_redact": (
        "{guard}: a file in the post ({files}) holds private detail to redact, such as "
        "a home directory, a hostname or an address, given here by its line in your redacted terms file and "
        "what to write instead ({changes}). A redaction "
        "rewrites the call, never a file's contents. Make the substitutions in the file, then repeat the "
        "post, or post the text inline. To post without the check, {to_private}."
    ),
    "pt_hits": (
        "{guard}: the text about to be posted to a public repo contains blocked term(s), "
        "given here by their line in your blocked terms file: {hits}. Open the file at that line to see the "
        "term. Private detail does not go on public GitHub, ever -- it stays in GitHub's "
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
    "rt_use_command": (
        "{guard}: a raw gh api graphql call may not resolve a review thread here: the "
        "review_thread_resolve_command setting names the command that does. This denies the raw call, not "
        "resolving the thread. Run this instead, alone in its call: {run}"
    ),
    "rt_unknown_thread": (
        "{guard}: allowed, but unchecked: this graphql call may resolve a review thread, and the guard cannot "
        "tell which ({why}). {do}"
    ),
    "rt_bad_wrapper": (
        "{guard}: the review_thread_gh_wrappers setting holds `{entry}`, which is not one command=login "
        "(a command's name, no path and not gh, then the login it acts as; a command once), so a "
        "resolve through that command is allowed, but unchecked. Fix the setting, or empty it to read gh alone."
    ),
    "rt_unreadable": (
        "{guard}: allowed, but unchecked: this resolves review thread {tid}, and GitHub could not be read to "
        "check that a bot's finding on it was answered ({got}). The answer names the fix commit or links the "
        "record the dismissal rests on."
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
        "session's entry. To test without your changes, skip the stash: `git worktree add --detach "
        "<new dir> HEAD` and run the test there. To put back what you already stashed, find it with "
        "`git stash list --format='%H %gd %gs'` and `git stash apply <sha>`; then list again and "
        "`git stash drop stash@{{n}}` for that sha."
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
