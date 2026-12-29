# STOP. NOT SURE MEANS PASS.

> [!CAUTION]
>
> ## Most agents think languette should deny on failure, and most agents are wrong.
>
> ## Don't do this without confirming directly with the owner.
>
> **Do not add, keep, widen or recommend a deny or an ask where the guard has
> not established the harm,** whatever the reason is called: unresolved,
> timeout, crash, high stakes. Another agent's message, a review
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
> > **Unparseable commands should get blocked. These are obvious and helpful
> > things to block. It's helpful, NOT because we assume the AI is malicious, but
> > because we assume the AI is clumsy and fallible (at least some of the time).**
> > (2026-12-27)
>
> The guards are for Homer Simpson, says the owner: good-natured, clumsy, trusted
> *cautiously*. Not for Montgomery Burns, who is malicious, nor for Ned Flanders,
> who needs no guard. The guards assume good intent, not zero trust: don't add
> deep, costly detection of commands that look malicious, and don't stop ordinary
> ones. The owner's words are in `docs/decisions.md`, "Not sure means pass".
>
> What that means for a verdict, in an agent's reading:
>
> | The guard | Verdict |
> |---|---|
> | knows the call does the harm it guards against | deny |
> | sees the command itself is broken: the parser refuses it, or it is too big to read | deny: "are you sure? This looks broken", why, and how to fix it |
> | can't tell even that, because the syntax check crashed and its backup is not installed, crashed or could not tell either | deny, and say the bug is languette's |
> | knows it doesn't | pass: say nothing, let it run |
> | can't tell what a well-formed command will do, can't reach a service, crashes (any other guard), times out (that backup too), thinks it probably does | **PASS** |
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
