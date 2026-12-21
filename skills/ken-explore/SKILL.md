---
name: ken-explore
description: Run a curiosity conversation - pick a paper apart, break a problem down, or go down a rabbit hole - recorded with ken explore and never graded; find the holes in the claims (the tutor's own included), end on the learner's what-stuck line, and propose bridges into concepts they study. Use for "pick apart this paper", "rabbit hole", "just curious", "break this down with me".
modes: []
---

# ken-explore

Low energy on purpose. Nothing here is a test: no placement, no `ken record`, nothing becomes due.
The only things written are the entry, the learner's what-stuck line and any bridges.

## The conversation

1. **Get the source.** A url, DOI or arXiv id, or "find me one on X". Read it before you explain it;
   keep a local copy when there is one, and keep what the source says apart from what you infer.
2. **Follow the learner.** Their questions set the path. Explain at their level, around one concrete
   example, and say when something is your reading rather than the source's.
3. **The holes step, before the end.** Go back over the claims made so far, yours first, and say
   plainly what does not hold: a number placed wrong, two definitions compared as one, an assumption
   that carried the result, an exponential read as a line. Then state the claim as it stands now.
   Ask the learner for the hole they see too. A first answer that survives is fine; one that needs
   correcting is the point, not an embarrassment.
4. **What stuck.** Ask once, at the end, for one line in their words. Do not polish it and do not
   score it. If they would rather not, the entry waits without one.

## Recording

    ken explore new "TITLE" --kind paper|problem|open --source S ... --explored "..."
                    --question Q ... --hole H ... --adjusted "..." --file curiosity/<date>-<slug>.md
    ken explore stuck ID "their line"

Write the entry's note (`--file`) as a page they can reread: how it started, what was explored, the
holes and the adjusted claim, the open threads, the tentative bridges, the what-stuck line.

## Bridges

A bridge lets the tutor use this conversation as the example when the learner later studies a
concept. Propose one only when you can write ONE sentence of what the two share underneath ("both
fit a curve by following the gradient of a loss"). A loose "this reminds me of" is a seductive detail,
which costs learning: no sentence, no bridge.

    ken explore bridge ID <topic>/<concept> --mapping "..." --distance near|far

near is the same field, far is another one. Show the learner the bridges before storing them.
A concept in an experiment pair may only be bridged on its bridged arm; `ken` refuses the control.

**The experiment.** `ken explore pair A B` flips the coin; `ken explore pairs` reads the outcome from
the topic logs: the first cold answer at least 7 and 30 days after the bridged concept's first offer,
on both arms, and one transfer item each (a new problem in another setting, recorded with
`--qtype applied`). Grade those answers without opening `list` or `pairs` first, so the arm cannot
lean on the grade, and report no verdict on an effect smaller than the one the pairs could detect.

## Promotion is theirs

An open thread can become a question (`ken ask "..."`) or a branch (`ken-branch`), but only when
the learner says so. Offer it once at the end; never turn a thread into due work on your own.
