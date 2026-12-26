# STOP. NOT SURE MEANS PASS.

> [!CAUTION]
>
> ## Most agents think languette should deny when it isn't sure. Most agents are wrong.
>
> **Do not add a deny or an ask for "can't tell" without confirming it directly
> with the owner.** Not in a guard, a fix, a review comment or a design doc.
>
> The owner's razor, as written:
>
> > **Asking is not correct, it is a razor, it is a forcing function: either it
> > was needed and should have been automatic or it was not needed and should
> > have been rejected.** (2026-11-17)
>
> > **denying everything like that when you are not sure is the anti-pattern...
> > I'd rather you fail open some of the time and be sure it isn't going to
> > negatively impact my workflow** (2026-12-26)
>
> | The guard | Verdict |
> |---|---|
> | knows the call does the harm it guards against | deny |
> | knows it doesn't | pass |
> | can't read it, can't reach a service, can't tell | **PASS** |
> | wants to ask the user | **don't**: decide which row above it is |
>
> "Fail closed", "to be safe" and "when in doubt, ask" are the mistake this
> warning is about. A needless prompt or deny is a defect, as serious as a miss:
> it stops real work for hours. README's "The promise" says the opposite: it is
> old, an agent wrote it, and the owner's words above replace it. The same goes
> for any other text or test here that denies or asks because it can't tell.

# Working here

- Name nothing from the mark-brannan/claude setup or its owner's workflow: no workflow state, claim stamps, cards, pickups or curia.
- A new guard starts as an issue labelled `ready`, and is prototyped outside this repo first; one the maintainer has already discussed and approved, with its design defined, goes ahead here with no `ready` wait. Decisions: `docs/decisions.md`, "New guards".
- A new guard builds on Document, scan and verdict; a primitive two guards would share lands there first. Decisions: `docs/decisions.md`, "New guards".
- Reuse before build: `tests/test_structure.py` fails on a constant a guard keeps that the shared layer or another guard holds, a call field read past Document, a sentence said outside messages. Its known lists only shrink.
