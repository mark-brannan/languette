"""guard-git-stacked-base's walk and its handler (languette/rules/guard_git_stacked_base.py
is the rule set): deleting a remote branch that an open pull request
still names as its base or its head is denied. The spec is
features/guard-git-stacked-base.feature.

GitHub retargets a stacked PR only when its base disappears because the base
PR merged; deleted any other way, every PR on it closes, silently. So this
fires on remote-branch deletion only (`git push [<remote>] --delete|-d <ref>`,
`git push <remote> :<ref>`, `gh api -X DELETE .../git/refs/heads/<ref>`), and
asks GitHub, through `gh pr list` under `timeout 20`, whether an open PR names
the branch. `gh pr merge --delete-branch` names no branch and never fires;
local `git branch -d/-D` takes nothing from a PR.

GitLab retargets open merge requests only when their target is deleted as part
of its merge, so the same holds there: `glab api -X DELETE
projects/:id/repository/branches/<ref>` is a deletion too, and a deletion on a
project whose remote is a GitLab one asks `glab mr list` for an open merge
request whose target or source is the branch.

  an open PR found                -> deny
  gh absent, failing or timed out -> pass, with a note
  no timeout or gtimeout          -> pass, with a note; gh is never run unbounded
  a branch named by a variable or a glob, or git pointed at another
  repository (-C, --git-dir, GIT_DIR=)  -> pass, with a note

A deletion after a `cd` is looked up where it runs (cd_tracking.cwds), so it gets the
verdict it would get from a session started there; a directory the cd leaves unknown,
or more than one it may run in, passes with a note.
"""

import json
import re
from urllib.parse import unquote

from languette import scan as sw
from languette.cd_tracking import cd_present, cwds, _abspath
from languette.refs import remote_url
from languette.messages import say
from languette.verdict import Need, context, deny

_REPO = re.compile(r"(?:^|/)repos/[^/]+/[^/]+/")
_SHORT_O = re.compile(r"-[^o=-]*o\Z")   # -o, or a cluster ending in it (-fo): the value is the next word
_SHORT_D = re.compile(r"-[^o=-]*d")     # -d, or a cluster holding it (-qd, -do): what follows an o is its value
TIMEOUT = 20
LIST = "  gh pr list --state open --json number,baseRefName,headRefName"
# Each forge's client, a row (docs/design/forges.md): how it lists open PRs on a branch,
# by (its flag, the field it answers in) for the base side, then the head side.
_LISTS = {
    "github": {"cli": "gh", "argv": ("pr", "list", "--state", "open"),
               "json": ("--json", "number,title,baseRefName,headRefName"),
               "sides": (("--base", "baseRefName"), ("--head", "headRefName")), "number": ("number", "#"),
               "list": LIST},
    "gitlab": {"cli": "glab", "argv": ("mr", "list"), "json": ("-F", "json"),
               "sides": (("--target-branch", "target_branch"), ("--source-branch", "source_branch")),
               "number": ("iid", "!"), "list": "  glab mr list --target-branch <branch> -F json"},
}
# A GitLab REST branch deletion: the project in group 1, the branch, URL-encoded, in group 2.
_GL_BRANCH = re.compile(r"(?:api/v4/)?projects/([^/]+)/repository/branches/(.+)")
# ... and the sweep that deletes every merged, unprotected branch without naming one.
_GL_MERGED = re.compile(r"(?:api/v4/)?projects/([^/]+)/repository/merged_branches")


def _emit(out, repo, ref, forge=None):
    if ref.startswith("refs/heads/"):
        ref = ref[len("refs/heads/"):]
    if ref in ("", "HEAD"):
        return
    out.append((repo, "?" if sw.UNREADABLE.search(ref) else ref, forge))


def _git_push(s, a, b, nested, out, here):
    g = sw.cmd_index(s, a, b, sw.GIT, nested)
    if g is None:
        return
    call = sw.GitCall(s, a, g, b)
    if call.verb != "push" or s.k[call.sub] != "w":
        return
    # Another repository's remote: -C, --git-dir or GIT_DIR=; a work tree moves no remote.
    repo = "?" if any(kind != "WORKTREE" for kind, _, _ in call.places) else here
    words, skip, delete = [], False, False
    valued = [v for v in sw.GIT_PUSH_VALUE if v.startswith("--")]
    for i in call.args:
        if s.k[i] != "w":
            continue
        w = s.w[i]
        if skip:                               # the value of -o, --repo, ...: not the remote, not a ref
            skip = False
            continue
        if _SHORT_D.match(w) or sw.long_option(w, "--delete", "push"):
            delete = True                      # --d alone is ambiguous with --dry-run, and git refuses it
        if _SHORT_O.match(w) or ("=" not in w and any(sw.long_option(w, v, "push") for v in valued)):
            skip = True                        # git takes any unambiguous prefix of a long option
        else:
            words.append(w)
    seen_remote = False
    for w in words:
        if w.startswith(":"):                  # a deletion with or without --delete, never the remote
            _emit(out, repo, w[1:])
            continue
        if w.startswith("-"):
            continue
        if not seen_remote:
            seen_remote = True                 # the remote name
            continue
        if delete:
            _emit(out, repo, w)


def _gh_api(s, a, b, nested, out, here):
    g = sw.cmd_index(s, a, b, sw.CLIENTS, nested)
    v = sw.gh_verb(s, g + 1, b) if g is not None else None
    if v is None or sw.word(s, v) != "api":
        return
    cli = sw.client(s.w[g])
    api = sw.gh_api(s, v + 1, b, cli)
    m = _GL_BRANCH.fullmatch(api.path) if cli == "glab" else None
    if api.method == "DELETE" and m:
        # :id is the cwd's project; anything else names one glab -R reads.
        _emit(out, _cwd_or(sw.gl_project(unquote(m.group(1))), here), unquote(m.group(2)), "gitlab")
        return
    sweep = _GL_MERGED.fullmatch(api.path) if cli == "glab" else None
    if api.method == "DELETE" and sweep:
        _emit(out, _cwd_or(sw.gl_project(unquote(sweep.group(1))), here), "?", "gitlab")      # no branch is named
        return
    if cli == "glab" or api.method != "DELETE" or "refs/heads/" not in api.path:
        return
    # The endpoint names its repository; {owner}/{repo} is the cwd's.
    repo, w = "?", api.path
    if "{owner}/{repo}/" in w:
        repo = here
    else:
        m = _REPO.search(w)
        if m:
            rest = re.sub(r"^/?repos/", "", m.group(0)).rstrip("/")
            if not sw.UNREADABLE.search(rest):
                repo = rest
    _emit(out, repo, w[w.index("refs/heads/") + len("refs/heads/"):], "github")


def _cwd_or(repo, here):
    return here if repo == "-" else repo


def _here(places, a, start):
    """Where segment a runs, as deletions() names it: "-" for the session's cwd, an
    absolute directory a cd moved it to, "?" when it is unknown or may be more than one."""
    if places is None:
        return "-"
    p = places[a]
    if start is not None and p == {start}:
        return "-"
    return next(iter(p)) if len(p) == 1 and None not in p else "?"


def deletions(doc):
    """[(repo, branch, forge)] for each remote-branch deletion in the command, in order: repo
    is "-" for the cwd's repository, an absolute directory a cd moved the call to,
    "owner/name" when the command names one, "?" when git is pointed elsewhere or the
    directory is unknown; a branch of "?" is not a literal name; forge is the
    scan.FORGES key a forge client's API call names, None for git's, the remote's where it runs."""
    out = []
    cwd = doc.payload.get("cwd")
    start = _abspath(cwd) if isinstance(cwd, str) and cwd.startswith("/") else None
    scans = [(doc.scan(text), nested) for text, nested in doc.texts()]
    # A nested text starts where the session does only when no outer text moves.
    moved = any(cd_present(s) for s, nested in scans if not nested)
    cdpath = bool(doc.env.get("CDPATH")) or any("CDPATH=" in w for s, _ in scans for w in s.w)
    for s, nested in scans:
        places = None
        if moved or cd_present(s):
            places = cwds(s, None if nested and moved else start, doc.env.get("HOME"), cdpath)
        for a, b in s.segments():
            if a <= b:
                here = _here(places, a, start)
                _git_push(s, a, b, nested, out, here)
                _gh_api(s, a, b, nested, out, here)
    return out


def deleted(doc):
    """The `branch-deletions` test: {"deleted": deletions(doc)}, or None when there are none."""
    cmd = doc.text
    if not cmd or ("push" not in cmd and "refs/heads/" not in cmd and "repository/branches" not in cmd
                    and "merged_branches" not in cmd):
        return None
    out = deletions(doc)
    return {"deleted": out} if out else None


def open_prs(doc, guard, found):
    """The `open-prs` handler: asks the forge, through its client's PR list under a timeout
    (`gh pr list`, `glab mr list`), whether an open PR names a deleted branch as its base or
    its head; passes with a note when it cannot tell. git's deletion is on the forge of the
    remote where it runs, GitHub's unless that remote is a GitLab one; a deletion a cd moved is
    looked up there."""
    deleted, notes = found["deleted"], []
    if any(b == "?" for _, b, _ in deleted):
        forges = {f for _, b, f in deleted if b == "?"}
        lists = [row["list"] for k, row in _LISTS.items() if None in forges or k in forges]   # the cwd's forge is unread
        notes.append(say("sb_unresolved", guard=guard, list="\n".join(lists)))
    if any(r == "?" and b != "?" for r, b, _ in deleted):
        notes.append(say("sb_other_repo", guard=guard))
    deleted = [d for d in deleted if "?" not in d[:2]]
    cwd = doc.payload["cwd"]

    def where(repo):
        return repo if repo.startswith("/") else cwd
    remotes = {}
    for d in dict.fromkeys(where(r) for r, _, f in deleted if f is None):
        r = sw.remote((yield from remote_url(d)) or "")
        remotes[d] = r.forge if r and r.forge in _LISTS else None
    deleted = [(r, b, f or remotes.get(where(r)) or "github") for r, b, f in deleted]
    for forge in dict.fromkeys(f for _, _, f in deleted):
        if not (yield Need("which", _LISTS[forge]["cli"])):
            notes.append(say("sb_no_gh", guard=guard, cli=_LISTS[forge]["cli"]))
            deleted = [d for d in deleted if d[2] != forge]
    bound = None
    for t in ("timeout", "gtimeout") if deleted else ():       # GNU coreutils' name, then Homebrew's
        if (yield Need("which", t)):
            bound = t
            break
    if deleted and not bound:
        lists = [_LISTS[f]["list"] for f in dict.fromkeys(f for _, _, f in deleted)]
        notes.append(say("sb_no_timeout", guard=guard, list="\n".join(lists)))
        deleted = []
    for repo, b, forge in dict.fromkeys(deleted):
        row = _LISTS[forge]
        key, sigil = row["number"]
        for (side, field), base in zip(row["sides"], (True, False)):
            argv = [bound, str(TIMEOUT), row["cli"], *row["argv"]]
            argv += [side, b] if repo == "-" or repo.startswith("/") else ["-R", repo, side, b]
            out = yield Need("pr-list", where(repo), *argv, *row["json"])
            if not out:
                notes.append(say("sb_unreadable", guard=guard, b=b, list=row["list"]))
                break
            try:
                prs = [f"{sigil}{p[key]} {p['title']}" for p in json.loads(out) if p.get(field) == b]
            except (ValueError, TypeError, KeyError, AttributeError):
                notes.append(say("sb_unparsed", guard=guard, b=b))
                break
            listed, gl = "\n".join(prs), forge == "gitlab"
            if prs and base and gl:
                return deny(say("sb_base_open_gl", guard=guard, b=b, prs=listed, advice=say("sb_advice_gl", b=b)))
            if prs and base:
                return deny(say("sb_base_open", guard=guard, b=b, prs=listed, advice=say("sb_advice", b=b)))
            if prs and gl:
                return deny(say("sb_head_open_gl", guard=guard, b=b, prs=listed))
            if prs:
                return deny(say("sb_head_open", guard=guard, b=b, prs=listed))
    return context(say("notes", notes="\n\n".join(notes))) if notes else None
