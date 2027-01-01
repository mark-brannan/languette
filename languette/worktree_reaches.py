"""guard-worktrees' walk and its handler (languette/rules/guard_worktrees.py is the rule
set): two controls over where a session's git work lands. The spec is
features/guard-worktrees.feature. The `worktree-reaches` test reads, from the call's words
alone, what each control that is on judges: the checkout-home moves and the foreign words,
with their cd and -C targets in order. The `own-places` handler follows the command's
virtual cwd through them, asks git and the session's transcript where each lands, and
gives the verdict.

  checkout-home  a `git`/`yadm`/`vcsh` checkout or switch that would move the branch
                 checked out in $HOME, when $HOME is itself a worktree; and
                 chezmoi's forced apply, destroy and purge, and the rows of ROWS
  foreign        a reach into a linked worktree that is not this session's own,
                 by a Bash word, a file tool's path, or EnterWorktree(path=...)

Opt-in: the rule set's opt_in, so run.py without --guard skips it unless the option
guard_worktrees is exactly true. A control is skipped when its own option
(guard_worktrees_checkout_home, guard_worktrees_foreign) is exactly false, which the test
reads, as the engine holds no switch per rule. The two are one rule because the engine gives
the first rule's finding alone: here checkout-home's deny or ask is given first, and the
notes of both only when it has neither.

checkout-home. yadm and vcsh hardcode --work-tree=$HOME, so any such checkout/switch
that is not a file restore (`checkout [<ref>] -- <path>`) is denied, from any
directory. Plain git is denied only when git itself resolves the target to
$HOME's worktree (`rev-parse --show-toplevel`), following a cd/pushd, chained
-C, --git-dir/--work-tree and GIT_DIR=/GIT_WORK_TREE=, exported or inline. A
--git-dir counts when it is $HOME's repo or any repo whose work tree is $HOME.
Tilde forms expand as the shell expands them: ~ from $HOME, ~user from the
user database, ~+ from the directory the word is read in. A directory that
cannot be resolved (a variable other than HOME, a `$( )`, a glob, `cd -`, ~-,
a directory-stack ~N, a path that does not exist yet, a stale cwd) passes
with a note: not sure means pass. A word that resolves into another
session's worktree is the foreign control's to warn about. `(cd x); git checkout y` is judged from x: a known false allow.

chezmoi, also checkout-home, asks rather than denies, and needs neither git nor
chezmoi installed: it reads the shape of the command. `apply`, `update` or
`init --apply` with --force (anywhere on the line, the last --force=<bool>
standing), `init --one-shot` (which forces), `destroy` and `purge` ask; an
unforced apply or update passes, since chezmoi prompts before it overwrites a
target changed since it last wrote one, and with no TTY the prompt errors
rather than answering itself.

The other managers are the rows of ROWS, asked the same way: `rcup -f`, `rcdn`,
`homeshick link --force`, `dotbot -c` (whose config holds `force`, `relink` and
`clean`, unseen on the command line), `home-manager switch` and `uninstall`. Each
row's quiet flags (a dry run, help) pass.

foreign. It warns and never denies. Another session's worktree is no place to work:
the session that owns a worktree may archive it mid-turn under anyone who
reached in. Any path-shaped word (or the word after -C, or a cd target) that
git resolves to a toplevel that is not this session's own and whose `.git` is
a file (a linked worktree) gets the warning; main worktrees and other clones are
allowed. A session's own: the cwd's toplevel; a linked worktree with a path
component equal to the payload's session_id (its scratchpad); one a subagent's brief
names by path (_Session.briefed); and the linked
worktrees its own transcript (a subagent's, for a subagent) shows it reached by
a route this guard vouches for (_Session._owned): the cwd it started in, the
one EnterWorktree(name=...) left it in, or a worktree one of its calls made, a
`git worktree add` path or cd target whose `.git` file was written while that
call ran. A cwd alone vouches for nothing: a move the guard could not see
changes it too. A worktree's `.git` made again since the session stood there
is someone else's. Nothing is kept between calls. EnterWorktree(path=...) gets
the warning unless the brief names it. Redirection targets are not seen. The warning names a
one-command recipe for the session's own worktree.
"""

import os
import re
from collections import namedtuple

from languette import scan as sw
from languette.document import Document
from languette.messages import say
from languette.refs import git_asker, remote_heads
from languette.verdict import Need, Refuse, ask, context, deny, option_key

# Each control's own switch, off only when exactly "false".
CHECKOUT_HOME = "CLAUDE_PLUGIN_OPTION_GUARD_WORKTREES_CHECKOUT_HOME"
FOREIGN = "CLAUDE_PLUGIN_OPTION_GUARD_WORKTREES_FOREIGN"
MAX_CANDIDATES = 48
# A spelling that names the same directory from anywhere: absolute, $HOME, ~ or ~user.
_HOMEISH = re.compile(r"(?:/|~(?:[^/+\-0-9][^/]*)?(?:/|\Z)|\$HOME(?:/|\Z)|\$\{HOME\}(?:/|\Z))")
# A tilde the guard can't follow: ~- is $OLDPWD, ~N, ~+N and ~-N the directory stack.
_TILDE_LOST = re.compile(r"~(?:-|[+-]?[0-9]+)(?:/|\Z)")
# chezmoi: its global options that take a value as the next word (-R/--refresh-externals
# takes one only glued on); past them the first word that is no option is the verb.
_CHEZMOI_VALUED = frozenset("-c --config --config-format -D --destination -S --source -W --working-tree "
                            "-o --output --cache --persistent-state --age-recipient --age-recipient-file "
                            "--mode --override-data --override-data-file --color --progress "
                            "--use-builtin-age --use-builtin-git".split())
GETENT_TIMEOUT = 2
_KEYWORD = frozenset("builtin command if then else elif while until do !".split())


def _chezmoi_flag(w, name, short=""):
    """True/False when word w sets the bool flag --name (or -short) as pflag
    reads it (--name, --name=true, --name=0), else None."""
    if w == "--" + name or (short and w == "-" + short):
        return True
    for lead in ("--" + name + "=", short and "-" + short + "="):
        if lead and w.startswith(lead):
            return w[len(lead):] not in ("0", "f", "F", "false", "False", "FALSE")
    return None


def _chezmoi_hit(s, c, b):
    """What the chezmoi call at c in segment c..b would do to $HOME, spelled
    as chezmoi's own words (`apply --force`, `destroy`, `purge`), or None for
    any other call. --force counts anywhere before a bare --, the last one set
    standing. `update` applies unless --apply is off; `init` only with
    --apply, or --one-shot, which forces by itself."""
    force, apply, verb = False, None, None
    i = c + 1
    while i <= b and s.w[i] != "--":
        w = s.w[i]
        if s.k[i] != "w":  # a quoted word with whitespace: never the verb or an option
            pass
        elif w in _CHEZMOI_VALUED:
            i += 1
        elif w.startswith("-"):
            f = _chezmoi_flag(w, "force")
            force = force if f is None else f
            f = _chezmoi_flag(w, "apply", "a")
            apply = apply if f is None else f
            if re.fullmatch(r"-[A-Za-z]*a[A-Za-z]*", w):
                apply = True
            if _chezmoi_flag(w, "one-shot"):
                force, apply = True, True
        elif verb is None:
            verb = w
        i += 1
    if verb in ("destroy", "purge"):
        return verb
    if force and (verb == "apply" or (verb == "update" and apply is not False) or (verb == "init" and apply)):
        return verb + " --force"
    return None


# The other dotfile managers' apply, force and teardown verbs, one row each (program,
# verbs, flags), read by the shape of the command: none need be installed. A row hits
# when one of its verbs (aliases, as a tuple; None: any call) is a word, one of its flags is set
# (empty: none needed) and none of its quiet flags is (a dry run, help). The hazard of
# each is in its comment, and wt_dotfiles says them all.
Row = namedtuple("Row", "program verbs flags quiet")
ROWS = (
    Row("rcup", None, ("-f",), ("-g", "-h", "-V")),                # replaces existing files, unasked
    Row("rcdn", None, (), ("-g", "-h", "-V")),                     # removes everything rcup installed
    Row("homeshick", ("link", "symlink"), ("-f", "--force"), ()),               # replaces what a castle conflicts with
    # dotbot's `force`, `relink` and `clean` are keys of the config that -c names; the
    # command line never shows them, so any call that applies a config asks.
    Row("dotbot", None, ("-c", "--config-file"), ()),
    Row("home-manager", ("switch",), (), ("-n", "--dry-run", "-h", "--help")),     # links into the Nix store
    Row("home-manager", ("uninstall",), (), ("-n", "--dry-run", "-h", "--help")),  # removes the generation's files
)
# Each program's options as scan.getopt reads them: option -> how many words its value takes, 0
# for a flag; one not listed is a flag. A long option may be any unique prefix only for
# ABBREVIATING, whose parsers read it so.
OPTIONS = {
    "rcup": {"-" + c: 1 for c in "BdItUxS"},
    "rcdn": {"-" + c: 1 for c in "BdItUxS"},
    "homeshick": {"--force": 0, "--quiet": 0, "--skip": 0, "--batch": 0, "--verbose": 0},
    "dotbot": {"-c": 1, "-d": 1, "-p": 1, "--config-file": 1, "--base-directory": 1, "--plugin": 1,
               "--plugin-dir": 1, "--only": 0, "--except": 0},
    "home-manager": {"-b": 1, "-f": 1, "-I": 1, "-A": 1, "-j": 1, "--file": 1, "--flake": 1, "--max-jobs": 1,
                     "--cores": 1, "--option": 2, "--override-input": 2, "--extra-experimental-features": 1,
                     "--dry-run": 0, "--help": 0},
}


ABBREVIATING = frozenset(("dotbot", "homeshick"))
_MANAGER = re.compile(r"(?:^|/)(chezmoi|" + "|".join(map(re.escape, OPTIONS)) + r")\Z")


def _manager_hit(s, c, b, program):
    """The spelling of the row of ROWS the call of `program` at c in segment c..b hits,
    as the program's own words (`rcup -f`, `homeshick link --force`), or None. Options
    are read up to a bare --. The verb is any word before it that is no option: an
    option the table lacks may take a value, and reading the verb by position would let
    its value hide `switch`, so a value spelled like the verb asks too."""
    stop = next((j for j in range(c + 1, b + 1) if s.w[j] == "--"), b + 1)
    words = {s.w[j] for j in range(c + 1, stop) if s.k[j] == "w" and not s.w[j].startswith("-")}
    seen = {o for o, _ in sw.getopt(s.w[c + 1:b + 1], OPTIONS[program], program in ABBREVIATING) if o}
    for row in ROWS:
        verb = next((v for v in row.verbs if v in words), None) if row.verbs else None
        if (row.program == program and (row.verbs is None or verb) and (not row.flags or seen & set(row.flags))
                and not seen & set(row.quiet)):
            return " ".join(x for x in (program, verb, next((f for f in row.flags if f in seen), None)) if x)
    return None


_READERS = sw.PROSE_PROCESS | {"man"}  # commands that name a manager, not run it


def _home_ask(s, a, b, nested):
    """(kind, spelling) of a dotfile-manager call in segment a..b that overwrites or
    removes in $HOME, or None: kind is "chezmoi" or "dotfiles" (a row of ROWS). Every
    manager's word in the segment is read, in one scan, not only the first."""
    while (z := sw.cmd_index(s, a, b, _MANAGER, nested, prose=_READERS)) is not None:
        program = _MANAGER.search(s.w[z]).group(1)
        if program == "chezmoi":
            hit = _chezmoi_hit(s, z, b)
            hit = hit and "chezmoi " + hit
        else:
            hit = _manager_hit(s, z, b, program)
        if hit:
            return ("chezmoi" if program == "chezmoi" else "dotfiles", hit)
        a = z + 1
    return None


def _git(cwd, *argv):
    return (yield from git_asker(cwd)(*argv))


def _canon(p):
    """`cd p && pwd -P`, or None."""
    if p and (yield Need("path", "isdir", p)):
        return (yield Need("path", "realpath", p))
    return None


def _user_home(name):
    """A user's home directory from the user database, as the shell's ~user
    reads it, or None when it can't be had."""
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9._-]*", name):
        return None
    try:
        rc, out, _ = yield Need("run", "/", GETENT_TIMEOUT, "getent", "passwd", name)
    except Exception:  # noqa: BLE001 -- no getent, or it hung: unfollowed
        return None
    f = out.split("\n", 1)[0].split(":")
    return f[5] if rc == 0 and len(f) == 7 and f[0] == name and f[5].startswith("/") else None


def _expand(raw, base, home):
    """`raw` with what the shell expands at its start: $HOME, ${HOME} and every
    tilde form (~ and ~/x from $HOME, ~user from the user database, ~+ from
    the directory it runs in, `base`). None for a tilde the guard can't
    follow: ~-, a directory-stack ~N, a user the lookup can't find, ~+ with no
    directory. Any other word as written."""
    for pre in ("$HOME", "${HOME}"):
        if raw == pre or raw.startswith(pre + "/"):
            return home + raw[len(pre):]
    if not raw.startswith("~"):
        return raw
    head, sep, tail = raw[1:].partition("/")
    if head == "":
        d = home
    elif head == "+":
        d = base
    elif _TILDE_LOST.match(raw):
        d = None
    else:
        d = yield from _user_home(head)
    return d + sep + tail if d else None


# --- checkout-home --------------------------------------------------------

def _home_events(doc):
    """The command's moves, in order: ("DENY", the wrapper as it is typed) for a
    checkout/switch by a wrapper whose work tree is always $HOME,
    ("ASK", (kind, spelling)) for a dotfile-manager call that overwrites or removes in $HOME,
    ("CD", v), ("ENV", kind, v) for a GIT_DIR=/GIT_WORK_TREE= outside a git
    segment, and ("G", [(kind, v)]) for one git checkout/switch with its -C/GITDIR/WORKTREE targets in order."""
    out = []
    for text, nested in doc.texts():
        s = doc.scan(text)
        for a, b in s.segments():
            if a > b:
                continue
            c = sw.cmd_index(s, a, b, sw.CD, nested)
            if c is not None:
                v = next((s.w[i] for i in range(c + 1, b + 1)
                          if s.k[i] == "w" and (not s.w[i].startswith("-") or s.w[i] == "-")), "")
                out.append(("CD", "-" if s.w[c] == "popd" else v))
                continue
            g = sw.cmd_index(s, a, b, sw.GIT, nested)
            if g is None:
                if hit := _home_ask(s, a, b, nested):
                    out.append(("ASK", hit))
                    continue
                for i in range(a, b + 1):
                    env = sw.git_env(s.w[i]) if s.k[i] == "w" else None
                    if env:
                        out.append(("ENV", *env))
                continue
            call = sw.GitCall(s, a, g, b)
            sidx = call.sub
            if call.verb not in ("checkout", "switch") or s.k[sidx] != "w":
                continue
            # checkout -- <path> is a file restore; a bare trailing -- is not.
            if s.w[sidx] == "checkout" and any(s.k[i] == "w" and s.w[i] == "--" and s.k[i + 1] == "w"
                                               for i in range(sidx + 1, b)):
                continue
            if call.row.home:
                out.append(("DENY", call.prog + " <repo>" * call.row.repo))
                continue
            # The words before git (assignments, a wrapper's -C) and git's own options, in the
            # order they stand; past the subcommand, -C is switch's "create branch", not a directory.
            places = [(i + 1, "C", s.w[i + 1]) for i in range(a, g) if s.w[i] == "-C" and s.k[i] == "w"]
            places += [(j, kind, v) for kind, v, j in call.places if v is not None]
            out.append(("G", [(kind, v) for j, kind, v in sorted(places) if j <= b and s.k[j] == "w"]))
    return out


def _resolve_arg(raw, base, home):
    """A -C/--git-dir/--work-tree/cd value resolved the way the shell would
    leave it unquoted, canonical; a git dir may be a gitfile, so a file
    resolves through its parent. None when it can't be."""
    r = yield from _expand(raw, base, home)
    if r and not r.startswith("/") and base:
        r = base + "/" + r
    if not r or not r.startswith("/"):
        return None
    if (yield Need("path", "isdir", r)):
        return (yield Need("path", "realpath", r))
    if (yield Need("path", "exists", r)):
        parent = yield from _canon(os.path.dirname(r))
        return parent and parent.rstrip("/") + "/" + os.path.basename(r)
    return None


def _resolve_all(raw, bases, home):
    """(resolved, missed): `raw` against every base; an absolute spelling
    against / alone."""
    if _HOMEISH.match(raw):
        bases = ["/"]
    res, miss = [], False
    for base in bases:
        r = yield from _resolve_arg(raw, base, home)
        if r:
            res.append(r)
        else:
            miss = True
    return res, miss


class _Ask(Exception):
    """A control's question to the user, not a refusal: the spellings of
    the dotfile-manager calls it asks about."""


class _Warn(Exception):
    """A control's warning, from deep inside its walk: the call goes on with this text beside it."""


def _generic(prog, cwd, guard):
    """The deny for a branch switch in $HOME. For plain `git`, its recipe names the remote
    HEAD's branch, read here and only on this path; `<base>` for a wrapper (its repository is not
    the working directory's), where the repository names none, or a name the shell would read as
    more than a word."""
    base = "<base>"
    if cwd:
        try:
            heads = yield from remote_heads(git_asker(cwd))
        except Exception:  # noqa: BLE001
            heads = ()
        if heads and re.fullmatch(r"[A-Za-z0-9._][A-Za-z0-9._/-]*", heads[0]):
            base = heads[0]
    return Refuse(say("wt_checkout_home", guard=guard, prog=prog, base=base))


def _checkout_home(doc, events, guard):
    """The checkout-home control, given the command's moves (_home_events): a note, None,
    Refuse, or _Ask. Without git, or with a $HOME that does not resolve, only a wrapper's
    checkout is known to land in $HOME."""
    payload, env = doc.payload, doc.env
    asks = list(dict.fromkeys(ev[1] for ev in events if ev[0] == "ASK"))
    events = [ev for ev in events if ev[0] != "ASK"]
    if events and not (yield Need("which", "git")):
        events = [ev for ev in events if ev[0] == "DENY"]
    if not events:
        if asks:
            raise _Ask(asks)
        return
    home = (yield from _canon(env.get("HOME") or "")) or ""
    pcwd = payload.get("cwd")
    cwd = (yield from _canon(pcwd)) if isinstance(pcwd, str) and pcwd else None
    home_gitdir = (yield from _git("/", "-C", home, "rev-parse", "--absolute-git-dir")) if home else None

    def gitdir_is_home(p):
        d = yield from _git("/", f"--git-dir={p}", "rev-parse", "--absolute-git-dir")
        if not d:
            return False
        if home_gitdir and d == home_gitdir:
            return True
        return (yield from _git("/", f"--git-dir={p}", "rev-parse", "--show-toplevel")) == home

    def targets_home(d):
        return d == home or (yield from _git("/", "-C", d, "rev-parse", "--show-toplevel")) == home

    def user_word(v):
        """A ~user word with the user's home put in, so each is looked up once."""
        m = re.match(r"~([^/+\-0-9][^/]*)(/.*)?\Z", v, re.S)
        if not m:
            return v
        d = yield from _user_home(m.group(1))
        return d + (m.group(2) or "") if d else v

    # lost: a directory word the guard can't follow moved the command somewhere it can't name.
    cands, lost, env_targets, note = ([cwd] if cwd else []), not cwd, [], None
    for ev in events:
        if ev[0] == "DENY":
            raise (yield from _generic(ev[1], None, guard))
        if ev[0] == "ENV":
            env_targets.append(ev[1:])
        elif ev[0] == "CD":
            v = yield from user_word(ev[1])
            if v == "":
                cands, lost = [home], False
            elif v == "-" or _TILDE_LOST.match(v):
                lost = True
            else:
                if _HOMEISH.match(v):
                    lost = False
                if lost:
                    continue
                res, miss = yield from _resolve_all(v, cands, home)
                if not miss and res:
                    cands = res
                else:
                    lost = True
        elif home:
            bases, blind, pinned, loose = cands, lost, False, False
            for tk, tv in env_targets + ev[1]:
                tv = yield from user_word(tv)
                if tk == "C":
                    if _HOMEISH.match(tv):     # an absolute -C is where git runs, wherever the shell stands
                        blind = False
                    bases, miss = yield from _resolve_all(tv, bases, home)
                    blind = blind or miss or not bases
                    continue
                # --work-tree says where files land, not which repo: git still finds the repo from the directory.
                pinned = pinned or tk == "GITDIR"
                res, miss = yield from _resolve_all(tv, bases, home)
                # A value that does not resolve (or is relative to a directory that doesn't) pins nothing:
                # an unread --git-dir leaves the repo unknown, an unread --work-tree only where files land.
                loose = loose or miss or not res or (blind and not _HOMEISH.match(tv))
                for r in res:
                    if (tk == "GITDIR" and (yield from gitdir_is_home(r))) or (tk == "WORKTREE" and r == home):
                        raise (yield from _generic("git", cwd, guard))
            # --git-dir pins where the command resolves; -C moved the bases; --work-tree does neither.
            if blind or loose:                 # not sure means pass
                note = say("wt_dir_unclear_note", guard=guard)
            if pinned or blind:
                continue
            for d in bases:
                if (yield from targets_home(d)):
                    raise (yield from _generic("git", cwd, guard))
    if asks:
        raise _Ask(asks)
    return note


# --- foreign --------------------------------------------------------------

def _pathish(t):
    t = re.sub(r"^--?[A-Za-z0-9][A-Za-z0-9-]*=", "", t, count=1)
    t = re.sub(r"^[A-Za-z_][A-Za-z0-9_]*=", "", t, count=1)
    if t in ("~", "$HOME", "${HOME}"):
        return t
    return t if "/" in t else ""


# `git worktree add` options: flags, and those that take the next word.
_ADD_FLAGS = frozenset("-f --force -d --detach --checkout --no-checkout --lock -q --quiet --track --no-track "
                       "--guess-remote --no-guess-remote --orphan --relative-paths --no-relative-paths".split())
_ADD_VALUE = frozenset("-b -B --reason".split())
# Words that make what follows run only on a condition, or more than once.
_CONTROL = frozenset("if then else elif fi while until do done for case select function !".split())


def _worktree_add(s, a, b):
    """(path, [-C values]) for a `git worktree add <path>` in segment a..b, or
    None. Any option it does not know, a word it can't read, or more than a
    path and a commit-ish is None: what it can't parse it never records."""
    g = sw.cmd_index(s, a, b, sw.GIT, False)
    if g is None or sw.git_wrapper(s.w[g])[1].home:
        return None
    call = sw.GitCall(s, a, g, b)
    sub = call.sub
    if sub + 1 > b or call.verb != "worktree" or s.w[sub + 1] != "add":
        return None
    cs = [v for kind, v, _ in call.places if kind == "C" and v is not None]
    pos, i, opts = [], sub + 2, True
    while i <= b:
        if s.k[i] != "w":
            return None
        w = s.w[i]
        i += 1
        if not opts or not w.startswith("-") or w == "-":
            pos.append(w)
        elif w == "--":
            opts = False
        elif w in _ADD_FLAGS or w.startswith("--reason="):
            pass
        elif w in _ADD_VALUE:
            i += 1
        elif re.fullmatch(r"-[fdq]*[bB].*|-[fdq]+", w):
            # a bundle: -fq, -fb <branch>, -fbname
            if re.fullmatch(r"-[fdq]*[bB]", w):
                i += 1
        else:
            return None
    if i > b + 1 or not 1 <= len(pos) <= 2:
        return None
    return pos[0], cs


def _foreign_words(doc):
    """("T",) where a text begins (its shell starts in the payload cwd),
    ("C", w) for a cd/pushd target, ("W", w) for any other path-shaped word or
    the word after -C, ("A", path, [-C values]) for a `git worktree add`, in
    order."""
    out = []
    for x, (text, nested) in enumerate(doc.texts()):
        s = doc.scan(text)
        out.append(("T",))
        ncd, seen, cond = 0, set(), False
        for a, b in s.segments():
            c = a
            while c <= b and s.k[c] == "w" and (sw._ASSIGN.match(s.w[c]) or s.w[c] in _KEYWORD):
                c += 1
            cdt = None
            if c <= b and s.k[c] == "w" and s.w[c] in ("cd", "pushd"):
                cdt = -1
                for j in range(c + 1, b + 1):
                    if s.k[j] == "w" and (s.w[j] == "--" or re.fullmatch(r"-[A-Za-z@]+", s.w[j])):
                        continue
                    cdt = j
                    break
                if cdt == -1:
                    out.append(("C", "~"))
                    ncd += 1
            for j in range(a, b + 1):
                if j == cdt:                   # a quoted target is "$Q": unresolvable, as it should be
                    out.append(("C", s.w[j]))
                    ncd += 1
                    continue
                if s.k[j] != "w":
                    continue
                t = s.w[j] if j > a and s.k[j - 1] == "w" and s.w[j - 1] == "-C" else _pathish(s.w[j])
                if not t or (ncd, t) in seen:
                    continue
                seen.add((ncd, t))
                out.append(("W", t))
            # An add that runs only on a condition (behind &&, ||, a pipe, a
            # keyword, or in a nested text) may never run: it records nothing.
            if a > 0 and any(o in s.op[a - 1] for o in ("&&", "||", "|")):
                cond = True
            cond = cond or nested or any(s.k[j] == "w" and s.w[j] in _CONTROL for j in range(a, b + 1))
            add = None if cond else _worktree_add(s, a, b)
            if add:
                out.append(("A", *add))
    return out


# A command that may make a worktree: the only kind whose cd and add targets a replay reads.
_ADDS = re.compile(r"\bworktree\s+add\b")
# A word of a brief that may be a path: what markdown, quotes and prose put around one is left out.
_BRIEF_WORD = re.compile(r"(?:\$\{HOME\}|[^\s`'\"<>()\[\]{}|,;:=*])+")
# Seconds of play between a transcript entry's time and a .git file's ctime: the
# transcript stamps an entry to the millisecond, the kernel a ctime to the nanosecond.
SLACK = 0.002


class _Session:
    """This session's own worktrees: the cwd's toplevel, its scratchpad, and the linked
    worktrees its transcript shows it reached by a route this guard vouches for (owned).
    A transcript that cannot be read vouches for none, so the rule is as strict as the
    cwd alone."""

    def __init__(self, payload, env, own_top, home, doc=None):
        self.env, self.own_top, self.home, self.doc = env, own_top, home, doc
        sid = payload.get("session_id")
        self.sid = sid if isinstance(sid, str) else ""
        self.pad, self.own, self.words, self.brief = None, None, {}, None

    def under_scratch(self, d):
        return bool(self.sid) and f"/{self.sid}/" in f"/{d}/"

    def in_pad(self, d):
        """`d` is the scratchpad the harness made for this session, or under it."""
        if self.pad is None:
            p = (yield Need("scratchpad", self.sid)) if self.sid else None
            self.pad = ((yield from _canon(p)) if p else None) or ""
        return bool(self.pad) and (d == self.pad or d.startswith(self.pad.rstrip("/") + "/"))

    def recorded(self, top, stood=False):
        """`top` is a linked worktree this session reached by a vouched route; with `stood`,
        only one the transcript shows a cwd of this session's inside."""
        if self.own is None:
            self.own = yield from self._owned()
        return top in self.own and (self.own[top] or not stood)

    def _owned(self):
        """{toplevel: whether a cwd of the transcript stood in it} for the linked worktrees
        this agent's own transcript (the history fact, scope self) vouches for:

          - the cwd of its first entry, and the cwd an EnterWorktree(name=...) that ran
            left its result in, when the worktree's .git file is no newer than that entry:
            one made again since is someone else's;
          - a worktree a past Bash call made: a `git worktree add` path or a cd target
            of a call whose command holds a `worktree add`, when the .git file there was
            made while that call ran (its ctime between the call and its result).

        A worktree a call made has a cwd stood in it when a later entry's cwd, or the cwd a
        result left, is inside it."""
        try:
            past = yield Need("history", "calls", "self")
            first = yield Need("history", "first")
        except Exception:  # noqa: BLE001 -- no transcript: none vouched for
            return {}
        own, stands = {}, [first] if first else []
        stands += [(c.after, c.done) for c in past if c.name == "EnterWorktree" and c.ran and c.done is not None
                   and c.after and not (isinstance(c.input, dict) and c.input.get("path"))]
        for cwd, at in stands:
            top = yield from self._linked(cwd)
            got = top and (yield Need("gitfile", top))
            if got and got[0] <= (at + SLACK) * 1e9:
                own[top] = True
        for i, c in enumerate(past):
            if not (c.name == "Bash" and c.ran and c.done is not None and isinstance(c.input, dict)
                    and _ADDS.search(str(c.input.get("command")))):
                continue
            for d in (yield from self._named(c)):
                top = yield from self._linked(d)
                if not top or top in own:
                    continue
                got = yield Need("gitfile", top)
                if got and c.at * 1e9 <= got[0] <= (c.done + SLACK) * 1e9:
                    # The transcript's cwd is the shell's: it follows a persisted `cd` (checked on a real transcript).
                    later = [x for p in past[i:] for x in (p.after, None if p is c else p.cwd) if x]
                    own[top] = any(x == top or x.startswith(top.rstrip("/") + "/") for x in later)
        return own

    def briefed(self, top):
        """The brief this subagent was started with names `top`, or a path inside it: whoever
        started it handed it that worktree. For the foreign control alone: recorded and
        in_own_place, which guard-git-work-loss relaxes on, do not count it."""
        if self.brief is None:
            try:
                cwd, text = (yield Need("history", "brief")) or ("", "")
            except Exception:  # noqa: BLE001 -- no transcript: no brief
                cwd, text = "", ""
            words = dict.fromkeys(w.rstrip(".!?") for w in _BRIEF_WORD.findall(text))
            self.brief = cwd, [w for w in words if "/" in w]
        cwd, words = self.brief
        for w in words:
            if os.path.basename(top) in w:
                d, _ = yield from _resolve_dir(w, cwd, self.home or "")
                if d and (yield from _git("/", "-C", d, "rev-parse", "--show-toplevel")) == top:
                    return True
        return False

    def _linked(self, d):
        """The toplevel of `d` when it is a linked worktree (its .git a file), not $HOME's, else None."""
        if not isinstance(d, str) or not d.startswith("/"):
            return None
        top = yield from _git("/", "-C", d, "rev-parse", "--show-toplevel")
        if not top or top == self.home or not (yield Need("path", "isfile", os.path.join(top, ".git"))):
            return None
        return top

    def _named(self, c):
        """The directories a past Bash call's `git worktree add` paths and cd targets name, read
        as the call read them, from its cwd: what it may have made a worktree at."""
        cmd = c.input.get("command")
        if cmd not in self.words:              # read once per text: the call's own, when it is the same
            same = self.doc is not None and self.doc.command == cmd
            try:
                self.words[cmd] = _foreign_words(self.doc if same else Document(
                    {"tool_name": "Bash", "tool_input": c.input, "cwd": c.cwd}, self.env))
            except Exception:  # noqa: BLE001 -- a command that will not read names nothing
                self.words[cmd] = []
        words = self.words[cmd]
        out, vcwd = [], c.cwd if isinstance(c.cwd, str) else ""
        for ev in words:
            if ev[0] == "T":
                vcwd = c.cwd
            elif ev[0] == "C" and vcwd:
                d, rest = yield from _resolve_dir(ev[1], vcwd, self.home)
                vcwd = "" if rest or not d else d
                if vcwd:
                    out.append(vcwd)
            elif ev[0] == "A" and vcwd:
                base = vcwd
                for x in ev[2]:
                    base, rest = yield from _resolve_dir(x, base, self.home)
                    if rest or not base:
                        break
                d, rest = (yield from _resolve_dir(ev[1], base, self.home)) if base else ("", "")
                if d and not rest:
                    out.append(d)
        return list(dict.fromkeys(out))

    def scratchpad(self):
        d = (yield Need("scratchpad", self.sid)) if self.sid else None
        return d or "<scratchpad>"


def _recipe(sess, d):
    gcd = yield from _git("/", "-C", d, "rev-parse", "--path-format=absolute", "--git-common-dir")
    scratch = yield from sess.scratchpad()
    return f"git --git-dir={gcd or '<git-dir>'} worktree add {scratch}/<name> && cd {scratch}/<name>"


def _warn_path(sess, word, ft, guard):
    branch = yield from _git("/", "-C", ft, "symbolic-ref", "-q", "--short", "HEAD")
    recipe = yield from _recipe(sess, ft)
    raise _Warn(say("wt_foreign", guard=guard, word=word, ft=ft, recipe=recipe, branch=branch or "<branch>"))


def _resolve_dir(raw, base, home):
    """(canonical nearest existing directory, the part below it that does not
    exist yet), or ("", "") when the word can't be judged, a `..` past a
    directory that does not exist among them."""
    r = yield from _expand(raw, base, home)
    if r and not r.startswith("/") and base:
        r = base + "/" + r
    if not r or not r.startswith("/"):
        return "", ""
    # An unexpandable word ($VAR, a brace, a glob): the walk up would answer
    # about a real ancestor instead.
    if any(ch in r for ch in "$*?{"):
        return "", ""
    rest = ""
    while r and r != "/" and not (yield Need("path", "isdir", r)):
        if "/" not in r:
            return "", ""
        r, last = r.rsplit("/", 1)
        rest = last + ("/" + rest if rest else "")
        r = r or "/"
    if not (yield Need("path", "isdir", r)):
        return "", ""
    if "/../" in f"/{rest}/":
        return "", ""
    return (yield Need("path", "realpath", r)), rest


def _foreign(doc, words, guard):
    """The foreign control, given the Bash command's words (_foreign_words; [] for a call
    with none): _Warn at the first reach into a worktree not the session's own, or None."""
    payload, env = doc.payload, doc.env
    # git is what every foreignness answer is asked of: without it, every path
    # would read as nobody's worktree. EnterWorktree's path is known without it.
    tool = doc.tool
    pcwd = payload["cwd"]
    home = yield from _canon(env.get("HOME") or "")
    if tool != "EnterWorktree" and (not home or not (yield Need("which", "git"))):
        return
    own_top = (yield from _git("/", "-C", pcwd, "rev-parse", "--show-toplevel")) or ""
    sess = _Session(payload, env, own_top, home, doc)
    ti = doc.tool_input if isinstance(doc.tool_input, dict) else {}

    if tool == "EnterWorktree":
        p = ti.get("path")
        if not p:                              # a fresh worktree of the session's making: the transcript shows it
            return
        d, _ = (yield from _resolve_dir(p, pcwd, home or "")) if isinstance(p, str) else ("", "")
        top = d and (yield from _git("/", "-C", d, "rev-parse", "--show-toplevel"))
        if top and (yield from sess.briefed(top)):
            return
        recipe = yield from _recipe(sess, p)
        raise _Warn(say("wt_enter_existing", guard=guard, recipe=recipe))

    def foreign_top(d):
        t = yield from _git("/", "-C", d, "rev-parse", "--show-toplevel")
        if not t or t == own_top or not (yield Need("path", "isfile", os.path.join(t, ".git"))):
            return None
        if sess.under_scratch(t) or (yield from sess.briefed(t)) or (yield from sess.recorded(t)):
            return None
        return t

    def check_word(word, base):
        d, rest = yield from _resolve_dir(word, base, home)
        if d:
            ft = yield from foreign_top(d)
            if ft:
                yield from _warn_path(sess, word, ft, guard)
        return d, rest

    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        fp = ti.get("file_path") or ti.get("notebook_path")
        if isinstance(fp, str) and fp:
            yield from check_word(fp, pcwd)
        return
    if tool != "Bash":
        return
    vcwd, n = pcwd, 0

    for ev in words:
        if ev[0] == "T":
            vcwd = pcwd
            continue
        if ev[0] == "A":                       # a worktree it makes is its own once the transcript shows it
            continue
        kind, word = ev
        if not word:
            continue
        n += 1
        if n > MAX_CANDIDATES:
            break
        if vcwd and vcwd != pcwd:
            cd_dir, cd_rest = yield from check_word(word, vcwd)
            yield from check_word(word, pcwd)
        else:
            cd_dir, cd_rest = yield from check_word(word, pcwd)
        if kind != "C":
            continue
        if not cd_dir:
            vcwd = ""
        elif cd_rest:
            vcwd = cd_dir + "/" + cd_rest
        else:
            vcwd = cd_dir


def _command(doc):
    """The call's command, when it carries a string one to walk, else None."""
    cmd = (doc.tool_input or {}).get("command")
    return cmd if isinstance(cmd, str) and cmd else None


def reaches(doc):
    """The `worktree-reaches` test: what each control that is on reads from the call's words
    alone, {"home": the checkout-home moves (_home_events), or None with that control off or
    no command; "reaches": the foreign words (_foreign_words), [] for a call that is not a
    Bash command, or None with that control off}, or None with both off. The foreign
    control judges every call it sees: a file tool's path, EnterWorktree, and the record."""
    if not isinstance(doc.payload, dict):
        return None
    env = doc.env
    home = None if env.get(CHECKOUT_HOME) == "false" or not _command(doc) else _home_events(doc)
    words = None
    if env.get(FOREIGN) != "false":
        words = _foreign_words(doc) if doc.tool == "Bash" and _command(doc) else []
    return None if home is None and words is None else {"home": home, "reaches": words}


def _made_by_a_call(doc, top, home=""):
    """A past Bash call of this agent's own names the linked worktree `top` (a word of it resolves,
    from the call's cwd, to that directory), and top's .git file was written while that call ran,
    whatever program the call ran to make it."""
    base = os.path.basename(top)
    try:
        past = yield Need("history", "calls", "self")
        got = yield Need("gitfile", top)
    except Exception:  # noqa: BLE001 -- no transcript: no call made it
        return False
    if not got:
        return False
    for c in past:
        if not (c.name == "Bash" and c.ran and c.done is not None and isinstance(c.input, dict)
                and isinstance(c.cwd, str) and c.cwd
                and c.at * 1e9 <= got[0] <= (c.done + SLACK) * 1e9):
            continue
        try:
            words = _foreign_words(Document({"tool_name": "Bash", "tool_input": c.input, "cwd": c.cwd}, doc.env))
        except Exception:  # noqa: BLE001 -- a command that will not read names nothing
            continue
        for ev in words:
            if ev[0] not in ("C", "W") or base not in ev[1]:
                continue
            d, rest = yield from _resolve_dir(ev[1], c.cwd, home)
            if d == top and not rest:
                return True
    return False


def in_own_place(doc, top, linked, made=False):
    """`top` (a real path, not $HOME) is under this session's scratchpad, or is a linked
    worktree (`linked`, git's own answer) that is the session's own: one its transcript
    shows it reached by a route guard-worktrees vouches for, with a cwd of the session's
    inside it (_Session.recorded, stood). With `made`, a worktree one of its calls made counts
    too, stood in or not: `git -C` never stands in one. For a guard that relaxes only where
    this session works; it reads the same answer whether guard-worktrees is on or off."""
    home = (doc.env or {}).get("HOME") or ""
    sess = _Session(doc.payload, doc.env or {}, "", home, doc)
    if (yield from sess.in_pad(top)):
        return True
    if not linked:
        return False
    return (yield from sess.recorded(top, stood=not made)) or (made and (yield from _made_by_a_call(doc, top, home)))


def own_places(doc, guard, found):
    """The `own-places` handler: each control the test found on, checkout-home first. The
    first refusal denies; else the dotfile managers' calls are asked about; else the notes,
    if any, are given."""
    notes, asked = [], []
    for key, control, switch in (("home", _checkout_home, CHECKOUT_HOME), ("reaches", _foreign, FOREIGN)):
        if found.get(key) is None:
            continue
        try:
            note = yield from control(doc, found[key], guard)
        except _Ask as q:
            asked += q.args[0]
            continue
        except _Warn as w:
            notes.append(say("switched", why=w, switch=option_key(switch)))
            continue
        except Refuse as r:
            return deny(say("switched", why=r, switch=option_key(switch)))
        if note:
            notes.append(note)
    if asked:
        def hits(kind):
            return ", ".join(f"`{h}`" for k, h in dict.fromkeys(asked) if k == kind)

        said = []
        if hits("chezmoi"):
            said.append(say("wt_chezmoi", hits=hits("chezmoi")))
        if hits("dotfiles"):
            said.append(say("wt_dotfiles", hits=hits("dotfiles")))
        return ask(say("wt_home_ask", guard=guard, said=" ".join(said)))
    return context(say("passed", text="\n\n".join(notes))) if notes else None
