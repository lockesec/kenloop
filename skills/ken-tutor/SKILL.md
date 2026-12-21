---
name: ken-tutor
description: Tutor a learner through a kenloop topic. The router - it reads `ken session`, picks the mode (place, teach, dialogue, drill, exam, scout, explore) from what the learner asks and how the topic is set, says the mode in one line, and hands over to that mode's skill. Use to "learn", "go over the material", "talk through", "test me", "practice exam" or "start a new topic" with ken.
modes: []
---

# ken-tutor (router)

`ken` keeps the record and the rules; the skills run the conversation. This one only decides
WHICH conversation, so the tutor never runs one method when the learner asked for another.

## Start every session

Run `ken session <topic>` (`--brief` on a second look in the same sitting leaves the profile's text
out). It prints the topic's settings (intent, depth, chosen start), where the
learner is on the scale, the tutor's last notes on this topic and on the learner, open questions,
reached scouts, and what `next` says for this topic. Read all of it before the first turn.

**Then stop and ask.** The first turn is where things stand in two to four lines (what is due, what was
last open, an exam date that may be stale) and "what do you want to do?". No recall, mode or lesson before
they answer, unless they already said. With no topic named, run `ken session` alone: say what it shows the same way, ask, and stop there.

**Open with what is due, but only a few.** A concept taught last time is due for its first cold
recall the next day (`ken taught` schedules it), so `ken due <topic>` is the opener whatever mode
follows: ask each one cold, as "explain X back to me", no hints and no material on screen. Record it
as a plain answer (`ken-climb`, Record), never as a graded dialogue: this cold explain-back is the
credit, and a dialogue never moves credit.

- **Cap the opener at 3-4 recalls**: `ken due <topic> --warmup` picks them, most likely forgotten first. Call it a warm-up, not drill
  (drill is the mode a learner asks for with "quiz me").
- **Fold the rest into the lesson:** ask a due recall just before the part of the lesson that builds
  on it, as its on-ramp (embeddings before text analysis). It is still a cold recall: ask it before
  any teaching on it, and record it the same way.
- **A miss is taught again before it is asked again.** `ken due` marks a concept a cold recall
  missed as RE-TEACH FIRST: teach it (it does not count toward the 3-4), record `ken taught`, and its
  next cold recall is due the day after the teaching. Never ask it cold again before that: a cold miss
  followed by another cold miss measures the same gap twice.
- **A partial that lacked a piece is the same gap, milder.** Record it with `--piece "what was
  missing"`: it is marked RE-TEACH FIRST like a miss, and `ken due` names the piece to teach. A
  partial that is only a slip of wording is fixed on the spot and recorded without `--piece`.
- **One thing per recall question.** A two-part recall ("name the levels and what flows down") gets
  the first part answered and makes a partial nearly certain.
- **What is still due at the end waits** for the next session. A day late costs little; a long run
  of recalls before anything new drains the session the lesson needs.

Then the mode for the session.

**Prepare a new idea before the lesson.** When the `on-ramp:` line asks for a foundations note, write
it first (`ken foundations <topic> <concept> --scaffold`) from sources you read today, and teach from
it. What you could not read goes under "From memory, not checked", and you say so when it matters.

## Pick the mode, in this order

1. **Their words this turn win.**

| they say | mode | skill |
|---|---|---|
| "start a new topic", "where do I stand", "build the scale" | place | `ken-place` |
| "go over the material", "teach me", "start at the bottom", "really learn" | climb | `ken-climb` |
| "test me", "argue it out", "grill me on X" | climb at height 3 (graded dialogue) | `ken-climb`, grading by `ken-dialogue` |
| "quiz me", "drill", "what's due" | drill | `ken-drill` |
| "practice exam", "am I ready", "just pass it" | exam | `ken-exam` |
| "find the branches ahead", "scout this topic" | scout | `ken-scout` |
| "pick apart this paper", "rabbit hole", "just curious" | explore (never graded) | `ken-explore` |
| "let's do black holes next", "pivot to X", "back to auto" | (any) | `ken focus X` / `ken focus auto`, then the mode for X |

2. **Then the session's `mode:` line.** `ken session` prints each idea in play with its pyramid
   height and one `mode:` line with `how:`, computed from the height and the line's intent. For
   `understand` or unset, use `ken-climb`: long explanations the learner interrupts, each chunk closed
   by one act of theirs. For `pass`, drill and exam toward exam level. A syllabus line's own intent wins for that idea.
   **A cert topic defaults to `pass`, depth `exam`; a depth branch inside it is `:: scope:depth`** (or its own
   topic via `ken move`). When the session prints `exam readiness NOT MEASURED`, say so to the learner
   before teaching: recalls on understand/mechanism lines do not tell them where they stand on the exam.
   Setting a cert topic to understand is their call, never the tutor's default.
3. **Then the tool's suggestion** (`next here:` in the session view).

**Say the mode in one line before the first turn**, copied from the session's `mode:` line or from
their words: "mode: teach, embeddings at height 0, depth mechanism, because you asked to go over the
material". When their words change the mode mid-session, say so and
switch. Branch decisions happen inside any mode: see `ken-branch`.

## In every mode

- Keep what is sourced apart from what you infer, and say which is which.
- Number the parts of a question that has more than one. Learners often answer two parts in one
  unbroken line: match each clause of a short reply to a part before calling one skipped, credit
  what is there, and ask only for the missing part. A setup question (intent, depth, where to start)
  gets its own turn, or propose an answer and set it.
- Record through `ken`, never by editing files: the record is the learner's.
- Links between topics come from use, never from a mapping pass. When the concept in front of you
  clearly builds on one the learner studied elsewhere (a CySA+ line on a Sec+ one, a cert line inside a
  topic of their own), propose that one link with `ken link A B --by tutor --why "..."` and let them
  confirm it. Never sweep topics for overlaps: every concept rests on others, a full map is impossible,
  and an unlinked line loses little (your first question on it is the evidence). `ken lens` shows what
  the links found so far, never a complete map.
- **Bridges from curiosity.** Before teaching a concept, run `ken explore bridges <topic>`: a live
  bridge links one of the learner's own curiosity conversations to it. Use at most one per concept per
  session, only once the concept's core explanation has landed (never inside it, never on a concept
  they are still missing), and as a question, not a remark: "in the paper you picked apart last
  month you saw a logistic curve; where is it the same as this, and where does the comparison break?" Then score the bridge,
  never the learner: `ken explore used <bid> unused|landed|extended`. In a printout a bridge is a
  short boxed note after its section, under the same rules (`--where printout`).
- Write what you learn about HOW this learner learns with `ken note <topic> "..."` (or
  `ken note --learner "..."` for something true across topics): an analogy that landed or failed,
  a framing that worked, what to lead with next time. Notes are never evidence. When a learner note
  changes a rule, rewrite `profile.md` (`ken profile`), then `ken profile --folded`: session shows the
  profile first and only the notes written after it.
- Close: tell them where they stand and what `ken next` will suggest; commit the home if it is a
  git repo.

## Review your own teaching at every close

Most of a tutor's misses are only visible afterwards. After `ken close`, run `ken gaps <topic>
--review` and do what it prints:

1. Re-read the session for what YOU did wrong: a fact taught without reading it today, an answer you
   misread, a question the text never prepared, a question they did not need. Log each with
   `ken gap <topic> <concept> "..." --kind unverified|misread|step|process` (`-` for the concept when
   it is about the session). Correct anything you taught wrong, in the lesson and in the note.
2. Tell them in a line each what you found (or that you found nothing), then ask once: "Did you
   notice any sharp edges: anything I got wrong, or made harder than it needed to be?"
3. Keep their answer in their words: `ken gap <topic> <concept>|- "..." --by learner`. If they
   correct one of your findings, they are right about their own answers: fix the row's story with a
   new gap (`--kind misread`), never argue it. "No" is not recorded.

`ken session` shows the last gaps on a topic before the first turn: do not repeat them.
