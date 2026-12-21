# For an assistant: `ken-mcp`

`ken-mcp` is a stdio MCP server over a fixed set of `ken` verbs (session, next, due, record, taught,
talk, close and the other study verbs; the job-search readers). It runs `ken` itself, found beside its
own Python first and then on PATH, takes no free-form flag and no path outside the study home (the one
path, a resume for `jobs check-claims`, is relative with no `..`), and refuses control and bidirectional
characters in any value. Exit codes come back as answers: 0 ok, 1 findings, 2 NOT EVALUABLE, 3 drift; 64 (the call
did nothing) sets `isError`. Register it with your assistant, e.g. `claude mcp add kenloop -- ken-mcp`.

## Tools

Each tool runs the `ken` command named in its description, with that command's arguments, checked
before it runs. Each row is the description the server gives your assistant, word for word (a test
holds the two together); a tool that writes says what it writes.

| Tool | What it does |
|---|---|
| `ken_next` | The single most useful thing to do now (ken next); with slug, what to do next inside that topic's session (topic is the older name for slug). Read only. |
| `ken_session` | Start a study session: settings, where the learner is, tutor notes, the mode line and what to do next in one topic (ken session). With no slug: where every topic stands, choosing nothing; ask the learner what they want to do. Read only. |
| `ken_board` | Every topic: mastery and what is due (ken board). Read only. |
| `ken_due` | Reviews due today (ken due): every topic, or one topic (slug), or one lane. warmup N picks the N of one topic to open a session with, most likely forgotten first. Read only. |
| `ken_mastery` | Badges per concept of one topic, with calibration and exam coverage (ken mastery). Read only. |
| `ken_talk` | What is known about one concept and how the learner's reasoning on it has gone (ken talk); protocol prints the graded-dialogue method. Read only. |
| `ken_cert_exam` | Draw a practice exam from a topic's question bank, across domains by size (ken cert exam). Read only: record each graded answer with ken_record. |
| `ken_notes` | Every note the tutor has written - printouts, foundations, reading notes, dialogues - by topic and kind, newest first, with paths (ken notes). Read only; the learner reads them all from <home>/notes/index.html. |
| `ken_doctor` | Health of the study home and its sidecars (ken doctor; no --fix); study leaves the job search out. Read only. |
| `ken_jobs_board` | Every tracked role in one table (ken jobs board). Read only. |
| `ken_jobs_show` | One role's record (ken jobs show). Read only. |
| `ken_jobs_check_claims` | Every term a resume states must be held in facts.md (ken jobs check-claims). resume is a path relative to the study home. Read only. |
| `ken_record` | Record one graded attempt on a concept (ken record). Writes the learner's log. hint_depth (0-4) and lookup say what the answer leaned on: pass them, or a hinted answer is credited as unaided. A taught concept goes through ken_taught. |
| `ken_taught` | Record that a concept was taught today: no credit, first cold recall tomorrow (ken taught). Writes the learner's log. |
| `ken_note` | A dated tutor note on how the learner learns, per topic or (learner) across topics (ken note). Prose, never evidence. Writes tutor.md or learner.md. |
| `ken_close` | The one-minute close of a study session (ken close): up to three things from memory in the learner's words, the fuzzy one (the next session opens on it), how much they feel they learned (1-5 or words), the ideas covered, and the tutor's counts. Writes sessions.jsonl; never evidence. |
| `ken_gap` | A miss the teaching caused, counted against the tutor, not the learner (ken gap). concept '-' when it is about the session. Writes tutor_gaps.jsonl. |
| `ken_gaps` | Tutor gaps by concept beside how many concepts were taught (ken gaps); review prints the tutor's steps instead, so not with json. Read only. |
| `ken_focus` | Pin what next points at: a topic slug, career, interest or auto (ken focus); with no target, show the current focus. Writes focus.jsonl when a target is given. |
| `ken_foundations` | The foundations notes of a topic, or one concept's; scaffold writes the concept's note from the template (ken foundations). |
| `ken_settings` | Show a topic's settings, or set intent / depth / level / knowledge / keep_studying, or clear one (ken settings). Writes topic.json when a value is given. |
| `ken_print` | Printouts (ken print): scaffold a reference sheet or a session printout prefilled from the record (subject: a second sitting the same day), or render print/*.md to HTML (pdf: also PDF; unchanged pages are skipped unless all). |
| `ken_regrade` | Correct the grade of an answer already recorded (ken regrade): a correction row; the answer's log row is never rewritten. why is required. |
| `ken_explore_new` | Record a curiosity conversation (ken explore new): a paper picked apart, a problem broken down, or open back-and-forth. Never graded: places nothing, makes nothing due. hole: a hole found in a claim (the tutor's own included); adjusted: the claim after them. Writes curiosity.jsonl. |
| `ken_explore_stuck` | The what-stuck line of a curiosity entry, in the learner's words (ken explore stuck). Never scored. Writes curiosity.jsonl. |
| `ken_explore_bridge` | Bridge a curiosity entry to a studied concept (ken explore bridge). mapping is the gate: one sentence of what the two share underneath; without it there is no bridge. distance: near (same field) or far. Refused on a pair's control concept. Writes curiosity.jsonl. |
| `ken_explore_used` | Score a bridge after offering it (ken explore used): unused, landed (the learner's answer used the mapping) or extended. The bridge is scored, never the learner. Writes curiosity.jsonl. |
| `ken_explore_list` | Every curiosity entry with its what-stuck line and bridges, the bridge score by distance, and the pairs of the n = 1 experiment (ken explore list). Read only. |
| `ken_explore_pairs` | The n = 1 experiment's outcomes (ken explore pairs): per pair, cold recall at 7 and 30 days and a transfer item, bridged vs control, with the smallest effect the pairs could detect. Read only. |
| `ken_explore_bridges` | The live bridges, for the tutor's pass over a topic before teaching (ken explore bridges): use one after the core explanation, as a question. all: faded ones too. Read only. |
