"""guard-github-issues' walk and its handlers (languette/rules/guard_github_issues.py is the
rule set): one GitHub or GitLab issue create, transfer or delete per human turn; never two in one call, never one in a loop. An issue number is an
identifier things link to where no agent can see, so minting or moving one is
a one-way door. The spec is features/guard-github-issues.feature.

The door is read from the session's transcripts, Claude Code's own record
(languette.world.World._replay): a human's turn opens it, and an identifier write since
then that ran, or has no result yet, shuts it; one whose result shows it never ran (the
user declined it, a hook denied it) shuts nothing. A subagent's calls count, from its own
transcript. Two writes in flight at once, from the main thread and a subagent, both find
it open, so a write that may take it also claims it (the `issue-door` handler's finding,
which the runner spends after the verdict, and only when no guard denies the call): a file
made afresh under $TMPDIR, named for the turn, that only one of them can make. The claim
is never read back.

A shut door has a second key: the user's yes, through AskUserQuestion, to an
option labelled exactly as `_label` names the write: its verb, and the issue
when the call names one, with its repo when the call does too ("File this
issue", "Delete issue o/r#7", "Delete issue 7"). A yes
to file opens no delete, and a yes to delete issue 7 opens no other. Each yes
allows one write and is spent the way ask-first spends one
(languette.world.World._replay), so several in a row take one question
each. A write that took the human turn's door spent no yes. In dontAsk, where
AskUserQuestion is denied unseen, a shut door's deny leaves the write to the
user instead of sending the agent to ask.

Counts as an identifier write: `gh issue create|new|transfer|delete`; `gh api`
POST to repos/o/r/issues; a graphql createIssue, transferIssue or deleteIssue;
the MCP create_issue, transfer_issue, delete_issue, and issue_write with
method create. On GitLab, through `glab`: `glab issue create|new|delete|del`;
`glab api` POST to projects/:id/issues or its issue's clone or move, DELETE
of an issue; a graphql createIssue, workItemCreate, issueMove or
workItemDelete. A graphql call whose query the command does not write out (an
--input or @file, or a value built at run time, with no heredoc feeding it)
counts as one write, whatever its mutation. A `gh` call with a threadId or
pullRequestReviewThreadId field and no --input (a reply or a resolve) still counts
as one, but never as a loop. `sh -c`, `eval` and `xargs` bodies
are read; a script file is not. The claim carries a languette- prefix
(languette.world.DOOR), so another plugin's copy of this guard never takes it.
"""

import re

from languette import scan as sw
from languette.messages import say
from languette.verdict import NO_PROMPT, Need, approve, deny, spend

# The tools hooks.json wires this guard to; the MCP ones by their name's tail.
TOOLS = re.compile(r"(?:Bash|mcp__.*__(?:create_issue|issue_write|transfer_issue|delete_issue))\Z")
_MCP_WRITE = re.compile(r"mcp__.*__(?:create_issue|transfer_issue|delete_issue)\Z")
_MCP_ISSUE_WRITE = re.compile(r"mcp__.*__issue_write\Z")
_REPEATS = re.compile(r"(?:^|/)(?:xargs|parallel|find)\Z")
_LOOP = frozenset("for while until select".split())
_LEAD = frozenset("do then else elif ! time { (".split())
# Each forge's client, a row (docs/design/forges.md): what it calls an issue
# identifier write, by the verb this guard names. issue: `<cli> issue` verbs;
# rest: (`<cli> api` path, method, verb), a call with no -X sending POST when
# it carries a field, GET otherwise; mutation: graphql mutations.
_CLIENTS = (
    (sw.GH, "gh", {"issue": {"create": "create", "new": "create", "transfer": "transfer", "delete": "delete"},
                   "rest": ((r"repos/[^/]+/[^/]+/issues", "POST", "create"),),
                   "mutation": {"createIssue": "create", "transferIssue": "transfer", "deleteIssue": "delete"}}),
    (sw.GLAB, "glab", {"issue": {"create": "create", "new": "create", "delete": "delete", "del": "delete"},
                       "rest": ((r"(?:api/v4/)?projects/[^/]+/issues", "POST", "create"),
                                (r"(?:api/v4/)?projects/[^/]+/issues/[^/]+/clone", "POST", "create"),
                                (r"(?:api/v4/)?projects/[^/]+/issues/[^/]+/move", "POST", "transfer"),
                                (r"(?:api/v4/)?projects/[^/]+/issues/[^/]+", "DELETE", "delete")),
                       "mutation": {"createIssue": "create", "workItemCreate": "create", "issueMove": "transfer",
                                    "workItemDelete": "delete"}}),
)
# A review-thread reply or resolve names its thread in a field (threadId or pullRequestReviewThreadId);
# createIssue, transferIssue and deleteIssue take a repository or an issue, never a thread.
_THREAD_FIELD = re.compile(r"(?i)\A(?:pullRequestReview)?threadId\Z")
SHUT = ("the door is shut. One issue create, transfer or delete per human turn, and this turn's is spent or "
        "the human has not spoken since.")
IN_FLIGHT = f"an issue create, transfer or delete is already in flight this turn. {SHUT}"
# An issue a delete or transfer names: its number, a GitHub issue URL, or a GitLab one (group/project/-/issues/n).
_NUMBER = re.compile(r"#?(\d+)|https?://[^/\s]+/([^/\s]+/[^/\s]+)/issues/(\d+)/?"
                     r"|https?://[^/\s]+/([^/\s]+(?:/[^/\s]+)+)/-/issues/(\d+)/?")


def _label(verb, number, repo=None):
    """The option a yes to this write must carry: its verb, and its issue (repo#number) when known."""
    if verb == "create":
        return "File this issue"
    if not number:
        return f"{verb.title()} this issue"
    return f"{verb.title()} issue {repo}#{number}" if repo else f"{verb.title()} issue {number}"


class _Writes:
    """Walks a command for identifier writes: `found`, a (verb, issue number or
    None, repo or None) per write, `loop` when one sits in a loop body or after a word that
    repeats it, and `unread` when a graphql write's query is not written out in the command."""

    def __init__(self, doc):
        self.found, self.loop, self.unread = [], False, False
        ti = doc.tool_input if isinstance(doc.tool_input, dict) else {}
        buf = str(ti.get("command", "")).replace("HEREDOC", "HEREDOC_")   # a typed HEREDOC must not pass for scan's mark
        self.hd = "".join(b + "\n" for b in doc.heredoc_bodies(buf))
        for text, nested in doc.texts(text=buf):
            s = doc.scan(text)
            self.depth = 0
            for a, b in s.segments():
                if a <= b:
                    self._segment(s, a, b, nested)

    def _emit(self, rep, verb, number=None, repo=None, loops=True):
        self.found.append((verb, number, repo))
        if loops and (self.depth > 0 or rep):
            self.loop = True

    def _segment(self, s, lo, hi, nested):
        i = lo
        while i <= hi and s.k[i] == "w":
            if sw._ASSIGN.match(s.w[i]):
                i += 1
                continue
            if s.w[i] in _LOOP:
                self.depth += 1
                break
            if s.w[i] not in _LEAD:
                break
            i += 1
        if s.k[lo] == "w" and s.w[lo] == "done" and self.depth > 0:
            self.depth -= 1
        for cmd, cli, row in _CLIENTS:
            g = sw.cmd_index(s, lo, hi, cmd, nested)
            if g is not None and g + 1 <= hi:
                self._client(s, lo, g, hi, cli, row)
                return

    def _client(self, s, lo, g, hi, cli, row):
        rep = any(s.k[i] == "w" and _REPEATS.search(s.w[i]) for i in range(lo, g))
        sub1 = sw.gh_verb(s, g + 1, hi)
        if sub1 is None:
            return
        if s.w[sub1] == "issue":
            sub2 = sw.gh_verb(s, sub1 + 1, hi)
            verb = row["issue"].get(s.w[sub2]) if sub2 is not None else None
            if verb == "create":
                self._emit(rep, "create")
            elif verb:
                arg = sw.gh_verb(s, sub2 + 1, hi)
                hit = _NUMBER.fullmatch(sw.word(s, arg)) if arg is not None else None
                number = hit and (hit[1] or hit[3] or hit[5])
                repo = number and ((hit[2] or hit[4] if hit else None) or sw.gh_repo(s, lo, g, hi, cli))
                self._emit(rep, verb, number, repo)
            return
        if s.w[sub1] != "api":
            return
        api = sw.gh_api(s, sub1 + 1, hi, cli)
        mutation = re.compile("(" + "|".join(row["mutation"]) + r")\s*\(")
        m = [x for i in range(sub1 + 1, hi + 1) if i not in api.skipped for x in mutation.findall(sw.word(s, i))]
        verb = next((v for path, meth, v in row["rest"] if meth == api.sent and re.fullmatch(path, api.path)), None)
        if verb:
            self._emit(rep, verb)
        if api.graphql:
            hd, self.hd = self.hd, ""
            m += mutation.findall(hd)
            for name in m:
                self._emit(rep, row["mutation"][name])
            # A query the command does not write out could be any mutation: one write, as
            # guard-private-terms reads it, unless every source is stdin and a heredoc of
            # this call's own (scan's HEREDOC mark among its words) feeds it.
            srcs = [a.text for a in api.args if a.flag == "--input" or a.key == "query"]
            fed = hd and any(s.k[i] == "w" and s.w[i] == "HEREDOC" for i in range(sub1 + 1, hi + 1))
            # Likely a reply or resolve: one write, never a loop. GitHub only, and not with --input, where fields go in the URL.
            thread = cli == "gh" and not any(a.flag == "--input" for a in api.args) \
                and any(_THREAD_FIELD.search(a.key or "") for a in api.args)
            if not m and api.writes is None and not (fed and srcs and all(x in ("-", "query=@-") for x in srcs)):
                self.unread = True
                self._emit(rep, "create", loops=not thread)


def _writes(doc):
    """([(verb, issue number or None, repo or None)] for this call's identifier writes, whether one is in a loop,
    whether one is a graphql query the command does not write out)."""
    tool = doc.tool
    ti = doc.tool_input if isinstance(doc.tool_input, dict) else {}
    if tool == "Bash":
        command = ti.get("command")
        if not isinstance(command, str):
            return [], False, False
        w = _Writes(doc)
        return w.found, w.loop, w.unread
    if isinstance(tool, str) and _MCP_WRITE.match(tool):
        verb = re.search(r"(create|transfer|delete)_issue\Z", tool)[1]
        number = ti.get("issue_number")
        number = str(number) if isinstance(number, int) or (isinstance(number, str) and number.isdigit()) else None
        owner, name = ti.get("owner"), ti.get("repo")
        repo = f"{owner}/{name}" if isinstance(owner, str) and isinstance(name, str) and owner and name else None
        return [(verb, number, number and repo)], False, False
    if isinstance(tool, str) and _MCP_ISSUE_WRITE.match(tool):
        return ([("create", None, None)] if ti.get("method") == "create" else []), False, False
    return [], False, False


def _session(payload):
    sid = payload.get("session_id")
    return sid if isinstance(sid, str) and sid else "none"


def written(doc):
    """The `issue-writes` test: {"writes": [(verb, issue number or None, repo or None)], "loop":
    whether one sits in a loop, "unread": whether one is a query the command does not write out},
    or {"unreadable": the error's kind} when the call cannot be read; None when it writes no issue
    identifier."""
    try:
        found, loop, unread = _writes(doc)
    except Exception as e:  # noqa: BLE001 -- fails closed
        return {"unreadable": type(e).__name__}
    return {"writes": found, "loop": loop, "unread": unread} if found else None


def door(doc, guard, found):
    """The `issue-door` handler: one write, outside a loop, takes the human turn's door, or a yes
    to its label opens the shut one; a batch, a loop or a call that cannot be read is denied."""
    if "unreadable" in found:
        return deny(say("gi_unreadable", guard=guard, kind=found["unreadable"]))
    n = len(found["writes"])
    if n > 1:
        return deny(say("gi_batch", guard=guard, n=n))
    if found["loop"]:
        return deny(say("gi_loop", guard=guard))
    why, take = yield from _door(doc.payload, _session(doc.payload))
    if found["unread"]:
        why = f"{say('gi_query_unread')}; {why}"
    label = _label(*found["writes"][0])
    ask = _ask(doc.mode, label)
    if take:
        # Lost after the verdict, the door is another write's: the user's yes is the way left.
        return spend("door", *take, lost=say("gi_door", guard=guard, why=IN_FLIGHT, ask=ask))
    _, done = yield from approve(
        {label: 1}, lambda e: say("gi_transcript", guard=guard, err=e, why=why, ask=ask))
    return done[0] if done else deny(say("gi_door", guard=guard, why=why, ask=ask))


def _ask(mode, label):
    """How a deny sends the agent to the user's yes; where no one can say yes (NO_PROMPT),
    it leaves the write to the user instead."""
    if mode in NO_PROMPT:  # any other mode, unknown or missing included, stays an ask
        return say("gi_ask_unattended", mode=mode, way=say("unattended_way"))
    return say("gi_ask", label=label, way=say("ask_way"))


def _door(payload, session):
    """(None, the door spend's (session, slot)) when this call may take the human turn's
    door; else (why it cannot, None). Nothing is taken here: the runner spends it after
    the verdict. A transcript that cannot be read keeps the door shut."""
    try:
        open_, slot = yield Need("door")
    except Exception:  # noqa: BLE001
        return SHUT, None
    if not open_ or not slot:
        return SHUT, None
    return None, (session, slot)
