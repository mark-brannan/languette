"""The approval two guards share, guard-infra and guard-databases: a command that breaks one
of a guard's built-in rules runs once the user has said yes to that rule, for that command
as the question showed it, through AskUserQuestion."""

from languette.messages import say
from languette.secrets import quote
from languette.verdict import NO_PROMPT, approve, bound, deny


def run_approval(doc, guard, found, rules):
    """Each run of a rule in `found` spends one of the user's approvals of that rule; short of
    one per run, or in a loop, the call is denied. `found` is {"runs": {rule: [tool name per
    run]}, "looped": whether the command has a loop word}; `rules` maps a rule to (approve
    label, what it does, its cost, what to run instead, {tool} being the tool's name)."""
    found, loop = found["runs"], found["looped"]
    if loop:
        return deny(say("loop", guard=guard, what=", ".join(f"`{r}`" for r in found),
                        then="Run it once, on its own, after looking at what it would remove."))
    shown = quote(doc)
    if shown is None:          # no ask can show it without its secret
        return deny(say("approval_unshowable", guard=guard))
    # Bound to this command: a yes pays only for a command its ask showed.
    key = {r: bound(rules[r][0], shown) for r in found}
    approved, done = yield from approve(
        {key[r]: len(found[r]) for r in found},
        lambda e: say("transcript_unreadable", guard=guard, err=e, cmd=shown,
                      then="Ask the user to run it themselves."))
    if done:
        return done[0]
    parts = []
    for r in found:
        label, what, cost, instead = rules[r]
        n, have = len(found[r]), len(approved[key[r]])
        if have >= n:
            continue
        if doc.mode in NO_PROMPT:  # any other mode, unknown or missing included, stays an ask
            parts.append(say("infra_unattended", cmd=shown, what=what, rule=r, cost=cost,
                             instead=instead.format(tool=found[r][0]), mode=doc.mode))
            continue
        parts.append(say("infra_need", cmd=shown, what=what, rule=r,
                         times=(say("infra_times", n=n, have=have) if n > 1 else ""),
                         cost=cost, instead=instead.format(tool=found[r][0]), label=label))
    parts.append(say("unattended_way") if doc.mode in NO_PROMPT else say("ask_way"))
    return deny(say("judged", guard=guard, why="\n\n".join(parts)))
