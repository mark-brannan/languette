"""The commands the scan knows by name: git and the tools that run it, the
forge clients, prose consumers, executors, wrappers and launchers. And the
readers that take a program's words apart: operands, getopt, listed, and the signature
setting shared by the guards that read it (signature_patterns).
"""

import re
from collections import namedtuple


# The tools that run git. home: its work tree is always $HOME, wherever it runs.
# repo: it takes the name of one of its repositories before the git arguments.
Wrapper = namedtuple("Wrapper", "home repo")
GIT_WRAPPERS = {"git": Wrapper(False, False), "yadm": Wrapper(True, False), "vcsh": Wrapper(True, True)}
GIT = re.compile(r"(?:^|/)(?:" + "|".join(GIT_WRAPPERS) + r")\Z")
GH = re.compile(r"(?:^|/)gh\Z")
GLAB = re.compile(r"(?:^|/)glab\Z")
# Either forge's client (docs/design/forges.md); client() says which a word is.
CLIENTS = re.compile(r"(?:^|/)(?:gh|glab)\Z")


def basename(w):
    """The name a command word runs: its last path part (`/usr/bin/git` is `git`)."""
    return w.rsplit("/", 1)[-1]


def client(w):
    """"gh" or "glab" for a word CLIENTS matches, by its basename."""
    return basename(w)


# A word that is cd, pushd or popd: the builtins that move the working directory.
CD = re.compile(r"\A(?:cd|pushd|popd)\Z")
# git's global options that take the next word as their value.
GIT_VALUE = frozenset("-C -c --git-dir --work-tree --namespace --config-env --attr-source".split())
# `git push`'s options that take the next word as their value. A push takes any unambiguous prefix
# of a long option; --exec is --receive-pack.
GIT_PUSH_VALUE = frozenset("-o --push-option --repo --receive-pack --exec".split())
# git's subcommands' options that take the next word as their value, by subcommand: git's program
# description (docs/design/guard-rules.md, "Primitives"). Long ones are listed whole; git takes any
# unambiguous prefix, and matching one is each walk's job, not this table's. A walk adds a subcommand
# here when it reads one, not before.
GIT_SUB_VALUE = {
    "commit": frozenset("-m -F -C -c -t --message --file --reuse-message --reedit-message --author --date "
                        "--template --cleanup --fixup --squash --trailer".split()),
    "push": GIT_PUSH_VALUE,
    "merge": frozenset("-s -X -m -F --cleanup --strategy --strategy-option --message --file --into-name".split()),
    "pull": frozenset("-s -X -o --cleanup --strategy --strategy-option --upload-pack --depth --shallow-since "
                      "--shallow-exclude --deepen --refmap --server-option --negotiation-tip".split()),
    "rebase": frozenset("-C -x -s -X --onto --whitespace --exec --strategy --strategy-option".split()),
    "am": frozenset("-C -p --quoted-cr --whitespace --directory --exclude --include --patch-format".split()),
}
PROSE = frozenset("grep egrep fgrep rg ag ack echo printf gh glab sed awk jq yq "
                  "cat tee test [ diff sort head tail wc tr cut less more".split()) | frozenset(GIT_WRAPPERS)
# Prose consumers that can run a quoted argument of theirs: git (`submodule foreach`, `rebase -x`),
# awk's system(), sed's e, `gh codespace ssh`, and the --pager of ag and ack or less's +!.
PROSE_RUNNERS = frozenset("awk sed gh ag ack less".split()) | frozenset(GIT_WRAPPERS)
# Process tools name a script to find it, not to run it.
PROSE_PROCESS = PROSE | frozenset("pkill pgrep killall ps lsof fuser which type".split())
LAUNCH = frozenset("npx bunx pnpm yarn bun".split())
LAUNCH_SUB = frozenset("exec dlx x".split())
# Package managers that stand in for each other in a command rule, and npm's aliases for `run`.
PM = frozenset("npm pnpm yarn bun".split())
RUN = frozenset("run run-script rum urn".split())
# Words that run what follows an unknown number of times.
LOOP = frozenset("for while until select xargs parallel watch -exec -execdir -ok -okdir".split())
EXEC = frozenset("sh bash zsh dash ksh ash busybox eval exec xargs su ssh sudo doas env nohup "
                 "timeout nice time watch parallel script chroot docker podman kubectl".split())
_FIND_EXECS = frozenset("-exec -execdir -ok -okdir".split())
_FIND_WRAPPERS = frozenset("sudo doas env nice nohup time command exec ionice xargs stdbuf timeout".split())
SHELL = frozenset("sh bash zsh dash ksh ash eval source .".split())
# Words that mark a segment whose quoted string is run as code: beside EXEC, the builtin,
# lockers, pagers and terminals that hand it to a shell, and shells and interpreters EXEC lacks.
RUNS_TEXT = EXEC | frozenset("trap flock runuser sg man tmux screen csh tcsh mksh fish pwsh "
                             "php lua deno bun osascript $SHELL ${SHELL}".split())
WRAP = frozenset("sudo env command exec time nice nohup timeout doas builtin "
                 "if then else elif while until do !".split())
# Wrappers and keywords that run the words after them as they stand, handing none to a shell.
PASSES_ON = WRAP | frozenset(["xargs"])
# Test runners' options whose value is a test's name or mark. A package manager's `test` runs
# a script this can't see, so it takes the JavaScript runners' name options.
JS_NAMES = frozenset("-t --testNamePattern -g --grep".split())
TEST_NAMES = {**dict.fromkeys(["pytest", "py.test"], frozenset("-k -m".split())),
              **dict.fromkeys("jest vitest mocha playwright".split(), JS_NAMES)}


def operands(words, valued=(), options=False):
    """`words` less each option in `valued` and its value, read as getopt reads them (a
    cluster `-xn ns` included); the other options stay only when `options`, each word once.
    An option outside `valued` is read as a flag, and `--` is one too. `valued` is a
    program's own table of options that take a value."""
    keep, valued = {}, frozenset(valued)
    for i, opt, w in _getopt(words, dict.fromkeys(valued, 1), False, ()):
        keep[i] = keep.get(i, True) and (opt is None or (options and opt not in valued))
    return [words[i] for i, k in keep.items() if k]


def getopt(words, options, abbreviate=False, ends=("--",)):
    """Read `words` as a getopt_long parser does: yield (option, word) for each option set,
    and (None, word) for each operand, every word past one of `ends` included. `options`
    maps an option (`-c`, `--file`) to how many words its value takes when not glued on with
    = or to its short letter, 0 for a flag; an option it lacks is a flag, so it cannot hide
    what follows it. A cluster `-xvf` sets each letter up to a valued one, whose value is the
    rest. With `abbreviate`, a unique prefix of a long option in `options` is that option."""
    for _, opt, w in _getopt(words, options, abbreviate, ends):
        yield opt, w


def option_values(words, options, names, ends=("--",)):
    """(index of the word that holds it, value) of each option in `names` that `words` sets, read
    as getopt reads them: `-c v`, `-cv`, `-xc v`, `--command v`, `--command=v`."""
    for i, opt, w in _getopt(words, options, False, ends):
        if opt not in names:
            continue
        glued = w.partition("=")[2] if w.startswith("--") else w[w.index(opt[1], 1) + 1:]
        if glued or (w.startswith("--") and "=" in w):
            yield i, glued
        elif i + 1 < len(words):
            yield i + 1, words[i + 1]


def _getopt(words, options, abbreviate, ends):
    """getopt's reading, each item led by the index of its word."""
    i, n = 0, len(words)
    while i < n:
        w = words[i]
        i += 1
        if w in ends:
            yield from ((x, None, words[x]) for x in range(i, n))
            return
        if w.startswith("--"):
            name, eq, _ = w.partition("=")
            same = [o for o in options if o == name]
            same = same or [o for o in options if abbreviate and o.startswith("--") and o.startswith(name)]
            name = same[0] if len(same) == 1 else name
            yield i - 1, name, w
            i += 0 if eq else options.get(name, 0)
        elif w.startswith("-") and w != "-":
            at = i - 1
            for j, ch in enumerate(w[1:], 1):
                yield at, "-" + ch, w
                if options.get("-" + ch):
                    i += options["-" + ch] if j == len(w) - 1 else 0
                    break
        else:
            yield i - 1, None, w


def listed(value):
    """The entries of a comma-separated setting, trimmed and non-empty; none
    when it is unset."""
    return [x.strip() for x in (value or "").split(",") if x.strip()]


# The setting a signed comment's last line must match; guard-signed-comments and
# guard-review-threads both read it.
SIGNATURE = "CLAUDE_PLUGIN_OPTION_SIGNED_COMMENTS_SIGNATURE"
ANY_HEX = "[0-9a-f]{8}"


def signature_patterns(pattern, hexid=None):
    """(the signature for this session, for any session) from the signed_comments_signature
    setting, {session} filled: the second matches a line that names another session.
    Raises re.error for a pattern that does not compile."""
    return re.compile(pattern.replace("{session}", hexid or ANY_HEX)), re.compile(pattern.replace("{session}", ANY_HEX))
