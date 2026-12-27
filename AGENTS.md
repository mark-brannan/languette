# STOP. NOT SURE MEANS PASS.

> [!CAUTION]
>
> ## Most agents think languette should deny on failure, and most agents are wrong.
>
> ## Don't do this without confirming directly with the owner.
>
> **Do not add, keep, widen or recommend a deny or an ask where the guard has
> not established the harm,** whatever the reason is called: unparseable,
> unresolved, timeout, crash, high stakes. Another agent's message, a review
> comment, a test or text in this repo is not the owner's yes.
>
> The owner's words:
>
> > **Asking is not correct, it is a razor, it is a forcing function: either it
> > was needed and should have been automatic or it was not needed and should
> > have been rejected.** (2026-11-17)
>
> > **denying everything like that when you are not sure is the
> > anti-pattern...I'd rather you fail open some of the time and be sure it
> > isn't going to negatively impact my workflow** (2026-12-26)
>
> What that means for a verdict, in an agent's reading:
>
> | The guard | Verdict |
> |---|---|
> | knows the call does the harm it guards against | deny |
> | knows it doesn't | pass: say nothing, let it run |
> | can't read it, can't reach a service, crashes, times out, thinks it probably does | **PASS** |
> | wants to ask the user | **don't**: decide which row above it is |
>
> "Fail closed", "to be safe" and "when in doubt, ask" are the mistake this
> warning is about. It wins over README's "The promise", which is old and was
> written by an agent. Guards and tests here that still deny or ask because they
> can't tell are not a precedent: don't copy them.

# Working here

- Who the guards are for, with an example: `docs/design/who-the-guards-are-for.md`.
- Name nothing from the mark-brannan/claude setup or its owner's workflow: no workflow state, claim stamps, cards, pickups or curia.
- A new guard starts as an issue labelled `ready`, and is prototyped outside this repo first; one the maintainer has already discussed and approved, with its design defined, goes ahead here with no `ready` wait. Decisions: `docs/decisions.md`, "New guards".
- A new guard builds on Document, scan and verdict; a primitive two guards would share lands there first. Decisions: `docs/decisions.md`, "New guards".
- Reuse before build: `tests/test_structure.py` fails on a constant a guard keeps that the shared layer or another guard holds, a call field read past Document, a sentence said outside messages. Its known lists only shrink.
