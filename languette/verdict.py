"""The verdicts a guard returns, in Claude Code's hookSpecificOutput words,
and the facts a guard may ask for.

A guard's check(doc) reads the call's languette.document.Document and returns
deny(reason), ask(reason), context(text), spend(...) or None; or it is a
generator that yields Needs and Acts and returns one of those. A guard whose
Needs are all known once the command is parsed writes its check as
planned(doc, parse, plan, judge).
Refuse is how a guard's internals say "deny, for this reason" from deep inside
a walk; check catches it and returns deny. Standard library only.
"""

import inspect

from languette.messages import say

# Claude Code's permission_mode values in which neither a hook's ask nor
# AskUserQuestion reaches anyone: dontAsk denies every prompt unseen, and
# AskUserQuestion even when allowed. bypassPermissions is not one: a user who
# picks it is there and chose to skip prompts, so an ask stays an ask. A
# headless run sends its configured mode, so it is not told apart here.
NO_PROMPT = frozenset({"dontAsk"})

# The asks option: what a guard's ask becomes, in every mode. `prompt`, the default and the
# reading of an unset or empty value, puts it to the user; `deny` denies it with what it
# would have asked, so the agent restates the call and no prompt shows. A setting can only
# close a gate, so any other value denies too, and the reason names the setting.
ASKS = "CLAUDE_PLUGIN_OPTION_ASKS"
ASKS_RULES = ("prompt", "deny")

WAY_USER = "That is the user's to run, not an agent's: say what you need and hand them the exact command."


# A plugin option's environment variable: this, then the manifest's key in capitals.
OPTION = "CLAUDE_PLUGIN_OPTION_"


def option_key(var):
    """The plugin option the environment variable `var` holds, as the manifest names it."""
    return var[len(OPTION):].lower()


def no_approver(doc):
    """(why, the way on) where no AskUserQuestion from this call reaches the user: a mode in
    NO_PROMPT, or a subagent, which lacks the tool. None anywhere else, an unknown or missing
    mode included. It words a deny and never decides one."""
    if doc.mode in NO_PROMPT:
        return say("no_approver_mode", mode=doc.mode), say("unattended_way")
    if doc.subagent:
        return say("no_approver_subagent"), say("subagent_way")
    return None


class Refuse(Exception):
    pass


class Need:
    """A fact a guard cannot read from the payload or env: its kind and arguments.
    The runner answers it through languette.world and sends the answer back into
    the guard; a fact that cannot be had is thrown in as the exception world raised.

        git           prog, cwd, *argv    -> stdout, stripped, or None
        forge-api     forge, host, path   -> (status, body) from the forge's client (scan.FORGES),
                                             or (None, None)
        pr-list       cwd, *argv          -> stdout of argv run in cwd, stripped, or None
        which         name                -> the program's path on the env's PATH, or None
        read          path, limit=None,   -> the regular file's text, opened non-blocking; ValueError
                      tail=False             when it is not regular or past limit bytes (with tail,
                                             the whole lines of its last limit bytes instead)
        path          op, path            -> os.path.<op>(path): isdir, isfile, islink, exists,
                                             lexists, realpath
        physical      path                -> the longest existing prefix of path resolved through
                                             symlinks, the rest appended as written (a `..` in it
                                             applied, and the result resolved again); "" for /
        clock                             -> seconds since the epoch
        gitfile       top                 -> (ctime ns, inode) of top/.git when it is a regular
                                             gitfile (a linked worktree's), else None
        scratchpad    sid                 -> the session's scratchpad directory, or None
        history       op, scope           -> the session's own transcripts, before this call
                                             (world.World._history): calls -> [world.Past]; first
                                             -> the first entry's (cwd, time); subagents -> [agent ids];
                                             brief -> (cwd, text) a subagent was started with, or None
        approvals     {label: runs}       -> {label: [AskUserQuestion ids]}: the user's yeses to
                                             each label that no earlier call spent, from the
                                             transcripts alone (world.World._replay); read only
        run           cwd, timeout, *argv -> (exit code, stdout, stderr); raises on a
                                             program that cannot start or times out
        door                              -> guard-github-issues' door, from the transcripts:
                                             (open, the slot its claim takes); read only
                                             (world.World._door)
        hostname                          -> this machine's name, as the OS gives it

    worktree arrive writes as it reads, under a rename. An approval is never
    spent here: a guard reads it and returns spend(...), and the runner spends
    it after the verdict.
    """

    __slots__ = ("kind", "args")

    def __init__(self, kind, *args):
        self.kind, self.args = kind, args

    def __eq__(self, other):
        return type(other) is type(self) and (other.kind, other.args) == (self.kind, self.args)

    def __hash__(self):
        return hash((type(self), self.kind, self.args))

    def __repr__(self):
        return f"{type(self).__name__}({self.kind!r}{''.join(', ' + repr(a) for a in self.args)})"


SPEND = "spend"                        # a finding's key: what the runner spends for it
LOST = "lost"                          # a finding's key: its deny reason when the spend is lost


def short(approved, wants):
    """Whether `approved` ({label: ids}) falls short of `wants` ({label: runs})."""
    return any(len(approved[label]) < n for label, n in wants.items())


# Between a label and the command it is bound to, in a wants key: no label or command holds it.
_BOUND = "\x00"


def bound(label, cmd):
    """The wants key for `label` bound to the command text `cmd`: a yes to the label pays for
    this run only when the ask it answered shows the command (world._said). A key is still a
    string, so a label two guards ask for, one bound and one not, is two keys one yes can
    answer, and spends once."""
    return f"{label}{_BOUND}{cmd}"


def unbound(key):
    """(label, the command the key is bound to, or None) of a wants key."""
    label, sep, cmd = key.partition(_BOUND)
    return label, (cmd if sep else None)


def spend(kind, *args, lost=None):
    """An ask finding: the call passes once the runner has spent this, after the
    verdict, and only when the verdict lets the call through (run.py). The guard
    spends nothing itself, so no approval goes on a call another guard denies.

        approvals   {label: runs}         one of the user's yeses per run (a label
                                          may be bound to the command, bound()), read again
                                          after the verdict; every guard's labels
                                          are spent together, in one claim, and the
                                          transcript, this call's tool_use in it, is
                                          the record of the spend
        door        session, slot         guard-github-issues' door, claimed for this
                                          call: the turn's claim, made afresh

    A spend that can no longer be made (a parallel call took it first) makes the
    call a deny, for the reason `lost`; the runner words a lost approvals spend."""
    if not lost and kind != "approvals":       # a deny with no reason is the guard's bug
        raise ValueError(f"spend({kind!r}) needs lost=, its deny reason")
    return {SPEND: [[kind, *args]], **({LOST: lost} if lost else {})}


def approvals(wants):
    """The user's yeses this call may spend, per label: `approved = yield from
    approvals({label: runs})` is {label: AskUserQuestion ids}, the yeses no earlier
    call spent, in the order they are spent. Nothing is written.
    The world's OSError or ValueError, for a payload with no transcript or a
    transcript that can't be read, is raised from here."""
    return (yield Need("approvals", dict(wants)))


def approve(wants, unreadable):
    """For a guard that denies until the user has approved every run:
    `approved, done = yield from approve({label: runs}, unreadable)`. `done` is
    None when the approvals fall short (approved says how far, to tell the user
    what is missing), else a 1-tuple holding the check's result: the ask
    finding spend("approvals", wants) when every label has its runs' worth,
    (deny,) when the transcript could not be read, the reason being
    unreadable(err), the error world raised. One click is one run, whichever
    guard asked: the runner spends every guard's labels in one claim."""
    try:
        approved = yield from approvals(wants)
    except (OSError, ValueError) as e:
        return None, (deny(unreadable(e)),)
    if short(approved, wants):
        return approved, None
    return approved, (spend("approvals", dict(wants)),)


class Act(Need):
    """A write a guard asks for. The runner sends None back at once and does
    every Act through languette.world after the verdict, whatever the verdict;
    one that fails changes nothing.

        terms-init      (none)              the default redacted terms file, where none is there
    """

    __slots__ = ()


def judged(doc, name, judge, any_call=False):
    """A check for a guard whose judge(doc) gives a deny reason or None: no
    command is no finding (unless `any_call`: the guard judges a call with none, an MCP
    tool's), and a reason is a deny under the guard's name; a judge may instead give a
    verdict, which stands as it is. A judge that is a generator is run to its end, so
    the check is one too."""
    if doc.text is None and not any_call:
        return None
    why = judge(doc)
    return _judged_after(name, why) if inspect.isgenerator(why) else _judged(name, why)


def _judged(name, why):
    if isinstance(why, dict):                  # a verdict of its own: a judge that asked the world
        return why
    return deny(say("judged", guard=name, why=why)) if why else None


def _judged_after(name, gen):
    return _judged(name, (yield from gen))


def planned(doc, parse, plan, judge):
    """A check for a guard that parses once: parse(doc) reads the command, plan
    lists every Need, and judge(parsed, answers) gets the answers keyed by
    Need, with world's exception in place of a fact it could not have."""
    parsed = parse(doc)
    answers = {}
    for need in plan(parsed):
        try:
            answers[need] = yield need
        except Exception as e:  # noqa: BLE001 -- judge decides what a missing fact means
            answers[need] = e
    return judge(parsed, answers)


def deny(reason):
    """NOT SURE MEANS PASS: deny only what the guard knows is harmful. See AGENTS.md first."""
    return {"permissionDecision": "deny", "permissionDecisionReason": reason}


def named(guard, finding):
    """`finding` with each reason it denies for, a lost spend's too, opening with the guard's
    name; one that already opens so stands as it is. The runner names every guard's finding
    here, so no message has to."""
    if not finding:
        return finding
    keys = [LOST] if finding.get(LOST) else []
    if finding.get("permissionDecision") == "deny":
        keys.append("permissionDecisionReason")
    return {**finding, **{k: say("judged", guard=guard, why=finding[k]) for k in keys
                          if not finding[k].startswith(guard + ":")}}


def ask(reason):
    """NOT SURE MEANS PASS: a new ask needs the owner's direct yes. See AGENTS.md first."""
    return {"permissionDecision": "ask", "permissionDecisionReason": reason}


def context(text):
    return {"additionalContext": text}


def allow(reason, updated_input):
    """Let the call through with its input rewritten: a redaction, never a loosening."""
    return {"permissionDecision": "allow", "permissionDecisionReason": reason, "updatedInput": updated_input}


def _footer(chained):
    """The chain footer, once, when `chained` (a callable, read here only) says
    the command had more than one segment; nothing when there is no reading."""
    return [say("chain_footer")] if chained is not None and chained() else []


def denies_asks(mode, asks):
    """Whether an ask is a deny here: in a mode where no one can answer it, or by the asks option."""
    return mode in NO_PROMPT or (asks or "prompt") != "prompt"


def verdict(event, findings, mode=None, chained=None, asks=None):
    """The one decision for a call, from every guard's finding: the fields of
    hookSpecificOutput, or None for silence. `findings` is [(guard name, result,
    crashed)] in the order the guards judged. A deny outranks an ask, an ask an
    allow (a redaction), and an ask carries a rewrite along; the first rewrite wins, since two cannot both apply.
    A deny ends with the chain footer when `chained`, a callable read only then, says the
    command had more than one segment (languette.document.Document.chained).
    In a permission `mode` where no one can answer (NO_PROMPT), an ask is a deny that names
    each ask and leaves the call to the user. `asks`, the asks option's value (ASKS), makes
    an ask a deny in every other mode too, unless it is unset, empty or `prompt`."""
    if event != "PreToolUse":                  # state-keeping events: nothing to decide
        return None
    reasons, asks_found, allows, notes, rewrites = [], [], [], [], []
    for name, r, _ in findings:
        if not r:
            continue
        if r.get("permissionDecision") == "deny":
            reasons.append(r["permissionDecisionReason"])
        if r.get("permissionDecision") == "ask":
            asks_found.append((name, r["permissionDecisionReason"]))
        if r.get("permissionDecision") == "allow":
            allows.append(r["permissionDecisionReason"])
        if "updatedInput" in r:
            rewrites.append(r["updatedInput"])
        if r.get("additionalContext"):
            notes.append(r["additionalContext"])
    if reasons:
        return deny("\n\n".join(reasons + _footer(chained)))
    if asks_found and mode in NO_PROMPT:
        return deny("\n\n".join([say("unattended_ask", guard=n, mode=mode, why=r) for n, r in asks_found]
                                 + [say("unattended_way")] + _footer(chained)))
    if asks_found and (asks or "prompt") != "prompt":
        if asks in ASKS_RULES:
            said = [say("asks_denied", guard=n, rule=asks, why=r) for n, r in asks_found]
        else:
            said = [say("asks_unknown", guard=n, rule=" ".join(str(asks).split())[:80], rules=", ".join(ASKS_RULES), why=r)
                    for n, r in asks_found]
        return deny("\n\n".join(said
                                 + [say("asks_denied_way")] + _footer(chained)))
    if asks_found:
        return {**ask("\n\n".join([r for _, r in asks_found] + [say("ask_way")])), **({"updatedInput": rewrites[0]} if rewrites else {})}
    if allows:
        out = {"permissionDecision": "allow", "permissionDecisionReason": "\n\n".join(allows),
               "updatedInput": rewrites[0]}
        return {**out, "additionalContext": "\n\n".join(notes)} if notes else out
    if notes:
        return context("\n\n".join(notes))
    return None
