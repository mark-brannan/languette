"""guard-git-work-loss's walk and its handler (languette/rules/guard_git_work_loss.py is
the rule set): the git moves that throw work away, and that an agent session never has a
good reason to make, are denied (two are asked about: `stow --adopt`, a lease push to a default branch). The spec is
features/guard-git-work-loss.feature. The `work-losses` test reads each segment's git or
stow call from its words alone; the `tree-state` handler reads the facts the relaxations
and the default branches turn on, from git in the payload's cwd, and gives the verdict.

  blanket staging   git add -A / --all / . / ./ / -u with no path, git commit -a; -A with paths
                    is allowed where an agent works (below), when every path resolves strictly
                    inside the tree: pathspec magic, globs and shell expansions do not
                    (all of it is allowed in a repository the same command's `git init` makes: _made)
  stash pop/drop    pop, a bare drop, clear: the stash stack is shared across worktrees
  force push        bare --force / -f / +refspec; --force-with-lease to the default branch asks;
                    deleting it. The default branches are the remotes' HEAD refs and main and master
                    beside them (a moved HEAD adds a branch, never removes one)
  discard           git checkout . / git restore . / git clean -f / git reset --hard
                    (allowed when `git status --porcelain` (config-proof) in the payload's cwd is empty;
                    reset --hard to <remote>/<current branch> too, where an agent works or in a linked
                    worktree one of its calls made, in the directory a cd or git -C puts it in: _reset_at)
  branch -D         and --delete --force
  stow --adopt      asks: it moves each conflicting file from the target into the package,
                    overwriting the repo's copy; -D and -R alone only touch links

Where an agent works: the payload's cwd is in this session's scratchpad or in a
linked worktree (git's own --git-dir differs from --git-common-dir) that is the
session's own: one its transcript shows a cwd of the session's inside, reached by a
route guard-worktrees vouches for (languette.worktree_reaches.in_own_place), whether
that guard is on or not. Its toplevel is not $HOME. $HOME and a repo's main checkout are where the user
works, so neither relaxation holds there.

Each rule has its own switch, CLAUDE_PLUGIN_OPTION_GUARD_GIT_WORK_LOSS_<RULE>,
and is skipped only when it is exactly `false`. `yadm` and `vcsh` are git. The command is
read through languette.scan: heredoc bodies dropped, quotes removed, git found
behind wrappers and in `sh -c` bodies, a quoted message that names a flag is
not the flag. git takes any unambiguous prefix of a long option, so --har is
--hard. stow is recognised by the shape of the command, installed or not; it reads
options with Getopt::Long, so --adopt is any prefix of it (--ado), the options
bundle (-nvd dir), and --adopt may stand before, between or after the package names.
A package under -D is only unlinked; --adopt asks when some package is stowed (the
default) or restowed, and not on a dry run (-n, --simulate). A command that is not a string
is read as its JSON text, and each string the JSON holds is judged as a command of its own.
"""

import json
import os
import re

from languette import paths
from languette import scan as sw
from languette.cd_tracking import cwds
from languette.git_calls import UnreadOption
from languette.lexicon import _getopt
from languette.messages import say
from languette.refs import FALLBACK, default_branches, git_asker
from languette.verdict import Need, Refuse, ask, deny, option_key
from languette.worktree_reaches import in_own_place


class Ask(Refuse):
    # Subclasses Refuse only so _judge and tree_state carry it up the same path; it asks, not denies.
    pass


class _Placed(Refuse):
    # `git add -A <paths>`: denied unless _judge finds the command runs where an agent works
    # and every path lands strictly inside its tree.
    def __init__(self, msg, names):
        super().__init__(msg)
        self.names = names


# git subcommand -> the rule that judges it; _switch names the rule's own switch.
RULE = {"add": "BLANKET_STAGING", "commit": "BLANKET_STAGING", "stash": "STASH", "push": "FORCE_PUSH",
        "checkout": "DISCARD", "restore": "DISCARD", "clean": "DISCARD", "reset": "DISCARD",
        "branch": "BRANCH_DELETE"}
_WHOLE = re.compile(r"(?:\.|\./|\./\*|:/|:/\.|\*)\Z")
# A pathspec the guard cannot resolve to one place: magic (`:(top)`, `:/`, `:!x`, `:^x`), a glob,
# or a word the shell expands ($PWD, $(pwd), `pwd`, ~, {a,b}).
_UNRESOLVED = re.compile(r"\A[:~]|[$`*?\[{}]")
STATUS_TIMEOUT = 5
STOW = re.compile(r"(?:^|/)stow\Z")
# stow's own option table (its Getopt::Long spec), as scan.getopt reads it: option -> words its
# value takes. Like git, stow takes any unambiguous prefix of a long name.
_STOW = {**{"--" + o: 0 for o in "adopt compat dotfiles no-folding simulate no verbose help version stow delete "
                                 "restow".split()},
         **{"--" + o: 1 for o in "dir target ignore defer override".split()}, "-d": 1, "-t": 1}
_STOW_SHORT = {"-n": "--simulate", "-v": "--verbose", "-p": "--compat", "-S": "--stow", "-D": "--delete",
               "-R": "--restow", "-V": "--version", "-h": "--help"}
# Words that re-aim the tree a discard is judged in, or the config git reads. A git global
# option naming a tree or config counts only as one of git's own (`sh -c` is not git's -c);
# the environment's spelling and any config naming a work tree count in any word. A cd,
# pushd, popd or wrapper chdir is paths.moves_directory's.
_AIM_ANY = re.compile(r"(?:GIT_(?:DIR|WORK_TREE|COMMON_DIR|INDEX_FILE|CONFIG\w*)=.*|.*core\.worktree=.*)\Z", re.I)


def _reaimed(scans):
    """Some word of the command re-aims the tree or the config: an environment or config word
    anywhere, or a global option of any git call in any scanned text."""
    for (s, nested) in scans:
        if any(k == "w" and _AIM_ANY.match(w) for k, w in zip(s.k, s.w)):
            return True
        for a, b in s.segments():
            g = sw.cmd_index(s, a, b, sw.GIT, nested) if a <= b else None
            call = sw.GitCall(s, a, g, b) if g is not None else None
            if call and (call.places or call.configs):
                return True
    return False


# `git init`'s options, as scan.getopt reads them: option -> words its value takes.
# _INIT_ELSEWHERE puts the repository somewhere else, or makes one with no work tree.
_INIT = {"--quiet": 0, "--bare": 0, "--shared": 0, "--template": 1, "--separate-git-dir": 1, "--object-format": 1,
         "--ref-format": 1, "--initial-branch": 1, "-q": 0, "-b": 1}
_INIT_ELSEWHERE = frozenset(("--bare", "--separate-git-dir"))


def _has(t, ch):
    """A single-dash cluster holding `ch`: -Av has A."""
    return re.fullmatch(r"-[A-Za-z0-9]*" + ch + r"[A-Za-z0-9]*", t) is not None


def _dst(t):
    t = t[1:] if t.startswith("+") else t
    return t.split(":", 1)[1] if ":" in t else t


def _add(a):
    opts, at = sw.add_options(a)
    names = [a[i] for i in at]
    if "help" in opts:
        return
    for t in names:
        if _WHOLE.match(t):
            raise Refuse(say("wl_add_whole", t=t))
    every = "all" in opts or "no-ignore-removal" in opts
    upd = "update" in opts or "renormalize" in opts
    listed = "pathspec-from-file" in opts     # the paths are in a file the guard does not read
    paths = len(names)
    if every:
        if paths and not listed and not any(_UNRESOLVED.search(t) for t in names):
            raise _Placed(say("wl_add_all"), names)
        raise Refuse(say("wl_add_all"))
    if upd and not paths:
        raise Refuse(say("wl_add_u"))


def _commit(a):
    if any(sw.long_option(t, "--all", "commit") or _has(t, "a") for t in a):
        raise Refuse(say("wl_commit_a"))


def _stash(a):
    words = [t for t in a if not t.startswith("-")]
    op, refs = (words[0], len(words) - 1) if words else ("", 0)
    if op == "pop":
        raise Refuse(say("wl_stash_pop"))
    if op == "clear":
        raise Refuse(say("wl_stash_clear"))
    if op == "drop" and not refs:
        raise Refuse(say("wl_stash_drop"))


def _default(branches):
    return re.compile(r"(?:refs/heads/)?(?:" + "|".join(map(re.escape, branches)) + r")\Z")


def _push_may_hurt(a):
    """Whether a push could force, lease, delete or colon-refspec: only then does the default branch matter."""
    return any(t.startswith((":", "+", "--force", "--delete")) or sw.long_option(t, "--force", "push") or sw.long_option(t, "--delete", "push")
               or _has(t, "f") or _has(t, "d") for t in a)


def _push(doc, a):
    if not _push_may_hurt(a):
        return
    branches = yield from _default_branches(doc)
    main = _default(branches)
    force = lease = delete = False
    protected_branch = ""  # the default branch this push targets, or "" if none
    for t in a:
        if t.startswith("--force-with-lease=") or (t.startswith("--force-") and (
                sw.long_option(t, "--force-with-lease", "push") or sw.long_option(t, "--force-if-includes", "push"))):
            lease = True
            continue
        if sw.long_option(t, "--force", "push") or _has(t, "f"):
            force = True
        elif sw.long_option(t, "--delete", "push") or _has(t, "d"):
            delete = True
        elif t.startswith("+"):
            force = True
        elif t.startswith(":") and main.match(_dst(t)):
            delete = True
            protected_branch = _dst(t).removeprefix("refs/heads/")
        elif not t.startswith("-") and main.match(_dst(t)):
            protected_branch = _dst(t).removeprefix("refs/heads/")
    if force:
        raise Refuse(say("wl_force_push", branches=', '.join(branches)))
    if protected_branch and delete:
        raise Refuse(say("wl_delete_protected", branch=protected_branch))
    if protected_branch and lease:
        raise Ask(say("wl_lease_protected", branch=protected_branch))


def _discard(sub, a):
    staged = wt = False
    wh = ""
    for t in a:
        staged = staged or t == "-S" or sw.long_option(t, "--staged", sub) or _has(t, "S")
        wt = wt or t == "-W" or sw.long_option(t, "--worktree", sub) or _has(t, "W")
        if _WHOLE.match(t):
            wh = t
    if wh and not (sub == "restore" and staged and not wt):
        raise Refuse(say("wl_discard", sub=sub, wh=wh))


def _clean(a):
    force = any(sw.long_option(t, "--force", "clean") or _has(t, "f") for t in a)
    dry = any(sw.long_option(t, "--dry-run", "clean") or _has(t, "n") for t in a)
    if force and not dry:
        raise Refuse(say("wl_clean_f"))


def _branch(a):
    delete = force = False
    for t in a:
        if t == "-D" or _has(t, "D"):
            raise Refuse(say("wl_branch_D"))
        delete = delete or t == "-d" or sw.long_option(t, "--delete", "branch") or _has(t, "d")
        force = force or t == "-f" or sw.long_option(t, "--force", "branch") or _has(t, "f")
    if delete and force:
        raise Refuse(say("wl_branch_delete_force"))


def _reset(a):
    if any(sw.long_option(t, "--hard", "reset") for t in a):
        raise Refuse(say("wl_reset_hard"))


def _short(t, ch):
    """A single-dash cluster holding `ch` before any glued value: -fde, -fe!* and -e!* hold e."""
    return re.match(r"-[A-Za-z0-9]*" + ch, t) is not None and not t.startswith("--")


def _exclude(t):
    """clean's --exclude, in any unambiguous prefix, separate or `=` form."""
    return sw.long_option(t, "--exclude", "clean")


def _own_command(s, a, b, g):
    """The git at g is the segment's own command: nothing but VAR=x assignments, or `env`
    and assignments, stand before it. A wrapper (ssh, docker exec, watch, nsenter, ...) runs
    git elsewhere or later, where the status read here says nothing."""
    c = sw.seg_cmd(s, a, b)
    if c == g:
        return True
    return (c is not None and sw.basename(s.w[c]) == "env"
            and all(s.k[i] == "w" and sw._ASSIGN.match(s.w[i]) for i in range(c + 1, g)))


def _where_agents_work(doc, cwd, made=False):
    """True when cwd's toplevel is this session's own: inside its scratchpad, or a linked
    worktree that is its own (in_own_place, which reads `made`), and is not $HOME's: then the
    toplevel, else "". Another session's worktree, a repo's main checkout outside the scratchpad, and $HOME, are the user's. Any failure to ask is "", as is a toplevel of /."""
    home = (doc.env or {}).get("HOME") or ""
    if not home.startswith("/"):
        return ""
    try:
        rc, out, _ = yield Need("run", cwd, STATUS_TIMEOUT, "git", "rev-parse", "--path-format=absolute",
                                "--show-toplevel", "--git-dir", "--git-common-dir")
        lines = out.splitlines()
        if rc != 0 or len(lines) != 3:
            return ""
        top, gdir, common = lines
        top = yield Need("path", "realpath", top)
        if top in ("", "/") or top == (yield Need("path", "realpath", home)):
            return ""
        linked = (yield Need("path", "realpath", gdir)) != (yield Need("path", "realpath", common))
        return top if (yield from in_own_place(doc, top, linked, made)) else ""
    except Exception:  # noqa: BLE001
        return ""


def _upstream_target(args):
    """(R, X) of `reset --hard R/X`, given only --hard and -q beside it; else None."""
    refs = [t for t in args if not t.startswith("-")]
    flags = [t for t in args if t.startswith("-")]
    remote, _, branch = refs[0].partition("/") if len(refs) == 1 else ("", "", "")
    if not remote or not branch:
        return None
    if not all(sw.long_option(t, "--hard", "reset") or t == "-q" or sw.long_option(t, "--quiet", "reset") for t in flags):
        return None
    return remote, branch


def _own_upstream(cwd, remote, branch):
    """True when HEAD is refs/heads/<branch>, <remote>/<branch> resolves to the remote-tracking
    ref of that name (not a local ref or tag that shadows it), and the branch tracks that
    ref or nothing. Read from git, not from @{u} alone."""
    rc, out, _ = yield Need("run", cwd, STATUS_TIMEOUT, "git", "rev-parse", "--symbolic-full-name",
                            "HEAD", f"{remote}/{branch}")
    if rc != 0 or out.split() != ["refs/heads/" + branch, f"refs/remotes/{remote}/{branch}"]:
        return False
    rc, out, _ = yield Need("run", cwd, STATUS_TIMEOUT, "git", "for-each-ref", "--format=%(upstream)",
                            "refs/heads/" + branch)
    return rc == 0 and out.strip() in ("", f"refs/remotes/{remote}/{branch}")


def _nothing_to_lose(doc, sub, args, at=None):
    """True when the discard `sub args` loses nothing uncommitted: no word of the command moves
    or re-aims the tree (or `at` is the directory they put it in, from _reset_at, and is read
    in place of the cwd), no other segment of it can run before the discard and dirty the tree (the status is read before the command runs), the payload's cwd is a git work
    tree with a clean status and no file marked assume-unchanged or skip-worktree, and
    the discard is not one that reaches past the status (clean -x) or drops a commit
    (reset to a ref). The one reset to a ref that passes is to <remote>/<current branch>,
    where agents work (_where_agents_work, _own_upstream); it drops any commit the branch
    has ahead of that remote, which this check does not look for (the reflog keeps them).
    Any failure to ask is False."""
    cwd = at or doc.payload.get("cwd")
    if not isinstance(cwd, str) or not cwd.startswith("/"):
        return False
    upstream = _upstream_target(args) if sub == "reset" else None
    if sub == "reset" and not upstream and any(not t.startswith("-") and t != "HEAD" for t in args):
        return False
    if sub == "clean" and any(_short(t, "x") or _short(t, "X") or _short(t, "e") or _exclude(t) for t in args):
        return False  # -x/-X, and -e '!pat' un-ignoring, reach files the status does not list
    scans = [(doc.scan(text), nested) for text, nested in doc.texts()]
    if not sw.alone(scans, sw.GIT):
        return False
    if at is None and (paths.moves_directory(scans) or _reaimed(scans)):
        return False
    try:
        if upstream and not ((yield from _where_agents_work(doc, cwd, made=True)) and (yield from _own_upstream(cwd, *upstream))):
            return False
        rc, out, _ = yield Need("run", cwd, STATUS_TIMEOUT, "git", "-c", "status.showUntrackedFiles=all", "status", "--porcelain",
                           "--untracked-files=all", "--ignore-submodules=none")
        if rc != 0 or out != "":
            return False
        # status leaves out a file marked assume-unchanged or skip-worktree, whose edits a discard
        # still throws away: any such file, anywhere in the tree (`:/`), is something to lose.
        rc, out, _ = yield Need("run", cwd, STATUS_TIMEOUT, "git", "ls-files", "-v", "-z", ":/")
    except Exception:  # noqa: BLE001
        return False
    return rc == 0 and not any(e[:1].islower() or e[:1] == "S" for e in out.split("\0") if e)


def _default_branches(doc):
    """The default branches of the repository at the payload's cwd, as the remotes' HEAD refs
    name them (all remotes, a push's remote being as likely a URL or an alias); main and master
    always beside them. Read in the payload's cwd; a push aimed elsewhere (-C, cd, GIT_DIR) still has main and master."""
    cwd = doc.payload.get("cwd")
    if not isinstance(cwd, str) or not cwd.startswith("/"):
        return FALLBACK
    try:
        return (yield from default_branches(git_asker(cwd)))
    except Exception:  # noqa: BLE001
        return FALLBACK


def _staging_where_agents_work(doc, names):
    """`git add -A <paths>` stages only those paths; it passes when no word of the command
    moves or re-aims the tree, the payload's cwd is where agents work, and each path,
    resolved from the cwd, lies strictly inside the toplevel both as git reads it (lexically,
    so `link/..` is `.`) and with symlinks followed. A path that resolves to the
    toplevel or above it (`..`, the root's absolute path) is the whole tree: plain blanket
    staging, denied as such."""
    cwd = doc.payload.get("cwd")
    if not isinstance(cwd, str) or not cwd.startswith("/"):
        return False
    scans = [(doc.scan(text), nested) for text, nested in doc.texts()]
    if paths.moves_directory(scans) or _reaimed(scans):
        return False
    top = yield from _where_agents_work(doc, cwd)
    if not top:
        return False
    try:
        here = yield Need("path", "realpath", cwd)
        for t in names:
            lexical = os.path.normpath(os.path.join(here, t))
            real = yield Need("path", "realpath", os.path.join(cwd, t))
            if not (lexical.startswith(top + "/") and real.startswith(top + "/")):
                break
        else:
            return True
    except Exception:  # noqa: BLE001
        return False
    raise Refuse(say("wl_add_all"))


def _stow_adopts(a):
    """True when the stow words `a` run --adopt on some package that is stowed or restowed.
    An action option (-S, -D, -R) holds for the package names after it, the default being
    stow. An unknown option is read as flag-only, so it cannot hide an --adopt after it."""
    adopt, action, stowed = False, "--stow", False
    for opt, _ in sw.getopt(a, _STOW, abbreviate=True, ends=("--", "--end-of-options")):
        opt = _STOW_SHORT.get(opt, opt)
        if opt is None:
            stowed = stowed or action != "--delete"
        elif opt in ("--help", "--version", "--simulate", "--no"):
            return False
        elif opt == "--adopt":
            adopt = True
        elif opt in ("--stow", "--delete", "--restow"):
            action = opt
    return adopt and stowed


def _switch(rule):
    """The environment variable of the rule's own switch."""
    return f"CLAUDE_PLUGIN_OPTION_GUARD_GIT_WORK_LOSS_{rule}"


def _off(env, rule):
    """The rule's own switch is exactly `false`."""
    return env.get(_switch(rule)) == "false"




def _stow(s, a, b, nested, env):
    """`stow --adopt` asks: its reason, or None. A stow call without it, or one that only
    deletes, does not.

    A stray ask on a reader such as `man stow --adopt` is accepted: it only asks, never denies."""
    k = sw.cmd_index(s, a, b, STOW, nested)
    if k is None or _off(env, "ADOPT"):
        return None
    return say("wl_stow_adopt") if _stow_adopts(s.w[k + 1:b + 1]) else None


def _git(s, a, b, nested, env):
    """What the segment's git call does that may throw work away, read from its words alone:
    {"sub", "args", "rule" (its switch's name), "mine" (git is the segment's own command and
    runs no wrapper's home), and one of "refused" (the Refuse its words earn), "placed" (the paths
    of an `add -A` that may land where an agent works) or "push" (a push the default branches
    judge)}, or None for a call that loses nothing, or whose rule is off."""
    g = sw.cmd_index(s, a, b, sw.GIT, nested)
    if g is None:
        return None
    call = sw.GitCall(s, a, g, b)
    i, sub = call.sub, call.verb
    if sub is None:
        return None
    rule = RULE.get(sub)
    if rule and _off(env, rule):
        return None
    args = s.w[i + 1:b + 1]
    found = {"sub": sub, "args": args, "rule": rule,
             "mine": not call.row.home and _own_command(s, a, b, g)}
    try:
        if sub == "add":
            _add(args)
        elif sub == "commit":
            _commit(args)
        elif sub == "stash":
            _stash(args)
        elif sub == "push":
            return {**found, "push": True} if _push_may_hurt(args) else None
        elif sub in ("checkout", "restore"):
            _discard(sub, args)
        elif sub == "clean":
            _clean(args)
        elif sub == "branch":
            _branch(args)
        elif sub == "reset":
            _reset(args)
    except _Placed as p:
        return {**found, "placed": p.names}
    except Refuse as r:
        return {**found, "refused": r}
    return None


def _step(s, i, here, home):
    """The directory word i of scan s names from `here` (None when that is unknown), or None when
    it cannot be read; a `..` may cross a symlink, so it is not read."""
    w = sw.word(s, i)
    if ".." in w.split("/"):
        return None
    return paths.word_path(w, here, home, live=s.live[i], tilde=not s.quoted[i])


def _git_at(s, a, b, dirs, home):
    """(the GitCall of segment a..b, the directories it may run in when the segment may stand in
    `dirs`), or None when the segment is not a plain git call of its own or one of them is not known."""
    g = sw.cmd_index(s, a, b, sw.GIT, False)
    if g is None or sw.basename(s.w[g]) != "git" or not _own_command(s, a, b, g):
        return None
    call = sw.GitCall(s, a, g, b)
    for kind, _, i in call.places:
        if kind != "C" or i > b:
            return None
        dirs = frozenset(_step(s, i, d, home) for d in dirs)
    return (call, dirs) if dirs and None not in dirs else None


def _init_makes(s, a, b, dirs, home):
    """The directories the `git init` of segment a..b may make a repository with a work tree, or None."""
    at = _git_at(s, a, b, dirs, home)
    if at is None or at[0].verb != "init":
        return None
    call, dirs = at
    named = []
    for i, opt, _ in _getopt([sw.word(s, x) for x in call.args], _INIT, True, ("--", "--end-of-options")):
        if opt is None:
            named.append(call.args[i])
        elif opt not in _INIT or opt in _INIT_ELSEWHERE:
            return None
    if len(named) > 1:
        return None
    return frozenset(_step(s, named[0], d, home) for d in dirs) if named else dirs


def _joined(s, segs, i, j):
    """Whether segs[j] runs only once segs[i] has worked: nothing but && joins them, and the
    && list they stand in does not follow a ||."""
    ops = [s.lead] + [s.op[a - 1].replace("\n", "") for a, _ in segs[1:]]      # ops[k] stands before segs[k]
    k = i
    while k and ops[k] == "&&":
        k -= 1
    return "||" not in ops[k] and all(op == "&&" for op in ops[i + 1:j + 1])


def _shell_start(doc):
    """(cwd, home, whether CDPATH is set) that the command's top level starts from, or None when
    something other than its own cds and git -C may choose the tree git works in."""
    env, cwd = doc.env or {}, doc.payload.get("cwd")
    if not isinstance(cwd, str) or not cwd.startswith("/") or env.get("GIT_DIR") or env.get("GIT_WORK_TREE"):
        return None
    scans = [(doc.scan(text), nested) for text, nested in doc.texts()]
    words = [w for t, _ in scans for k, w in zip(t.k, t.w) if k == "w"]
    if any(_AIM_ANY.match(w) for w in words) or paths.moves_directory([x for x in scans if x[1]]):
        return None
    home = None if any(w.startswith("HOME=") for w in words) else env.get("HOME")
    return cwd, home, bool(env.get("CDPATH")) or any(w.startswith("CDPATH=") for w in words)


def _reset_at(doc, s, a, b):
    """The one directory the `git reset` in segment a..b of scan s runs in, every cd before it
    working and its own -C followed, or None when the words do not say."""
    start = _shell_start(doc)
    if start is None:
        return None
    cwd, home, cdpath = start
    at = _git_at(s, a, b, cwds(s, cwd, home, cdpath, landed=True)[a], home)
    if at is None or at[0].configs or len(at[1]) != 1:
        return None
    return next(iter(at[1]))


def _made(doc, s, a, b):
    """For the blanket staging in segment a..b of scan s: (the directories it may run in, whether
    the `git init` is sure to have made its one directory a repository first), when every cd
    working puts it in the very directory a `git init` earlier in the text names. Read from the
    words alone; else None. What is there before is the disk's to say (_only_made_here)."""
    start = _shell_start(doc)
    if start is None:
        return None
    cwd, home, cdpath = start
    meant, may = (cwds(s, cwd, home, cdpath, landed=x) for x in (True, False))
    at, every = (_git_at(s, a, b, dirs[a], home) for dirs in (meant, may))
    if at is None or every is None or len(at[1]) != 1:
        return None
    segs = [x for x in s.segments() if x[0] <= x[1] and x[0] <= a]
    j = len(segs) - 1
    inits = [i for i in range(j) if _init_makes(s, *segs[i], meant[segs[i][0]], home) == at[1]]
    if not inits:
        return None
    return every[1], every[1] == at[1] and any(
        _joined(s, segs, i, j) and _init_makes(s, *segs[i], may[segs[i][0]], home) == at[1] for i in inits)


def _only_made_here(doc, tops, sure):
    """True when a blanket staging in any of `tops` can reach only a repository the command
    itself makes: none is $HOME or above it, and none holds a .git before the command runs, which
    `git init` would only reopen. Unless the init is `sure` to come first, none is inside a
    repository either. Any failure to ask is False."""
    home = (doc.env or {}).get("HOME") or ""
    if not home.startswith("/"):
        return False
    try:
        home = yield Need("physical", home)
        for top in sorted(tops):
            d = yield Need("physical", top)
            if not d or (home + "/").startswith(d + "/"):
                return False
            while True:
                if (yield Need("path", "lexists", os.path.join(d, ".git"))):
                    return False
                if sure or d == "/":
                    break
                d = os.path.dirname(d)
        return True
    except Exception:  # noqa: BLE001
        return False


def _strings(v):
    """Every string a decoded JSON value holds, in order."""
    if isinstance(v, str):
        return [v]
    items = v if isinstance(v, list) else [*v, *v.values()] if isinstance(v, dict) else []
    return [s for x in items for s in _strings(x)]


def _texts(doc):
    """doc.texts(), and for a Bash command that is not a string, the texts of each string its
    JSON text holds: `["git add -A"]` scans as one word `[git`, which is no git call."""
    texts = list(doc.texts())
    if doc.command is None and doc.tool == "Bash":
        # Document built its text with json.dumps, and losses() returned before here on none.
        texts += [t for s in _strings(json.loads(doc.text)) for t in doc.texts(text=s)]
    return texts


def losses(doc):
    """The `work-losses` test: {"segments": [{"git": what _git found or None, "stow": the
    reason a `stow --adopt` asks or None}, ...]} for the segments that hold either, in the
    command's order, or None when none does."""
    if not doc.text:
        return None
    env = doc.env or {}
    found = []
    for text, nested in _texts(doc):
        s = doc.scan(text)
        for a, b in s.segments():
            if a <= b:
                seg = {"git": _git(s, a, b, nested, env), "stow": _stow(s, a, b, nested, env)}
                if seg["git"] and seg["git"]["rule"] == "BLANKET_STAGING" and not nested:
                    seg["git"]["made"] = _made(doc, s, a, b)
                if seg["git"] and seg["git"]["sub"] == "reset" and not nested and _upstream_target(seg["git"]["args"]):
                    seg["git"]["at"] = _reset_at(doc, s, a, b)
                if seg["git"] or seg["stow"]:
                    found.append(seg)
    return {"segments": found} if found else None


def _judge(doc, f):
    """Raise Refuse, or Ask, for the git call _git found, once the facts its relaxations
    turn on are read: the default branches for a push, whether a discard loses nothing,
    whether an `add -A` lands where an agent works, whether the command itself makes the
    repository a blanket staging runs in."""
    if f.get("made") and not isinstance(f.get("refused"), UnreadOption) and (
            yield from _only_made_here(doc, *f["made"])):
        return
    try:
        if "placed" in f:
            raise _Placed(say("wl_add_all"), f["placed"])
        if "refused" in f:
            raise f["refused"]
        if "push" in f:
            (yield from _push(doc, f["args"]))
    except _Placed as p:
        if f["mine"] and (yield from _staging_where_agents_work(doc, p.names)):
            return
        raise Refuse(say("wl_add_all_paths"))
    except Refuse as r:
        if f["rule"] == "DISCARD" and f["mine"] and (yield from _nothing_to_lose(doc, f["sub"], f["args"], f.get("at"))):
            return
        if f["sub"] == "reset" and _upstream_target(f["args"]):
            raise Refuse(say("wl_reset_upstream", why=r))
        raise


def tree_state(doc, guard, found):
    """The `tree-state` handler: each segment the `work-losses` test found, in order, judged
    against the tree it runs in. The first refusal denies; else the first ask asks. A
    segment whose git call asks is not asked about again for its stow."""
    asked = None
    try:
        for seg in found["segments"]:
            try:
                if seg["git"]:
                    yield from _judge(doc, seg["git"])
                if seg["stow"]:
                    raise Ask(seg["stow"])
            except Ask as r:
                asked = asked or r
    except Refuse as r:
        switch = option_key(_switch(seg["git"]["rule"]))
        return deny(say("judged", guard=guard, why=say("switched", why=r, switch=switch)))
    if asked:
        return ask(say("judged", guard=guard, why=asked))
    return None
