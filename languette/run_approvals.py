"""The approval guards share: one AskUserQuestion yes per run, bound to the command as the
question showed it (spend_runs: ask-first, guard-infra, guard-databases), and the reading of a
built-in rule set for the last two (run_approval)."""

from languette.messages import say
from languette.secrets import quote
from languette.verdict import approve, bound, deny, no_approver


def spend_runs(doc, guard, runs):
    """Spend one of the user's approvals for each run, or deny, saying what each thing short of
    them still needs. `runs` is [(approve label, how many runs, unattended(cmd, why no one can
    be asked), need(cmd, approvals had))], the two giving its paragraph of the deny; entries
    that share a label add up. An approval is bound to the command as the ask showed it."""
    shown = quote(doc)
    if shown is None:          # no ask can show it without its secret
        return deny(say("approval_unshowable", guard=guard))
    wants = {}
    for label, n, _, _ in runs:
        key = bound(label, shown)
        wants[key] = n + wants.get(key, 0)
    approved, done = yield from approve(
        wants,
        lambda e: say("transcript_unreadable", guard=guard, err=e, cmd=shown,
                      then="Ask the user to run it themselves."))
    if done:
        return done[0]
    parts, alone = [], no_approver(doc)
    for label, _, unattended, need in runs:
        key = bound(label, shown)
        have = len(approved[key])
        if have < wants[key]:
            parts.append(unattended(shown, alone[0]) if alone else need(shown, have))
    parts.append(alone[1] if alone else say("ask_way"))
    return deny(say("judged", guard=guard, why="\n\n".join(parts)))


def run_approval(doc, guard, found, rules):
    """Each run of a rule in `found` spends one of the user's approvals of that rule; short of
    one per run, or in a loop, the call is denied. `found` is {"runs": {rule: [tool name per
    run]}, "looped": whether the command has a loop word}; `rules` maps a rule to (approve
    label, what it does, its cost, what to run instead, {tool} being the tool's name)."""
    found, loop = found["runs"], found["looped"]
    if loop:
        return deny(say("loop", guard=guard, what=", ".join(f"`{r}`" for r in found),
                        then="Run it once, on its own, after looking at what it would remove."))

    def entry(r):
        label, what, cost, instead = rules[r]
        n, instead = len(found[r]), instead.format(tool=found[r][0])
        return (label, n,
                lambda cmd, nobody: say("infra_unattended", cmd=cmd, what=what, rule=r, cost=cost,
                                        instead=instead, nobody=nobody),
                lambda cmd, have: say("infra_need", cmd=cmd, what=what, rule=r,
                                      times=(say("infra_times", n=n, have=have) if n > 1 else ""),
                                      cost=cost, instead=instead, label=label))
    return (yield from spend_runs(doc, guard, [entry(r) for r in found]))
