# Commands, how `next` decides, and your data

kenloop's core is study: topics, quizzes, spaced review, graded dialogues and question
ladders. Two sidecars read it: the job search (`ken jobs ...`) and exams (`ken cert ...`).
`next` reads all three and names the one thing most worth doing now, with the reason.

## Commands

"Rung" means two things below. On a topic's **scale**, a rung is one step of the numbered `## Path`
list in its syllabus, ground first: `place`, `map` and `settings` mean this one
([the on-ramp](#the-on-ramp-a-scale-a-placement-and-the-pieces-of-a-concept)). On a question's
**ladder**, a rung is one concept line the question rests on: `ask` and `ken rung` mean this one.

```
ken init                          create the data directory
ken next [career|interest] [--topic SLUG] [--all] [--json] [--candidates]   the one thing to do now, and why; a lane limits it to career
                                  (may feed facts.md; certs are always career) or interest topics
ken focus [TOPIC|career|interest|auto] [--why W]   pin what `next` points at until you pivot;
                                  alone, shows it; auto hands it back to the rules (focus.jsonl keeps every pivot)
ken doctor [--fix] [--study] [--json]      study and the sidecars (--fix adds missing .gitattributes ledger lines; --study leaves the
                                  job search out): 0 clean, 1 findings, 2 not evaluable
                                         (also an empty home or an empty facts.md), 3 drift
ken mark TOPIC CONCEPT problem|fuzzy|solid|clear [--why W]   how an idea feels: moves what comes next, never credit
ken trail [TOPIC CONCEPT --why W | --back]   the path from what started this; alone, shows it
ken board [--json]                every topic: its outlets, mastery and reviews due; once a topic has graded
                                         dialogues, their reasoning too (`reasoning 1.3/2 on 2`), which badges never show

# study
ken plan SLUG [--goal G] [--career] [--from-gap BUCKET [--top N]] [--force]
                                         a topic; no outlet = studied for its own sake;
                                         --career lets it graduate into facts.md (--from-gap implies it)
ken sync SLUG                     read new concepts from syllabus.md
ken place SLUG [--rung N --result pass|partial|miss --probe Q --answer A]
                                         find the rung of the topic's scale (## Path) you start on;
                                         no credit, its own record (placement.jsonl)
ken place SLUG --start N | --clear-start   start on rung N by choice: no placement probes
ken bank SLUG CONCEPT --q Q --a A --ref R [--why W --qtype T --d 'wrong :: misconception']
ken quiz SLUG [--interactive] [--weak] [--n N] [--concept C]
                                         a concept answered today waits until tomorrow (named; a second
                                         answer today earns no credit); --concept asks it anyway
ken record SLUG CONCEPT ok|partial|miss [--confidence L --qtype T --etype E --hint-depth N --lookup --guess --mode M --depth D]
                                         one answer, as graded; --mode predict records a guess before an
                                         explanation, never credited (the options: [Recording an answer](#recording-an-answer))
ken due [SLUG | --lane career|interest] [--json]   reviews due today, including the first cold recall of a concept taught before today
ken due SLUG --warmup [N] [--json]        the N (default 4) to open a session with: most likely forgotten first, domains mixed;
                                  what must be taught again first is listed apart
ken held [SLUG] [--json]                  did the teaching hold: the first cold answer after it, by wait, by month, and beside how
                                  much you felt you learned
ken settings SLUG [--intent understand|pass] [--depth exam|mechanism|first-principles] [--clear K] [--keep-studying on|off] [--migrate [--check]]
                                  how you study a topic; a `## Path` rung or one syllabus line overrides it
                                  (:: intent: / :: depth:); a line's :: same:KEY marks the same idea in another topic:
                                  one held set (an answer after it was seen under either topic that day is a repeat);
                                  height reads only confirmed links (`ken lens`), never a same: key alone
ken settings SLUG [--level beginner|intermediate|advanced|landscape] [--knowledge concept|practical|mixed]
                                  where a topic sits on its field's ladder (a cert: its public tier; your own
                                  topic: landscape) and what kind of knowing it is; a line overrides with `:: level:`
ken dive SLUG [CONCEPT]           go over it together, answers open (a check after is --mode learn: no credit)
ken foundations SLUG [CONCEPT [--scaffold]]   a from-the-ground-up note per concept
ken mastery SLUG [--json] | misconceptions SLUG | calibration SLUG
                                  calibration: confidence vs results, then the schedule's predicted
                                  recall vs what you recalled (all topics; a verdict from 200 reviews)
ken rebuild SLUG [--check] [--skip-damaged] [--accept-shorter] | brief SLUG
ken recall SLUG CONCEPT [--listed "a; b"] name a concept's pieces from memory, scored against the map
                                          (no credit); missed pieces show on the map and come first in next
ken map [SLUG]                            concepts as wholes and their pieces, by rung: climbed, ready, or
                                          waiting (and on what); then the frontier, what is ready to study
ken rename SLUG OLD NEW                   after renaming a concept's syllabus line: its history, links,
                                          bank section and note follow the new id (the log is not rewritten)
ken move SLUG CONCEPT TO [--domain D]     a concept and its history to another topic: rows copied there with
                                          moved_from, a moves.jsonl row here; neither log is rewritten
ken validate [SLUG]                       the syllabus, bank, links and log: exit 1 on failures, 2 if a log
                                          row is damaged

# reasoning and questions
ken close SLUG [--three T]... [--fuzzy F] [--perceived 1-5|WORDS] [--idea C]... [--minutes N --chunks N --acts N --why N --what N --woven N --digressions N]
                                  the one-minute close of a session (sessions.jsonl); `ken sessions [SLUG]` reads them back
ken profile [--scaffold|--folded]  the curated learner profile (profile.md): who, goals, background by field, how to
                                  teach you; `session` prints it, then only the learner notes written since. --folded
                                  marks every note so far as taken in (Updated today, Folded: the count)
ken notes [SLUG] [--html]         every note a topic collected (printouts, foundations, reading, dialogues);
                                  --html writes <home>/notes/index.html, which `close` also rebuilds; never evidence
ken print SLUG [--pdf] [--all] | --scaffold sheet|session [--subject S]
                                  the topic's reference sheet and session printouts (print/*.md, written by the
                                  tutor) rendered to self-contained .html, and .pdf with Chrome or Chromium on PATH;
                                  a page whose HTML is unchanged (and whose PDF exists) is left alone, --all renders all
                                  --scaffold session prefills ideas, modes, the close and the next opener from today's
                                  record; run again after `ken close` to fill what is still blank. --subject S is a
                                  second sitting the same day (session-<date>-S.md), filled from its own close
ken gap SLUG CONCEPT|- TEXT [--kind step|notation|example|order|unverified|misread|process|other] [--by tutor|learner]
                                  a miss the teaching caused, counted against the tutor (tutor_gaps.jsonl); `-` when it
                                  is about the session, --by learner when they noticed it (their words);
                                  `ken gaps [SLUG] [--json]` lists them by concept beside how many concepts were taught
ken gaps SLUG --review            the tutor's review at the close: what to re-read the session for, the gaps logged
                                  today, and the question to ask the learner; `session` shows the last three
ken link A B --why "..." [--rel contains|related|before] [--by tutor] | --retract
                                  how a concept in one topic relates to one in another (A, B: topic/concept).
                                  contains: the end with the higher `level` holds the other as its slice (the
                                  levels decide the direction; unset or equal levels refuse it). related: peers.
                                  before: you need the first to get to the second. A tutor row is a proposal
ken links [TOPIC] [--pending] [--json] | --confirm A B | --from-same [--apply]
                                  every link, confirmed and proposed; --from-same proposes links from `:: same:` keys
ken lens SLUG [--json]            each line of a topic through its CONFIRMED contains links: held here, covered
                                  from another topic, or partly covered; with each piece's predicted recall now
                                  ([Reading a lens](#reading-a-lens))
ken propose SLUG START --why "..." | --verdict agree|corrected [--chose X] [--said "..."]
                                  where the tutor proposes to start (a rung or a concept) and why; the verdict closes
                                  it. `ken proposals [SLUG]` lists them and how often the learner agreed; `session`
                                  shows the record before the tutor proposes again (proposals.jsonl; never evidence)
ken session SLUG [--brief] [--json]   start a study session: settings, scale, the ideas in play with their pyramid height
                                  and the foundations under them, one mode line for the tutor, notes, open questions,
                                  scouts, next here; names rungs with no concepts; --brief leaves the profile text out
ken session [--json]              with no topic: focus, the last close, exam dates near or past, what is due; it
                                  chooses nothing and stops, so the learner says what they want to do
ken taught SLUG CONCEPT [--note] [--overview] [--depth D]  record that a concept was taught (teach mode): no credit; its first cold recall is due tomorrow.
                                  --depth exam|mechanism|first-principles: how deep it was taught
                                  --overview marks the wide pass (the whole idea, its pieces named); `trail` and `session`
                                  name a piece gone into before its whole had one (wide, then deep)
ken note SLUG "..." | --learner "..."   a dated tutor note on how you learn (never evidence)
ken talk SLUG [CONCEPT] [--protocol]   one concept: what is known, how your reasoning went; --protocol for a graded dialogue
ken regrade SLUG CONCEPT ok|partial|miss --why "..." [--by tutor|learner --on DATE --n N --piece P]
                                         correct the grade of an answer already recorded (default: the last
                                         graded answer on CONCEPT; --on/--n pick another). The answer's log row
                                         stays as written; the correction is a row in regrades.jsonl and state
                                         replays as if it had been graded so. Taught and predicted rows carry no
                                         grade, and a dialogue is graded by its rubric: neither is regraded
ken record SLUG CONCEPT RESULT --mode dialogue --rubric chain=2,predict=1,limits=2 --grader ID
           [--before B --confidence L --after A --after-confidence L --held H --broke K --next N
            --open Q ... --claude-wrong E]      (--open "CONCEPT :: Q" names the concept it is about)
ken beliefs SLUG [CONCEPT]        what you believed before and after, where it held and broke, what is open;
                                         and each prediction beside the next answer on it
ken ask ["QUESTION"]              start a ladder; alone, every question and how far you have climbed
ken rung QID TOPIC "DOMAIN :: CONCEPT :: DESCRIPTION" | --existing CONCEPT
ken branch SLUG CONCEPT "DOMAIN :: NAME :: DESCRIPTION" --by learner|tutor|tool [--before] [--topic NEW]
           [--title T] [--predict problem|solid] [--gap G] [--source KEY]        a gap found while studying CONCEPT: a piece of it (part-of),
                                         learned before it, or a topic of its own
ken branch SLUG CONCEPT --note G | --decline G --by WHO [--source KEY]   kept as a note, or turned down
ken scout SLUG CONCEPT "LINE" --why "..." [--url U] [--before|--topic]   a predicted branch (the scouts
                                  module): dormant until CONCEPT is studied, then offered; decide it with --source scout:N
ken branch [SLUG]                 the tool's offers from the record, and how well offers are picked

# curiosity (never graded)
ken explore new "TITLE" [--kind paper|problem|open] [--source S]... [--explored X] [--question Q]...
                [--hole H]... [--adjusted A] [--file PATH] [--stuck LINE]
                                  a curiosity conversation: a paper picked apart, a problem broken down, or open
                                  back-and-forth; recorded, never graded (no score field, nothing placed or due)
ken explore stuck ID "LINE"       the what-stuck line, in your words (never scored)
ken explore bridge ID TOPIC/CONCEPT --mapping "ONE SENTENCE" --distance near|far [--by tutor|learner]
                                  a bridge from an entry into a studied concept; the mapping sentence is the gate
ken explore used BID unused|landed|extended [--where session|printout] [--note N]
                                  how a bridge did when offered: the bridge is scored, never you; landing restarts its
                                  60-day fade
ken explore pair TOPIC/A TOPIC/B  the n = 1 experiment: a coin picks which of the two may be bridged
ken explore pairs [--json]        the experiment's outcomes: bridged vs control, cold recall at 7 and 30 days and a
                                  transfer item (--qtype applied), beside the smallest effect the pairs could detect
ken explore list [--json] | bridges [TOPIC] [--all] [--json]
                                  entries, bridges, the bridge score and the pairs; the live bridges for a topic

# the job search (jobs)
ken jobs discover --board B --company ORG | --all [--keyword K] [--intake] [--exclude-senior] [--reconcile]
ken jobs intake --company C --role R [--jd FILE|-] [--force]
ken jobs score SLUG [--fit 1-5 | --fit suggested] [--years] [--gaps "a, b"]   no --fit: the suggested fit and its working;
                                         with [next] drop = true, a fit under the bar needs --years and/or --gaps, sets the
                                         role passed and records why; `jobs upskill` lists the reasons
ken jobs check SLUG [--resume P]          coverage.json (P: current directory first, then HOME); exit 1 if the resume has a
                                         disguised skill (a posting only warns), 2 if it cannot judge
ken jobs tailor SLUG                      review.md: what to state, what not to claim
ken jobs status SLUG STATE [--stage S --reason R --probed a,b]   also files the role's PDF folder (below)
ken jobs research | prep | email SLUG [--force]   research.md, prep.md, email.md in the role's folder (below)
ken jobs build SLUG [--resume P --cover P --outdir D]   LaTeX to PDF, checked: 1 page, nothing clipped; exit 1 on findings
ken jobs rank | board | show SLUG | reconcile
ken jobs upskill                          upskill.json: weighted demand by bucket
ken jobs wants [--json]                   every role against [wants]: pass / fail / unknown per filter
ken jobs digest [--dry-run] [--json]      every board once, postings bucketed by [digest] and [wants], newest first
ken jobs headings [--all]                 headings the section reader did not type, counted across postings
ken jobs org NAME                         a company's template and profile, from its postings -> orgs/NAME.json
ken jobs brief SLUG                       a Markdown bundle for writing the tailored resume and cover letter
ken jobs check-claims RESUME [--acronyms]   lexicon-pack terms only; --acronyms adds
                                         capitalised acronyms and names; held = listed under ## Held
                                         RESUME is a path or a role SLUG (the resume that role names)
                                         exit 0 clean, 1 violations, 2 not evaluable
ken jobs graduate SLUG [--emit]           a career topic's proved skills; --emit prints lines to paste under ## Held
ken jobs promote SLUG CONCEPT --why "..." [--revoke]   put one interest concept forward as a job skill: recorded
                                         (promotions.jsonl), needs a keyword-pack term, still passes the graduation gates
ken jobs gaps [--json]                    demand buckets, and which are planned

# exams (cert)
ken cert exam SLUG [--n N]                a practice exam: drawn by the exam weights in ## Path, else by domain size
ken cert exam-date SLUG [--set YYYY-MM-DD | --clear]   reviews land before it; adds or removes the cert outlet
ken cert passed SLUG [--on YYYY-MM-DD] [--emit|--clear] record a passed exam (topic complete, off next/due); prints its ## Held line
ken cert assessment SLUG [--source S --area DOMAIN[,DOMAIN]=PCT ... [--overall PCT] [--on YYYY-MM-DD]]
                                                    record (or, bare, show) a vendor practice assessment per area,
                                                    beside what the record says: agree, DISAGREE, or UNMEASURED; never credit
```

### Recording an answer

`ken record` takes the grade and what it was:

- `--depth exam|mechanism|first-principles`: how deep the question went (default: the line's, the
  rung's or the topic's depth). A depth deeper than the line's setting is kept and counts at that
  depth, but the row is marked `above_setting`, and `mastery` and the height's why say so.
- `--mode predict`: the guess before an explanation, recorded and never credited. `--before "..."`
  keeps what was guessed, and `beliefs` shows it beside the next answer.
- `--qtype recall|applied|edge|comparison|debugging|pbq` (pbq: a hands-on, scenario item).
- `--etype term-confusion|concept-conflation|wrong-scope|detail-slip|misapplication|other`.

### Reading a lens

`ken lens` reads each line of a topic through its CONFIRMED `contains` links. A line is held here;
covered from a topic that holds it (its recall at this depth or deeper; shown only, the line is
still asked here); or partly covered, when a lower slice's part is held (the rest UNMEASURED).
Height reads holders the same way, down the ladder only.

Every piece of evidence shows its last review and its predicted recall now (the scheduler's
forgetting curve): fresh is 90% or more, fading 70-90%, faded under 70% (re-check it first);
missed means the last answer was wrong (re-teach it first, whatever the curve says). The recall is
a prediction with default parameters, not a measurement (`calibration` compares it with your
answers). A topic whose record is damaged or drifted lends nothing (exit 2). Confirmed
related/before links are listed beside the line (shown only), and a key under the list says what
each word means. `mastery` and `board` show the same recall (board: faded N).

`brief SLUG` prints a Markdown bundle for whoever writes the topic's questions (you, or
your assistant): the rules (no hint in the question, one checkable answer, a Ref the learner
can open, your own questions rather than an exam's, distractors that name their
misconception, `Provenance: unverified` until checked), every concept with how many
questions it has now (thinnest first), and the exact bank format. A bank written to it
parses, but `validate` fails a question whose text or answer is still the brief's
angle-bracket placeholder (`<the one checkable answer>`); edit them and it passes. Validate
also fails a question with no answer and warns on one with no Type.

`quiz --interactive` is a complete study session with no assistant:
- it asks the question, as multiple choice when the bank has distractors;
- `?` climbs a four-step hint ladder (the step you reach is recorded);
- it asks your confidence *before* revealing the answer;
- it grades a multiple-choice pick itself, and asks you to grade free recall;
- a wrong pick records the misconception that distractor encodes.

Every answer goes through the same code path as `record`. If you prefer
to study with an AI assistant, [docs/tutor-rules.md](tutor-rules.md) is
a contract to give it, and it records the same way.

Exit codes: `0` ok · `1` findings · `2` not evaluable (or an internal error) · `3` drift · `64` usage.

### Which resumes `doctor` scans

When it runs, doctor scans the resume that each role with a posting resolves to (the role's own
`resume` field in `meta.json`, else `[profile] resume`, else `resumes/resume.md`, `.txt` or `.tex`),
once per file. It judges exactly what `jobs check-claims RESUME` judges: lexicon-pack terms, not
`--acronyms`. A resume that no role resolves to is not scanned; run `check-claims` on it yourself. A
resume that is not UTF-8 text, or states no lexicon term, makes `doctor` exit 2 for that file.

### Disguised words

A skill written with look-alike letters, overlays or hidden characters is reported as
`suspicious-characters`, and so is a word that equals a term of four or more letters once its accent
is removed: retype it without the accent. The exact rule and its limits:
[how text is read](text-reading.md#disguised-words).

### The syllabus line

`- domain :: name :: what it covers [:: key:value ...]`. Keys: `intent:`, `depth:`, `rung:DOMAIN`,
`same:KEY`, `scope:exam|depth`, `status:settled|frontier|open`, `cluster:ID`, `part-of:CONCEPT` and
`before:CONCEPT`; `before:TOPIC/CONCEPT` names a concept in another topic (a math piece learned before
a model lesson: the lesson waits on it and `session` shows it under "rests on"). Scale, rung, placement, map and branch are explained in
[the on-ramp](#the-on-ramp-a-scale-a-placement-and-the-pieces-of-a-concept).

## The pyramid: height

Every idea has a height on your pyramid, read from the record at the depth it is studied at
(the line's, rung's or topic's `depth`). It decides how the conversation goes, never what is
credited, and you cannot set it: only unaided recall raises it, and a recall that misses steps it
down one.

| height | when | the session |
|---|---|---|
| 0 new | nothing recorded | your guess first, then long explanations you interrupt; every chunk ends with one act by you |
| 1 heard | taught, guessed or answered with help; no unaided recall holding | cold recall first, then the gap; hints before answers |
| 2 held | an unaided recall is holding | you explain first; the tutor fills the gaps |
| 3 carried | two or more unaided recalls in a row, a week or more apart | you teach it; the tutor plays a novice and grills |

For a `pass` line the top is exam questions cold, not teaching. Depth: an unaided correct answer
counts for its depth and every shallower one; a miss counts against its depth and every deeper
one. A shared `:: same:` key pools nothing: height moves between topics only through a confirmed
`contains` link (`ken links --from-same` proposes links from the keys; `ken lens` shows what they lend).

## How `next` decides

**Your focus comes first.** `ken focus black-holes` makes a bare `ken next` answer inside that
topic until you pivot (`ken focus blockchain`), point it at a lane (`ken focus interest`), or
hand it back to the rules (`ken focus auto`, the default). `next career` or `next --topic X`
asks about somewhere else for one call without moving the focus. A focus on a topic that has
since been removed is reported and read as auto.

**Inside the `study` rule, your marks set the order.** `ken mark` puts what you marked a problem first,
then fuzzy, then what is unmarked, and what you marked solid last, across topics unless a focus or
`--topic` narrows it. A latest attempt that missed or was partial, on or after the day you marked an idea solid, outweighs that
mark until a later unaided success (a guessed, hinted or looked-up right answer, or a same-day repeat, does not lift it). `--mode predict` and `--mode learn` rows do not count as attempts; a graded
dialogue and a `--guess` answer do. `branch --predict problem|solid` records your guess about a new piece; `ken branch`
reads it against later marks (right on problem or fuzzy for `problem`, on solid for `solid`, and a solid mark a miss
outweighs reads as a problem).
Marks never move credit. A damaged marks file is named and ignored until it is fixed.

The rules are fixed, and the first one that fires wins (`loop.RULES`; a module may add one after a
named rule by declaring `rules()`, see [modules](modules.md)). `next --candidates` also prints up to two
other rules that fired. With `[next] intent_rank = true` (off by default), `study` puts an
`understand` idea before a `pass` one of the same kind. `next --all` prints every rule's
evaluation so you can audit the choice, and `next --json` gives the whole object (`rule` is
the rule's name). A closing role deadline outranks reviews and study. Two things
the table does not show: `deadline` and `role` suggest `jobs check SLUG` instead when the
role's coverage is missing or stale (tailor would refuse it), and `seed` prints *not
evaluable* when `upskill.json` does not exist yet; run `jobs upskill`.

| rule | when | suggests |
|---|---|---|
| `empty` | no topics and no roles | `plan` a topic; with `[sources]` targets, take roles in (exit 2) |
| `integrity` | a topic's state disagrees with its log, or fails validation | `rebuild` / `validate` |
| `deadline` | a role at or above your fit bar closes within `deadline_days` | `jobs tailor`, or `jobs status … applied` |
| `exam-date` | a topic not passed has an exam date in the past | `cert exam-date`: say you passed, move it or clear it |
| `practice` | a topic to pass (intent `pass`, or a cert) has banked questions, at least half its exam concepts studied, and no practice exam in 14 days | `cert exam` |
| `reviews` | reviews are due in any topic: an exam within 14 days first, then job demand, then the most due; due concepts missed last time are named, to be taught again before they are asked cold | `due` |
| `recheck` | a passed topic (off the schedule) has concepts whose predicted recall has faded under 70%: the one with most | `due` that topic |
| `continue` | off unless `[next] continue_last = true`: no focus or filter is set and you have studied before | `session` the topic you studied last |
| `onramp` | a fresh topic has a scale (`## Path`) and no placement; else the rung you are climbing has a concept with no foundations note, or not yet gone over | `place`, then `foundations --scaffold`, then `dive` |
| `question` | a dialogue left a question open that no later dialogue on that concept followed up; else a question with no rungs | `talk`, or `ask` |
| `graduation` | a concept in a career topic passed every graduation gate and is not yet under `## Held` | `jobs graduate --emit` |
| `role` | a live role at or above the bar is waiting | `jobs tailor` the best |
| `fresh` | a topic has banked questions for concepts never studied | `quiz --weak --interactive` |
| `study` | the study graph (`ken map`) has a concept ready and not yet climbed: a rung of a question you asked first, then a piece of a concept, then by rung; branch offers waiting are counted | `dive` when it was never taught; else `quiz --concept C --interactive`, or `talk` when it has no banked question |
| `seed` | the top unplanned demand bucket reaches `min_bucket_demand` | `plan --from-gap` |
| `score` | roles are waiting to be scored | `jobs score` the oldest |
| `fallback` | nothing is ripe | `ask "…"`; with `[sources]` targets, `jobs discover --all --intake --keyword WORD` |

## The job search

Moved to [the job search](jobs.md): what `jobs check` reads from a posting, history and
duplicates, a suggested fit, the application files, `[wants]`, the daily digest and lexicon packs.

## Reading a view as data: `--json`

A view with `--json` prints one JSON document instead of text: the same facts, the same exit code,
warnings still on stderr. Scripts and assistants should read this, not the text, whose wording may
change. Text values are as stored (a note is not cut short). A command that stops before its
view (NOT EVALUABLE, a refused flag, an internal error) still prints one document,
`{"code", "error"}`, with the reason also on stderr. Every document carries `code`, the exit code, so a document read without its exit code still says whether it can be trusted. A view
drawn from a topic's derived state carries that topic's `log` (`damaged_rows`: log rows not read,
`drift`: concepts the shown state disagrees with the log on, `unsynced`: syllabus lines
`ken sync` has not brought in yet, `code`: 2 for damage or unsynced lines, 3 for drift),
because the view is only as good as its agreement with the log. One vocabulary holds across the
views: `damaged` is always a list of what could not be read and a count of unreadable rows is
`damaged_rows`; an `argv` starts with the program name, ready to run; a concept id is `concept`;
a value that is not set is null, never an empty string. The views that take it so far:

- `next --json`: the rule that fired, its argv and reason, and every rule's evaluation (above); `code`.
- `mastery SLUG --json`: `topic`, `title`; `exam_scope` and `depth_scope` (counts of concepts;
  depth-scope ones never count toward mastery); `counts` per badge over the exam scope;
  `coverage` (only with depth-scope concepts: `answered`/`total` and per `domains`, each with
  `unmeasured`); `concepts`, in the text view's order, each with `concept`, `scope`, `badge`, `correct`,
  `attempts`, `recurring` (`note`, `times`) or null, `last_miss` or null, `breadth_untested`,
  `same_day_repeats`, `asked_deeper`, `unbanked_credit`, `recall` (`pct`, `band`) or null;
  `calibration` (`right`/`stated` per confidence), `reasoning` (`mean`, `n` per move) and
  `weakest_move`, `by_type` (`right`/`asked` per question type) and `blind_spot` (null with fewer
  than two types); `log`; `code`.
- `board --json`: `topics`, one per readable topic, each with `topic`, `outlets` (empty for a
  curiosity topic), `mastered`, `exam_scope`, `pct`, `due`, `counts` per badge, `reasoning` (`mean`,
  `n`) or null, `depth_scope`, `faded` (a count), `passed` (the date a passed topic left the schedule,
  or null), `log`; `damaged` (`topic`, `reason`) for a topic whose state or settings cannot be read;
  `modules`, the lines other modules add (curiosity), a NOT EVALUABLE one included; `code`.
- `due [SLUG] --json`: `empty_home` (true when there is no topic: then nothing else is listed and
  `code` is 2); `off_schedule` (`topic`, `passed`) for a passed topic left out of the list;
  `topics`, each with `topic`, `due` (the count), `minutes` (the estimate), `held_back` (rows past
  `--limit`), `log` and `rows`: `concept`, `due` (a date, or null when unscheduled), `days_late` (0 when
  not late, null when unscheduled), `badge`, `suspect` (`piece`, `date`: the piece answered wrong)
  or null, `reteach` (`date`, `piece` or null for a miss) or null; `limit`; `code`.
- `session --json` (no topic): `topics` (how many) and `scheduled`; `focus` or null when none; `last_close`
  (`topic`, `date`, `fuzzy` or null) or null; `exams`, each `topic`, `date`, `days` (negative once past), only
  those past or within 21 days; `due` (`topic`, `due`), the most first; `damaged` (reasons); `code`.
- `session SLUG --json`: `topic`, `title`, `lane`, `complete` (the day the exam was passed, or
  null) and `keep_studying`; `intent`, `depth` (null when not set) and `intent_differs` (concepts set otherwise, by line
  or rung); `exam_drift` (exam-scope concepts of a cert topic set to understand or mechanism depth:
  its readiness is then not measured); `focus` (`focus`, `outside`: true when this topic is not in
  it) or null when automatic; `scale` (`rungs`, `start`, `chosen`, `climbing`, `empty_rungs`) or
  null; `placement_damaged_rows` (placement rows not read); `offers_damaged` (why `branches_reached` may be short); `trail` (`topic`, `concept`) and
  `trail_damaged` (the reason, or null); `marks_damaged`; `marked_problems` (concepts you marked); `onramp` (`argv`, from the program name on, and `why`) or null; `in_play` or null: `ideas`
  (`concept`, `height`, `label`, `why`, `depth`, `rests_on`: `concept`, `height`, `label`),
  `wide_first`, `taught_today` (`concept`, `first_recall`) and `mode` (`name`, `concept`, `height`,
  `label`, `depth`, `intent`, `how`, `pull_up_first`) or null; `taught` (`count`, `last`, `date`) or
  null; `tutor_notes`; `tutor_gaps` (`damaged_rows`: unreadable lines, then the rows are not
  to be trusted; `total`; `last`: `date`, `kind`, `gap`, `by`); `proposals` (the record line) or
  null; `profile` (`updated`, `future_day`, `line_count`, `lines`: null with `--brief`) or null
  without a profile; `learner_notes` (the ones written since the profile) and `notes_in_profile`;
  `open_questions`; `branches_reached` (`source`, `gap`); `next` (`argv`, `reason`); `log`; `code`
  (2 when the log or any aid above could not be read in full: the session still shows what it has,
  and says what it lacks; 3 for drift).
- `links [TOPIC] --json`: `topic` (null for every topic); `pending` (only proposals were asked
  for); `links`, by relation then ends, each with `a`, `rel`, `b` (the ends as they resolve now),
  `written` (`a`, `b` as first written, when a rename or move has since changed them; else null),
  `confirmed`, `proposed_by` (learner or tutor), `date`, `confirmed_on` (null until a learner row
  confirms a proposal; a learner's own link is confirmed when written), `why`; `confirmed` and
  `proposed` counts; `problems` (links whose end no longer resolves: then `code` is 2); `code`.
  Not with `--from-same` or `--confirm`.
- `lens SLUG --json`: `topic`; `lines`, one per concept in the text view's order, each with
  `concept`, `name`, `depth` (the question depth), `status` (`held here`, `covered`, `partial`,
  `not held`), `band` (fresh, fading, faded, missed or UNMEASURED; null when there is nothing to
  say), `here` (`height`, `label`, `band`, `text`: the line's own record), `covered` (`from`,
  `height`, `label`, `band`, `text`: the holder whose evidence is most likely still there) or null,
  `parts_held` (`topic`, `concept`, `height`, `label`, `depth`, `band`, `text`, `passed`: lower
  slices held), `peers` (`rel`, `topic`, `concept`: related and before links, shown only) and
  `action` (`re-teach`, `re-check` or null); `counts` per status; `linked` (lines linked to another
  topic so far); `borrowed` (lines covered or partial, per band); `problems` (what could not be
  read: then `code` is 2); `code`.
- `gaps [TOPIC] --json`: `topic` (null for every topic); `taught` (concepts marked taught: the
  denominator); `damaged_rows` (ledger lines not read: then `code` is 2); `total`; `concepts`, most gaps
  first, each with `topic`, `concept` (`-` for the session as a whole) and `gaps` (`date`, `kind`,
  `gap`, `by`: tutor or learner); `kinds` (`kind`, `n`, most first); `untaught` (gaps on concepts
  not marked taught), `about_session`, `by_learner`; `code`. Not with `--review`.
- `jobs gaps --json`: `source` (the demand file read, `upskill.json`); `stale` (older than the
  roles or facts it came from: re-run `jobs upskill`); `roles` (roles analysed: the denominator;
  0 makes `code` 2 and `buckets` empty); `buckets`, most demand first, each with `name`, `demand`,
  `planned` (a career topic was seeded from it) and every one of its `items` (`term`, `demand`,
  `count` of roles, `noise`: on the ignore list; the text view shows six); `suggest` (`bucket`,
  `argv`: the plan command for the top unplanned bucket, from the program name on) or null; `code`. An absent or damaged
  `upskill.json` is an error (exit 2), not a view.
- `jobs digest --json`: `date`; `rows`, every posting in your families, each with `bucket` (apply
  first, stretch, worth a look, set aside), `reason`, `flag` (a pay or wants doubt, else empty),
  `family`, `senior`, `years` (asked, or null), `where`, `place_rank`, `pay`, `title`, `org`,
  `board`, `ext_id`, `url`, `posted`, `key` (board:org:id), `new` (not in any earlier digest),
  `tracked` and `related` (`slug`, `status`, `applied`, `reason` of the role it is, or shares a
  title with; else null); `report` with `boards`, `reached`, `errors` and `partial` (boards not
  reached or read in part: then `code` is 2), `outside` (postings outside your families),
  `years_unjudged`, `roles_damaged`, `followups` (applied roles: `slug`, `company`, `role`,
  `applied`, `days`, `listed`), `streaks` (`board`, `since`, `days` unreached in a row) and
  `streaks_damaged`; `written` (the digest file, null with `--dry-run`); `code` (2 when a board was not
  reached or read in part, or a tracked role or the streak file could not be read). The file is
  still written without `--dry-run`.
- `jobs wants --json`: `configured` (false when config.toml has no `[wants]`: then `code` is 2);
  `roles` (roles read: the denominator; 0 makes `code` 2; null when not configured); `filters`, each with `filter` and its `pass`, `fail` and
  `unknown` counts; `set_aside`, each with `slug`, `verdict` and `why`; `damaged` (role files not
  read: then `code` is 2); `code`.
- `jobs check-claims RESUME --json`: `resume` (as given); `named_by_role` (`role`, `resume`: the
  file a role slug resolved to) or null for a path; `violations` (`term`, `kind`: do-not-claim,
  equivalent, contradiction, not held, hidden, unsupported or suspicious-characters; `evidence`);
  `sheet` (`line`, `text`, `why`: a Held line that is qualified, apart from any resume term);
  `unclosed` (`what`, `line`: a comment or fence that never closes); `checked` (resume terms);
  `packs` and `acronyms` (the scope); `code` (1 on any violation or sheet contradiction).
- `doctor --json`: `items`, in the order the text prints them, each with `level` (`FINDING`,
  `NOT EVALUABLE`, `DRIFT`, `hint`, `fixed`), `kind`, `text` (the line the text view prints after the
  level) and the subject fields its kind carries (`topic`, `role`, `resume`, `line`, `path`, `term`,
  `claim`, `roles`, `lines`, `concepts`, `rows`, `problems`, `format`); `checked` (`study_only` true with `--study`; `roles`, null for a
  home without roles, and `topics`; null when there was nothing to check); `verdict` and `code`.
  The kinds: home-read-only, gitattributes-missing, gitattributes-fixed, trail-topic-gone, trail,
  career-config, role-damaged, posting, coverage, coverage-never-checked, coverage-mismatch,
  coverage-stale, posting-lost, facts, facts-wrap, resume-missing, resume-unreadable, resume-claim, facts-qualified,
  facts-struck, facts-hidden-qualifier, facts-hidden-item, facts-unclosed, topic, log-damaged, unsynced,
  history-unread, drift, log-shorter, questions, upskill, newer-value, newer-format,
  format-unreadable, empty-home, and
  `module:NAME` for a module's own check.

## When a command cannot look (exit 2)

Exit 2 is NOT EVALUABLE: the command says what it could not look at and why, and never prints a
clean 0 or an empty result in its place. Any command that cannot look exits 2 with the cause;
common cases:

**Everywhere**

| Command | Exits 2 when |
|---|---|
| every command | missing home (no `config.toml` and no directory; run `init`) |
| any reader of a ledger | a row dated more than a day after today (the clock was wrong when it was written, or the row was written by hand): it is damage, named with its line, and never read as evidence; fix the date or the clock. A row dated tomorrow is read as clock skew between two machines, not damage, but earns nothing until its day. `KENLOOP_TODAY` that is not YYYY-MM-DD is a usage error (64) everywhere, and a home that is a file is too |
| `doctor` | a read-only home (nothing could be recorded); nothing to check (no role with a posting and no topic), `facts.md` missing, empty or without `## Held`, a damaged role file or topic log, a role with a posting and no resume, a posting or resume that is not UTF-8 text, a resume that states no lexicon term |
| `next` | no topics and no roles (`empty`); an unreadable facts sheet (`graduation`) or `asks.jsonl` (`question`) is printed as not evaluable and exits 2 |
| `jobs intake --jd FILE` (or `-`), `quiz --interactive` | the posting or the typed input is not UTF-8 (named with the byte and offset); the posting is empty ("empty posting", nothing taken in) |

**Study**

| Command | Exits 2 when |
|---|---|
| `plan --from-gap` | no `upskill.json` yet |
| `validate` | no topic in the home (`validate SLUG` prints its own counts); a damaged log row |
| `due` | no topic in the home (`due SLUG` prints `SLUG: N due`); a damaged log row |
| `calibration` | no confidence-rated, unaided attempts yet |
| `quiz`, `talk`, `dive`, `mastery`, `foundations` | the topic has no concepts yet (`sync` reads them from `syllabus.md`) |
| `ask`, `rung` | a line of `asks.jsonl` cannot be read (`ask` then lists what it can and numbers no new question); `validate` and `doctor` report it too |
| `board` | a topic's state or settings are damaged (named; the rest is listed); a damaged log row in any topic |
| `cert exam` | the topic has no exam-scope concepts (there is no exam to sit) |
| `beliefs`, `talk`, `dive`, `mastery` | a damaged log row: they print what they can and say so |
| `cert exam-date` | an exam date is set but the topic has no exam-scope concepts |
| `quiz`, `calibration`, `misconceptions`, `sync`, `plan` (existing topic), `cert exam-date` | a damaged log row: they print what they can and say how many rows were skipped |
| `record` | a damaged log row: nothing is recorded, since a row added now would be replayed against a record that cannot be read in full |

**The job search**

| Command | Exits 2 when |
|---|---|
| `jobs check`, `jobs check-claims` | `facts.md` missing, empty or without `## Held`; the resume missing, not UTF-8 text or not a regular file (`check-claims /etc`); a per-role or `[profile]` resume pointer to a file that is not there; no terms in the posting (`check`) or in the resume (both: `check` writes no `coverage.json` for a resume that states no lexicon term or acronym) |
| `jobs tailor` | the role has no coverage report (without `coverage.json`), or the report is stale (the posting, resume, facts, config or a lexicon changed since): run `jobs check` first |
| `jobs show`, `check`, `tailor`, `score`, `status`, `rank`, `upskill` | a damaged role `meta.json`: invalid JSON, JSON that is not an object (`null`, a list), a missing `company`, `role` or `status`, or a field of the wrong type or value (`fit_score` not a number, `status` not one of the statuses); the file and the field are named |
| `jobs build` | tectonic, pdfinfo or pdftotext missing (the message says which and where to get it) |
| `jobs status` | the role's PDF folder would move onto a folder that already exists |
| `jobs upskill` | no role has a coverage report: it prints `0 bucket(s) from 0 role(s)` with the cause and writes no `upskill.json` |
| `jobs gaps` | `upskill.json` absent (prints `0 role(s) analysed`), damaged or not schema-2, or it analysed 0 roles (with roles analysed it prints `N demand bucket(s) from M role(s)` and exits 0) |
| `jobs graduate`, `rebuild` | a damaged log row (they refuse; `rebuild --skip-damaged` is the explicit override) |
| `jobs discover` | no `[sources]` targets with `--all`; a board is unreachable or returned no postings at all; a damaged role file or a role directory without `meta.json` (named; the rest is still done); a posting that could not be taken in (named) |
| `jobs reconcile` | no `[sources]` targets; a board is unreachable or returned no postings at all; a damaged role file or a role directory without `meta.json` (named, not checked; the rest is still checked) |
| `jobs rank`, `jobs board` | a damaged role file or a role directory without `meta.json`, or no roles tracked at all (an empty job search is not a clean one; `jobs board --status` with roles but none in that status still lists `0 role(s)`, exit 0) |

The views (`due`, `quiz`, `mastery`, `board`, `beliefs`, `calibration`, ...) print from the derived
`concepts.json`, so each ends with an integrity check against the log: after its normal output
it exits 2 on a damaged log row, and 3 when what it showed has drifted from the log (the
concepts are named; `rebuild SLUG` replays the log and clears it).

Rows are only ever appended to a log, so `concepts.json` keeps the most readable rows its log has
held. When the log holds fewer, rows were removed by hand, and `doctor` reports drift until
`rebuild SLUG --accept-shorter` records the log as it is now. To correct an answer, use `regrade`.

A file that is not UTF-8 (a posting, syllabus, question bank, resume) is named with its path and
the offending byte. A log row that is not UTF-8 is a damaged row, counted and named by line.
`--resume P` (`jobs check`) and the positional `RESUME` of `jobs check-claims` are tried relative to the current
directory first, then relative to HOME; a `RESUME` that is no file but a role slug reads the
resume the role names (its `resume` field, else the one `jobs check` last measured), as `jobs build` does,
and prints which file; a directory or device is refused alike ("not a regular file", exit 2); `jobs check` stores the resume as an absolute path (or relative to
HOME when it is inside it), so its coverage stays fresh whatever directory you run from.
`jobs discover --exclude-senior` prints how many postings it left out, and a posting with no title is
named and skipped.

`record` refuses to append to a damaged log (exit 2, the line named, nothing written): a row added to a
record nobody can read in full could not be checked. A keyword that
matches nothing on a board that did list postings is a result (exit 0), printed with its denominator.

### Arguments ken refuses (exit 64)

Dates are written exactly `YYYY-MM-DD`; `--n`, `--limit` and `--top` take a whole number of 1 or
more; `jobs board --status` takes one of the role statuses; `--min-fit` a number from 0 to 5;
`intake` a non-empty `--company` and `--role`; `discover` and `reconcile` a known `--board`, and
`reconcile --board` needs `--company`; a `plan` slug is 1 to 64 characters of `a-z`, `0-9` and `-`.
Anything else exits 64.

## Your data

Everything lives in one directory you own:
- `--home DIR`, else `$KENLOOP_HOME`, else `$XDG_DATA_HOME/kenloop`, else `~/.local/share/kenloop`.

Nothing is written inside the package.

- **One command at a time per home.** Each command holds an advisory lock on the home directory while it
  runs, so the CLI and `ken-mcp` never interleave a read and a write. A second command waits up to
  `KENLOOP_LOCK_WAIT` seconds (default 60), then exits 2. Windows has no such lock: commands there are
  not serialised.
- **`.ken-format`** records the data format the home was last used with. A ken that finds a newer format
  warns you to upgrade it.
- **A value from a newer ken** (a question type, mode or depth this version does not know) is read with a
  warning, earns no credit, and never makes the log unreadable; `doctor` lists it. Upgrade to count it.

```
config.toml      settings for the sidecars: keyword packs, equivalences, demand buckets, fit bar, job-board targets
facts.md         what you hold: only skills under `## Held` count. `init` writes the template once; no command after that modifies it.
resumes/         resume.md (or .txt, .tex)
roles/<slug>/    meta.json, jd.txt, scorecard.md, coverage.json, review.md
pdf/             sent/ ready/ old/<slug>: built PDFs, by whether the employer has them (`[build] pdf_root`)
topics/<slug>/   topic.json (title, goal, origin, outlets, deadline, complete, intent, depth, start; the old
                 names exam_date and passed are still read, and renamed only by `settings SLUG --migrate`), syllabus.md, questions.md,
                 log.jsonl (the record: every answer and dialogue; each row carries the question's depth and
                 whether it was asked because it was due), concepts.json (derived),
                 dialogues/ (transcripts; .graded/ keeps each as it was graded), foundations/ (notes),
                 placement.jsonl (where you start on the scale; no credit), recall.jsonl (pieces
                 recalled), marks.jsonl (how ideas feel to you; never evidence), assessments.jsonl (outside practice
                 assessments per area, a second rater; never evidence), renames.jsonl (concept renames), regrades.jsonl (corrections to a graded answer; the answer's row is never rewritten), moves.jsonl (concepts moved to another topic), promotions.jsonl (interest concepts
                 promoted to job skills), tutor.md (tutor notes on this topic; never evidence)
asks.jsonl       your questions and their rungs (append-only, like a topic's log)
branches.jsonl   every gap found mid-study, who raised it and what became of it (append-only)
scouts.jsonl     scouted (predicted) branches, decided through branches.jsonl (append-only)
curiosity.jsonl  curiosity conversations (never graded), what-stuck lines, bridges into studied concepts, how each
                 bridge did, and the experiment's pairs (append-only)
tutor_gaps.jsonl misses the teaching caused, counted against the tutor, never the learner (never evidence)
links.jsonl      how concepts in different topics relate: contains / related / before; tutor rows are proposals until confirmed
proposals.jsonl  where the tutor proposed to start, its evidence and the learner's verdict (never evidence)
sessions.jsonl   the session journal: each closed session's three things, fuzzy one, felt (1-5 or words) and counts (never evidence)
focus.jsonl      where `next` points: every pivot, its day and why; the last row wins (append-only)
trail.jsonl      the path from what started a study thread: each step down and back (append-only; two
                 machines going down and back at once merge in file order, so `back` may then pop the other's step)
learner.md       tutor notes on how you learn, across topics (`ken note --learner`; never evidence)
profile.md       the curated learner profile the tutor reads first, rewritten from those notes (`ken profile`; never evidence)
lexicons/        your own keyword packs (the package ships web, security, data)
upskill.json     weighted demand (derived)
upskill.md       the same plan as readable text, written by `jobs upskill` (derived)
```

Job boards: the public posting APIs of Greenhouse, Lever, Ashby and Workday; iCIMS, which has no
posting API, through its career site's own search page (HTML, one paced request per page); and
`fixture` (a local JSON file). Requests are sequential and rate-limited per
host, and a fetch error is reported as an error, never as an empty board.


## For an assistant: `ken-mcp`

`ken-mcp` is a stdio MCP server over a fixed set of `ken` verbs. What it runs, what it refuses and
every tool: [ken-mcp](mcp.md).

## What it does not do

- It does not write your resume or cover letter, and after `init` has written the `facts.md` template no command modifies it.
- It does not scrape sites other than the boards above (iCIMS's own search page is the one HTML source).
- It has no LLM inside. The question bank and the dialogue are yours, or your assistant's
  under the [tutor rules](tutor-rules.md) and the [dialogue rules](dialogue-rules.md); the
  tool keeps the record and checks it.
- It does not write resume content. `ken jobs build` compiles the LaTeX resume and letter you wrote into
  checked PDFs; `ken print <topic> --pdf` renders study printouts. Keep your resume in the tool you like; `check`
  reads Markdown and text, and LaTeX best-effort (with a warning; see the limits in
  [trust rules](trust-rules.md#known-limits)).

## The on-ramp: a scale, a placement, and the pieces of a concept

A dialogue that picks apart what you know is the right first step only when you have footing.
In a field you have barely heard of, it tests reasoning you never had the chance to build. So a
new topic starts with a **scale**: its domains listed under `## Path` as rungs, ground first,
each leaning only on the rungs below it.

```
## Path

0. **ground** — bugs, crashes and fuzzing
1. **code** — how source becomes machine code
2. **basics** — what a proof is
```

`ken place SLUG` then finds the rung you start on. Your assistant asks one open question per
rung, starting on the rung you think you stand on. A scale is ordered, so each answer narrows
where you could start: a pass rules out the rungs below it, a miss the ones above. `place` then
names the rung whose answer halves what is left (so five rungs take about three questions), a
partial gets one more question, and a rung carried above a missed one is named as a
contradiction rather than averaged. Until study starts, `next` asks that question; you can stop
at any point and start on the working guess. Each answer is recorded verbatim with
`--rung N --result R --probe Q --answer A`. Placement earns no credit, because a handful of
questions says little about what you will remember; it lives in `placement.jsonl`, apart from the
log. A rung is carried when its latest answer passed, and not carried after a miss or two
partials in a row. ("Carried" here is a rung's placement; height 3, also called carried, needs
unaided recalls a week apart.) You start on the lowest rung not carried.

What follows depends on the rung:

| where the concept sits | what `talk` and `next` say |
|---|---|
| below your start | nothing: talk, and expect to be pushed |
| on your start, not yet studied | read the foundations note (`foundations --scaffold` writes one), then `dive`, then talk |
| above your start | taught first; not graded yet |

A topic studied before it had a scale is never nagged to place; placement is optional there.

**Branching.** A gap found mid-study is usually a piece of the thing you are studying, not a
tangent. `ken branch SLUG CONCEPT "DOMAIN :: NAME :: DESC"` adds it as a concept marked
`part-of:CONCEPT`, on the same rung or one below. `--before` marks something learned before the
concept instead. `--topic NEW` makes it a topic of its own, seeded with that concept, whose
`origin` names where it grew from. The rule of thumb: a gap of one to three concepts with no goal
of its own is a piece; one with its own goal, or more than about five concepts, is a topic; one
you could step past is a note (`--next` on the record). Pieces nest at most two deep. Below
that, a gap is a topic or a note, so a decomposition cannot run away. `talk` on a concept whose
pieces you have not climbed says to climb them first, and names what is marked to come before it.
The links are recorded now so that credit can later flow between a concept and its pieces; today,
none does. `validate` fails a link that cannot be followed: a concept linked to itself, a link to a
concept the syllabus does not have, and a cycle (a piece comes before its whole, so a loop is an
order no one can follow).

**The map.** `ken map` reads the topic as one graph: a concept's pieces (`part-of`), what is marked
to come before it (`before`), the rungs below it on any question ladder, and, with a scale, your
starting rung. A concept is climbed at good or mastered; one that is not is ready when every piece,
everything before it and every lower ladder rung is climbed and it is not above your start
untaught. Otherwise it waits, and the map says on what. The frontier is everything ready and not yet
climbed. The map writes nothing and moves no credit: structure decides what you are asked next,
only your answers decide what you hold.

**Recall the pieces.** `ken recall SLUG CONCEPT` asks you to name what a concept is made of, from
memory; `--listed "first; second"` scores your list against its pieces on the map (by name or id,
case and punctuation ignored): recalled, missed, and anything not on the map yet, offered as a
branch. It is practice, not a test: no credit, no schedule change, its own record
(`recall.jsonl`). A piece missed in your latest recall of its whole is marked on the map, and
`next` takes it first among pieces. Why recall and not a drawn map: listing from memory beat
building a concept map, even on a concept-map test (Karpicke & Blunt, Science 2011).

**Renaming a concept.** A concept's id is its syllabus line's `domain:name`, and the log records
history by id, so editing the line alone would leave the old id holding the history (`validate`
warns about it). Rename the line, then `ken rename SLUG OLD NEW`: a row in `renames.jsonl` maps the
old id, replay reads the history under the new one, and the links in `syllabus.md`, the bank's
`## <id>` heading and the foundations note follow. It refuses when the new id already has a
history of its own: two histories are not merged.

**Weighing a practice exam.** `:: weight:N` on a `## Path` rung is its share of the real exam, a whole
number (percent reads best; only the ratio counts). Once one rung has a weight, `ken cert exam` draws by
weight and leaves out rungs without one, naming how many concepts that was.

**Moving a concept to another topic.** When a concept belongs elsewhere (a cert topic's depth
on-ramps given a topic of their own), `ken move SLUG CONCEPT TO [--domain D]` copies its log rows
onto the end of TO's log under the new id, each carrying `moved_from`, and appends a `moves.jsonl`
row here, so replay here skips them and readers across topics (branches, the trail, questions)
follow it. Neither log is rewritten. The line goes over without its `scope:` and `rung:` (both
relative to this topic) and without links to concepts left behind; links here that named it are
dropped and listed. Its bank section and foundations note move; transcripts are copied, so this
topic's old rows still point at their evidence. Create TO first (`ken plan TO`).

The tutor skill that runs this with you, offering branches as it goes, is
[skills/ken-tutor](../skills/ken-tutor/SKILL.md).

**Who raises a branch, and how well the offers are picked.** A gap can be raised three ways: by
you, by your assistant in a dialogue, or by the tool from the record. `ken branch SLUG` lists the
tool's offers: a dialogue's `--broke` or `--next` that names nothing on the syllabus, a dialogue
taught at hint depth 3 or more, an open question with no concept to land on, a partial whose
`--piece` names nothing on the syllabus, the same `--etype` open twice or more on one concept, and a
placement miss. A single cold miss is not an offer: it is re-taught first. Each offer has a key;
decide it with `--by tool --source KEY`, and it is not offered again. A second dialogue (or piece)
on the same concept the same day gets its own key (`...#2`), so deciding one leaves the other open;
an error-type offer (`etype:CONCEPT:TYPE`) is one per concept and type, ever. If the topic's log or
placement record has a line that cannot be read, `ken branch SLUG` says NOT EVALUABLE and exits 2
instead of reporting no offers, and `next` counts the offers as "at least N".

Every decision, including a note and a declined offer, is one row of `branches.jsonl` in the
home, and `--by` is required, because the ratios are read from it. `ken branch` prints them with
their counts: how many offers were taken (low: too many offers), how many kept branches you raised
before anyone offered (high: the offers are missing gaps), and how many branches built as a piece,
a before or a topic were studied since. With no offers yet it says so rather than print a rate. A
line of the record that cannot be read stops any append and makes `branch` exit 2.

