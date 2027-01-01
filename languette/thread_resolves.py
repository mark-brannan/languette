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
read, or GitHub that cannot answer passes with a note; a `gh api` whose
endpoint is built at run time passes. With a command in the
review_thread_resolve_command setting, a call whose GraphQL document the guard
can read, and which runs the mutation, is denied with no thread read, and the
deny gives that command with the thread's id filled in. Only gh is read, and a
command the review_thread_gh_wrappers setting maps to the login it acts as, which
then stands in for the gh login; the thread is still read through gh, and the
command is never run. A POST to the GraphQL endpoint by another client (curl, a
script) is not read.
"""

import json
import re

from languette import paths, refs
from languette import scan as sw
from languette.messages import say
from languette.verdict import Need, context, deny

OPTION = "CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_LOGINS"
COMMAND = "CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_RESOLVE_COMMAND"
RESOLVE = re.compile(r"(?<![A-Za-z0-9_])resolveReviewThread(?![A-Za-z0-9_])")
WRAPPERS = "CLAUDE_PLUGIN_OPTION_REVIEW_THREAD_GH_WRAPPERS"
WRAPPER = re.compile(r"(?!gh=)([\w.+-]+)=([\w-]+(?:\[bot\])?)")
THREAD = re.compile(r"PRRT_[A-Za-z0-9_-]+")
BOTS = frozenset("coderabbitai claude copilot-pull-request-reviewer github-actions".split())
SHA = re.compile(r"(?<![0-9A-Za-z])[0-9a-f]{7,40}(?![0-9A-Za-z])", re.I)
LINK = re.compile(r"https://\S+|(?<![\w./-])[\w.-]+/[\w.-]+#[0-9]+\b")
# A GraphQL document's tokens: a block string, a string, a comment, a name or $variable, any other mark.
TOKEN = re.compile(r'"""(?:\\"""|(?!""")[\s\S])*"""|"(?:[^"\\\n]|\\.)*"|#[^\n\r]*|\$?[A-Za-z_][A-Za-z0-9_]*|[^\s,]')
VAR = re.compile(r"\$(?:\{[^}]*\}|[A-Za-z_][A-Za-z0-9_]*|[0-9@*#?$!-])|\$\([^)]*\)|`[^`]*`")
TIMEOUT = 10
# The last 100 comments: the bot's last word and every reply after it.
QUERY = ("query($id: ID!) { " + refs.VIEWER + " node(id: $id) { ... on PullRequestReviewThread { "
         "comments(last: 100) { nodes { author { login __typename } body createdAt } } } } }")
DO = ("Reply on the thread with the fix commit, or with a link to the decision record or issue the "
      "dismissal rests on, then resolve it. A dismissal with nothing behind it leaves the thread open for a person.")


def _decoded(body):
    """A text, and, when it is JSON, its decoded text too: a \\u escape can
    spell the mutation's name."""
    try:
        return body + "\n" + json.dumps(json.loads(body), ensure_ascii=False)
    except (ValueError, RecursionError):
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


def _operation(query, name):
    """The body, as tokens, of the mutation the GraphQL document `query` runs, `name` being the
    operationName sent or None; [] when it runs a read or the guard cannot tell what it runs."""
    toks = [t for t in TOKEN.findall(query) if t[0] != "#"]
    if '"' in toks:                                        # a string that never closes
        return []
    ops, depth, start, body = [], 0, 0, 0
    for i, t in enumerate(toks):
        if t in ("(", "[", "{"):
            if t == "{" and not depth:
                body = i
            depth += 1
        elif t in (")", "]", "}"):
            depth -= 1
            if t == "}" and not depth:
                ops.append((toks[start:body], toks[body:i + 1]))
                start = i + 1
    ops = [(head, b) for head, b in ops if head[:1] != ["fragment"] and (not name or head[1:2] == [name])]
    return ops[0][1] if len(ops) == 1 and ops[0][0][:1] == ["mutation"] else []


def _targets(query, name, values):
    """The thread id of each resolveReviewThread field the document `query` runs, in order, None
    for an id not written out. `values` are the variables sent, by name."""
    body, out = _operation(query, name), []
    for i, t in enumerate(body):
        if t != "resolveReviewThread" or body[i + 1] != "(":
            continue                                       # an alias of that name
        args = body[i + 2:(body + [")"]).index(")", i)]
        args = {k: v for k, colon, v in zip(args, args[1:], args[2:]) if colon == ":"}
        tid, whole = args.get("threadId", ""), args.get("input", "")
        if whole[0:1] == "$":
            given = values.get(whole[1:])
            tid = given.get("threadId") if isinstance(given, dict) else values.get(whole[1:] + "[threadId]")
        elif tid[0:1] == "$":
            tid = values.get(tid[1:])
        else:
            tid = tid.strip('"')
        out.append(tid if isinstance(tid, str) and THREAD.fullmatch(tid) else None)
    return out


def _documents(fields, inputs, heredocs):
    """What holds the document a gh call sends: its texts, any of which may be the one sent
    (`heredocs`, those fed to the command), or None for the last file the call names."""
    query = [(typed, v) for typed, name, v, _ in fields if name == "query"]
    if inputs:
        src, live = inputs[-1]
        if live:
            return []
    elif query and query[-1][0] and query[-1][1].startswith("@"):
        src = query[-1][1][1:]
    else:
        return [v for _, v in query[-1:]]
    return heredocs if src == "-" else None


def _sent(rec, text):
    """_targets of the document `text` holds: the text itself, or a JSON payload's query."""
    name, values = rec["operation"], rec["values"]
    if rec["payload"]:
        try:
            got = json.loads(text)
        except (ValueError, RecursionError):
            return []
        if not isinstance(got, dict) or not isinstance(got.get("query"), str):
            return []
        text, name = got["query"], got.get("operationName")
        if isinstance(got.get("variables"), dict):
            values = {**values, **got["variables"]}
    return _targets(text, name, values)


def _wrappers(env):
    """({command: the login it acts as}, the first entry that is not one command=login, or None)
    from the review_thread_gh_wrappers setting. Each word of such an entry but gh, whose login
    is read from GitHub, is kept as a command with no login, so a resolve through the command it
    meant is seen, and passes with a note."""
    acts, bad = {}, None
    for entry in sw.listed(env.get(WRAPPERS)):
        m = WRAPPER.fullmatch(entry)
        if m and acts.setdefault(m[1], m[2]) == m[2]:
            continue
        bad = bad or entry
        acts.update(dict.fromkeys(set(re.findall(r"[\w.+-]+", entry)) - {"gh"}, ""))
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
    bodies = doc.heredoc_bodies(buf)
    hd = "\n".join(_decoded(b) for b in bodies)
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
                continue                                   # an endpoint built at run time among them
            rec = {"login": wrappers.get(sw.basename(s.w[g])), "text": "\n".join(words), "qfiles": [], "files": [],
                   "stdin": False, "live": bool(live_at), "why": None}

            def file(p, key):
                if p == "-":
                    rec["stdin"] = True
                    return
                try:
                    ok = alone and (p.startswith("/") or bool(home if p.startswith("~") else cwd))
                    rec[key].append(paths.resolve(p, paths.PATTERN, cwd, home, moved) if ok else None)
                except paths.Unresolved:
                    rec[key].append(None)

            query = [f for f in fields if f[1] == "query"]
            rec["payload"] = bool(inputs)
            rec["documents"] = _documents(fields, inputs, bodies if "HEREDOC" in words else [])
            rec["operation"] = next((v for _, name, v, _ in fields if name == "operationName"), None)
            rec["values"] = {name: v for _, name, v, live in fields if not live}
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
    """A file's text, or None when it cannot be read (past MAX_READ included)."""
    if p is None or not (yield Need("path", "isfile", p)):
        return None
    try:
        return (yield Need("read", p, paths.MAX_READ))
    except Exception:  # noqa: BLE001 -- unreadable or not text: the caller says so
        return None


def _resolves(calls):
    """([(thread id, login)], why, targets): the PRRT_ ids each resolving call of `calls` (_calls's
    records) names, with the login its wrapper acts as (None for gh, "" when the setting does not
    say), in order, and why the first that cannot be read in full cannot, or None. The ids that can
    be read are still named. targets: the thread id, or None, of each resolve a document the guard
    read runs."""
    ids, whys, targets = [], [], []
    for rec in calls:
        whys += [rec["why"]] if rec["why"] else []
        text, query, last = rec["text"], rec["query"], None
        for p in rec["qfiles"]:
            got = last = yield from _read(p)
            if got is None:
                whys.append("it reads its query from a file the guard cannot open, or that another command in the call could rewrite")
            query += "\n" + _decoded(got or "")
        if not RESOLVE.search(query):         # only the query can hold the mutation, not a reply's text
            continue
        documents = [last or ""] if rec["documents"] is None else rec["documents"]
        sent = [_sent(rec, d) for d in documents]
        if all(sent):                         # two heredocs: whichever feeds it, it resolves a thread
            targets += [tid for each in sent for tid in each]
        text += "\n" + query
        for p in rec["files"]:
            got = yield from _read(p)
            if got is None:
                whys.append("a field reads a file the guard cannot open, or that another command in the call could rewrite")
            text += "\n" + _decoded(got or "")
        found = THREAD.findall(text)
        if not found or rec["live"]:
            whys.append("the thread id is built at run time or not in the command")
        ids += [(t, rec["login"]) for t in found]
    return list(dict.fromkeys(ids)), next(iter(whys), None), targets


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
    except Exception as e:  # noqa: BLE001 -- gh missing or hung: the reason is the note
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
    name, each read from GitHub and judged; a call it cannot read, or GitHub that cannot
    answer, passes with a note. With COMMAND set, a known resolve is denied, naming it."""
    cwd = found["cwd"]
    env = doc.env or {}
    pattern = env.get(sw.SIGNATURE) or ""
    try:
        sig = sw.signature_patterns(pattern)[1] if pattern else None
    except re.error as e:
        return deny(say("signature_not_regex", guard=guard, pattern=pattern, err=e))
    ids, why, targets = yield from _resolves(found["calls"])
    command = (env.get(COMMAND) or "").strip()
    if command and targets:
        run = "\n".join(command.replace("{thread}", tid or "<thread id>") for tid in dict.fromkeys(targets))
        return deny(say("rt_use_command", guard=guard, run=run))
    note = context(say("rt_unknown_thread", guard=guard, why=why, do=DO)) if why else None
    if ids and found["bad"]:
        note = note or context(say("rt_bad_wrapper", guard=guard, entry=found["bad"]))
    for tid, login in ids:
        if login == "":                    # a bad entry's command: whose reply counts is not known
            continue
        got = yield from _thread(cwd, tid)
        if isinstance(got, str):
            note = note or context(say("rt_unreadable", guard=guard, tid=tid, got=got))
            continue
        viewer, comments = got             # gh's own login, which a wrapper's call does not act as
        v = _judge(guard, tid, login or viewer, comments, sw.listed(env.get(OPTION)), sig)
        if v:
            return v
    return note
