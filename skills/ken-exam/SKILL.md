---
name: ken-exam
description: Get a learner through an exam - practice exams in the exam's format, readiness, the exam date, and recording the pass. Use for `intent: pass` lines and topics, "practice exam", "am I ready", "just pass it".
modes: [exam]
---

# ken-exam

For what an exam needs, not deep understanding (that is `ken-climb`). Exam-scope concepts only.

- `ken next` offers a practice exam once half the exam concepts are studied, then every two weeks.
- The date: `ken cert exam-date <topic> --set YYYY-MM-DD`; reviews then land before it.
- The exam's own weights: `:: weight:N` on each `## Path` rung (percent of the exam, from its outline); a
  rung without one is left out of the draw. With no weights the draw goes by domain size.
- A practice exam: `ken cert exam <topic> --n 20`; record each answer
  `ken record <topic> <concept> ok|partial|miss --mode exam --confidence low|med|high` (add
  `--guess` when they guessed; an exam answer gets no hints).
- Readiness: read the domain mix of misses; drill the weakest domain with `ken-drill`.
- After the real exam: `ken cert passed <topic> --emit` (`--on YYYY-MM-DD` if it was not today) prints the credential line for
  `## Held` in facts.md (the learner pastes it); the topic is then complete and off the schedule.
