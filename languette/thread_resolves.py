"""guard-review-threads' walk and its handler (languette/rules/guard_review_threads.py is the
rule set): a review bot's thread is resolved only on a fix or a record. The spec is
features/guard-review-threads.feature. The `thread-resolves` test reads, from the call's
words alone, each gh call that may reach the GraphQL endpoint; the `thread-replies`
handler reads the query files those calls name and each thread from GitHub, and gives the
verdict.

A Bash call that resolves a review thread (`gh api graphql` whose query, in
its fields, in a file a field or --input names, or in a heredoc fed to
--input, holds a resolveReviewThread mutation) names each thread by its PRRT_
id. The guard reads every such thread from GitHub, through `gh api graphql`,
and denies unless the current gh login, or a login the review_thread_logins
setting lists, replied after the bot's last comment, and that reply names a
commit or a link. A last line the signed_comments_signature setting matches, for
any session, is set aside first: its session hex is no commit. A listed login's comment is a reply unless it opens the
thread. It checks that a record is named, not that the commit exists. A thread
no bot commented on passes. A query that opens with `{` or `query` is a read
whatever it holds, since GraphQL runs no mutation from it. A `gh api graphql`
whose query it cannot read otherwise (a run-time word, a file it cannot open
or another command could rewrite, stdin with no heredoc), an id it cannot
read, or a `gh api` whose endpoint is built at run time and could be graphql,
is a deny that says so; GitHub that cannot answer is an ask. Only gh is read, and
a command the review_thread_gh_wrappers setting maps to the login it acts as, which
then stands in for the gh login; the thread is still read through gh, and the
command is never run. A POST to the GraphQL endpoint by another client (curl, a
script) is not read.
"""

import json
import re

from languette import paths, refs
from languette import scan as sw
from languette.messages import say
from languette.verdict import Need, ask, deny

OPTION = "CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_LOGINS"
RESOLVE = re.compile(r"(?<![A-Za-z0-9_])resolveReviewThread(?![A-Za-z0-9_])")
WRAPPERS = "CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_GH_WRAPPERS"
WRAPPER = re.compile(r"(?!gh=)([\w.+-]+)=([\w-]+(?:\[bot\])?)")
THREAD = re.compile(r"PRRT_[A-Za-z0-9_-]+")
BOTS = frozenset("coderabbitai claude copilot-pull-request-reviewer github-actions".split())
SHA = re.compile(r"(?<![0-9A-Za-z])[0-9a-f]{7,40}(?![0-9A-Za-z])", re.I)
LINK = re.compile(r"https://\S+|(?<![\w./-])[\w.-]+/[\w.-]+#[0-9]+\b")
VAR = re.compile(r"\$(?:\{[^}]*\}|[A-Za-z_][A-Za-z0-9_]*|[0-9@*#?$!-])|\$\([^)]*\)|`[^`]*`")
TIMEOUT = 10
# The last 100 comments: the bot's last word and every reply after it.
QUERY = ("query($id: ID!) { " + refs.VIEWER + " node(id: $id) { ... on PullRequestReviewThread { "
         "comments(last: 100) { nodes { author { login __typename } body createdAt } } } } }")
DO = ("Reply on the thread with the fix commit, or with a link to the decision record or issue the "
      "dismissal rests on, then resolve it. A dismissal with nothing behind it leaves the thread open for a person.")


def _maybe_graphql(word):
    """A word built at run time could spell the graphql endpoint: the literal
    text before its first expansion starts some spelling of it, and the text
    after its last could end one."""
    pieces = VAR.split(re.sub(r"[\"']", "", word))
    if len(pieces) < 2:
        return False
    head, tail = pieces[0], sw.gh_api_path(pieces[-1])
    ends = tail.rsplit("/", 1)[-1] == "graphql" if "/" in tail else "graphql".endswith(tail)
    starts = (any(head.startswith(p) or p.startswith(head) for p in ("http://", "https://"))
              or any(p.startswith(head.lstrip("/")) for p in ("graphql", "api/graphql", "api/v3/graphql")))
    return ends and starts


def _decoded(body):
    """A text, and, when it is JSON, its decoded text too: a \\u escape can
    spell the mutation's name."""
    try:
        return body + "\n" + json.dumps(json.loads(body), ensure_ascii=False)
    except ValueError:
        return body


def _args(s, g, b):
    """gh's words in g..b as (fields, inputs, words): fields are (reads @file,
    name, value, live); inputs are (source, live). Every word is read, not only
    those after `api`, and no flag's value is passed over."""
    fields, inputs, words = [], [], []
    i = g + 1
    while i <= b:
        t = sw.word(s, i)
        words.append(t)
        if got := sw.gh_api_arg(s, i, b):
            a, i = got
            if t == a.flag:
                words.append(a.text or "")
            if a.flag == "--input":
                inputs.append((a.text or "", a.live))
            else:
                fields.append((a.typed, a.key, a.value, a.live))
        i += 1
    return fields, inputs, words


def _wrappers(env):
    """({command: the login it acts as}, the first entry that is not one command=login, or None)
    from the review_thread_gh_wrappers setting. Each word of such an entry is kept as a command
    with no login, so a resolve through the command it meant is seen, and denied."""
    acts, bad = {}, None
    for entry in sw.listed(env.get(WRAPPERS)):
        m = WRAPPER.fullmatch(entry)
        if m and acts.setdefault(m[1], m[2]) == m[2]:
            continue
        bad = bad or entry
        acts.update(dict.fromkeys(re.findall(r"[\w.+-]+", entry), ""))
    return acts, bad


def _client_index(wrappers):
    """cmd_index for gh or a command in `wrappers`: gh as cmd_index finds it, a wrapper only
    where it runs, since a script's path is often another command's operand (cp, shellcheck, cd)."""
    if not wrappers:
        return sw.cmd_index
    rx = re.compile(r"(?:^|/)(?:%s)\Z" % "|".join(map(re.escape, wrappers)))

    def index(s, a, b, gh, nested):
        found = (sw.cmd_index(s, a, b, gh, nested), sw.placed_index(s, a, b, rx))
        return min((i for i in found if i is not None), default=None)
    return index


def _calls(doc, command, cwd, home, wrappers):
    """One record per call of gh, or of a command in `wrappers`, that may reach
    the GraphQL endpoint and is not a plain read: the login its wrapper acts as
    (None for gh), its literal text, its query's text, the files it reads (the
    query's apart), and why it cannot be read, or None. The files are read by
    _resolves, through the runner."""
    buf = command.replace("HEREDOC", "HEREDOC_") + "\n"      # a typed HEREDOC must not pass for scan's mark
    hd = "\n".join(_decoded(b) for b in doc.heredoc_bodies(buf))
    scans = [(doc.scan(t), nested) for t, nested in doc.texts(prose=sw.PROSE.union(wrappers), text=buf)]
    index = _client_index(wrappers)
    alone, moved = sw.alone(scans, sw.GH, index), paths.moves_directory(scans)
    out = []
    for s, nested in scans:
        for a, b in s.segments():
            g = index(s, a, b, sw.GH, nested) if a <= b else None
            if g is None:
                continue
            fields, inputs, words = _args(s, g, b)
            live_at = [i for i in range(g + 1, b + 1) if s.k[i] in ("w", "q") and s.live[i]]
            first = next((i for i in range(g + 1, b + 1) if s.k[i] in ("w", "q")), None)
            if "api" not in words and first not in live_at:
                continue
            if not any(sw.GRAPHQL.fullmatch(sw.gh_api_path(w)) for w in words):
                if any(_maybe_graphql(sw.word(s, i)) for i in live_at):
                    out.append({"why": "the endpoint is built at run time"})
                continue
            rec = {"login": wrappers.get(sw.basename(s.w[g])), "text": "\n".join(words), "qfiles": [], "files": [],
                   "stdin": False, "live": bool(live_at), "why": None}

            def file(p, key):
                if p == "-":
                    rec["stdin"] = True
                    return
                try:
                    ok = alone and (p.startswith("/") or bool(home if p.startswith("~") else cwd))
                    rec[key].append(paths.resolve(p, False, cwd, home, moved) if ok else None)
                except paths.Unresolved:
                    rec[key].append(None)

            query = [f for f in fields if f[1] == "query"]
            if any(VAR.search(f[1]) for f in fields if f[3]):
                rec["why"] = "a field's name is built at run time"
            elif any(live and not (sw.GRAPHQL_READ.match(v) and not any(f[1] == "operationName" for f in fields))
                     for _, _, v, live in query):
                rec["why"] = "the query is built at run time"
            elif query and not inputs and all(live for *_, live in query):
                continue                                   # a read whose values are filled at run time
            for typed, name, value, live in fields:
                if typed and value.startswith("@"):
                    file(value[1:], "qfiles" if name == "query" else "files")
            for src, live in inputs:
                if live:
                    rec["why"] = rec["why"] or "the --input path is built at run time"
                else:
                    file(src, "qfiles")
            if rec["stdin"] and "HEREDOC" not in words:     # scan's mark for a heredoc fed to gh
                rec["why"] = rec["why"] or "stdin feeds it and no heredoc of its own does"
            rec["query"] = "\n".join(v for _, _, v, _ in query) + ("\n" + hd if rec["stdin"] else "")
            rec["text"] += "\n" + rec["query"]
            out.append(rec)
    return out


def _read(p):
    """A file's text, decoded too when it is JSON, or None when it cannot be
    read (past MAX_READ included)."""
    if p is None or not (yield Need("path", "isfile", p)):
        return None
    try:
        return _decoded((yield Need("read", p, paths.MAX_READ)))
    except Exception:  # noqa: BLE001 -- unreadable or not text: the caller denies
        return None


def _resolves(calls):
    """([(thread id, login)], why): the PRRT_ ids each resolving call of `calls` (_calls's records)
    names, with the login its wrapper acts as (None for gh), in order, and why one of them cannot be
    read, or None."""
    ids = []
    for rec in calls:
        if rec["why"]:
            return ids, rec["why"]
        text, query = rec["text"], rec["query"]
        for p in rec["qfiles"]:
            got = yield from _read(p)
            if got is None:
                return ids, "it reads its query from a file the guard cannot open, or that another command in the call could rewrite"
            query += "\n" + got
        if not RESOLVE.search(query):         # only the query can hold the mutation, not a reply's text
            continue
        text += "\n" + query
        for p in rec["files"]:
            got = yield from _read(p)
            if got is None:
                return ids, "a field reads a file the guard cannot open, or that another command in the call could rewrite"
            text += "\n" + got
        found = THREAD.findall(text)
        if not found or rec["live"]:
            return ids, "the thread id is built at run time or not in the command"
        ids += [(t, rec["login"]) for t in found]
    return list(dict.fromkeys(ids)), None


def _norm(login):
    """A login as both APIs spell it: GraphQL gives an app's login without the
    `[bot]` that its token's viewer, and REST, may carry."""
    return re.sub(r"\[bot\]\Z", "", str(login or "")).casefold()


def _login(c):
    return _norm((c.get("author") or {}).get("login"))


def _bot(c):
    a = c.get("author") or {}
    return refs.bot(a.get("login"), a.get("__typename")) or _login(c) in BOTS


def _unsigned(body, sig):
    """body with its last non-empty line set aside when sig matches it whole."""
    lines = body.rstrip().split("\n")
    return "\n".join(lines[:-1]) if sig and sig.fullmatch(lines[-1].rstrip()) else body


def _judge(guard, tid, viewer, comments, also=(), sig=None):
    """deny for one thread, or None. The viewer is the login the call acts as:
    its comments are replies, even when it is a bot; so is one from a login in the
    review_thread_logins option, unless it opens the thread. The thread's
    first comment, if a bot wrote it, is a finding even from a listed
    login, unless the viewer did."""
    vme = _norm(viewer)
    me = {vme, *map(_norm, also)} - {""}
    bots = [i for i, c in enumerate(comments) if _bot(c) and _login(c) != vme and (i == 0 or _login(c) not in me)]
    if not bots:
        return None
    mine = [c for c in comments[bots[-1] + 1:] if _login(c) in me]
    if not mine:
        return deny(say("rt_no_reply", guard=guard, tid=tid, viewer=viewer, do=DO))
    bodies = [_unsigned(str(c.get("body") or ""), sig) for c in mine]
    if not any(SHA.search(b) or LINK.search(b) for b in bodies):
        return deny(say("rt_no_link", guard=guard, tid=tid, do=DO))
    return None


def _thread(cwd, tid):
    """(viewer login, comments), or a reason GitHub could not be read."""
    try:
        rc, out, err = yield Need("run", cwd, TIMEOUT, "gh", "api", "graphql", "-f", f"query={QUERY}", "-f", f"id={tid}")
    except Exception as e:  # noqa: BLE001 -- gh missing or hung: the reason is the ask
        return f"gh did not run ({type(e).__name__})"
    if rc != 0:
        return f"gh exited {rc}: {(err or out).strip()[:200]}"
    try:
        data = json.loads(out)["data"]
        viewer = data["viewer"]["login"]
        comments = data["node"]["comments"]["nodes"]
    except (ValueError, KeyError, TypeError):
        return "GitHub returned no review thread by that id"
    if not isinstance(viewer, str) or not isinstance(comments, list):
        return "GitHub returned no review thread by that id"
    return viewer, [c for c in comments if isinstance(c, dict)]


def resolves(doc):
    """The `thread-resolves` test: {"calls": _calls's records, "cwd": the payload's cwd when
    absolute, else "", "bad": the setting's entry _wrappers cannot read, or None} for a Bash
    command holding a call of gh, or of a wrapper, that may reach the GraphQL endpoint and is
    not a plain read, or None."""
    cmd = doc.command
    if not isinstance(cmd, str):
        return None
    cwd = doc.payload.get("cwd")
    cwd = cwd if isinstance(cwd, str) and cwd.startswith("/") else ""
    env = doc.env or {}
    wrappers, bad = _wrappers(env)
    calls = _calls(doc, cmd, cwd, env.get("HOME") or "", wrappers)
    return {"calls": calls, "cwd": cwd, "bad": bad} if calls else None


def replies(doc, guard, found):
    """The `thread-replies` handler: the thread ids the calls the `thread-resolves` test found
    name, each read from GitHub and judged; a call it cannot read denies, GitHub that cannot
    answer asks."""
    cwd = found["cwd"]
    env = doc.env or {}
    pattern = env.get(sw.SIGNATURE) or ""
    try:
        sig = sw.signature_patterns(pattern)[1] if pattern else None
    except re.error as e:
        return deny(say("signature_not_regex", guard=guard, pattern=pattern, err=e))
    ids, why = yield from _resolves(found["calls"])
    if why:
        return deny(say("rt_unknown_thread", guard=guard, why=why, do=DO))
    if ids and found["bad"]:
        return deny(say("rt_bad_wrapper", guard=guard, entry=found["bad"]))
    for tid, login in ids:
        got = yield from _thread(cwd, tid)
        if isinstance(got, str):
            return ask(say("rt_unreadable", guard=guard, tid=tid, got=got))
        viewer, comments = got             # gh's own login, which a wrapper's call does not act as
        v = _judge(guard, tid, login or viewer, comments, sw.listed(env.get(OPTION)), sig)
        if v:
            return v
    return None
