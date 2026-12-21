# Changelog

## 0.3.0 (2026-12-21)

**Upgrading from 0.2.0:** no rebuild is needed. Run `ken doctor --fix` once if your home is a git repo: it adds the
merge line for the new `curiosity.jsonl`. If a script reads ken's exit codes, see "Exit codes" below: some views that
exited 0 on a damaged record now exit 2.

### New

- **Curiosity mode, `ken explore`.** Some sessions are not study: a paper picked apart, a problem broken down, an open
  conversation. They are recorded and never graded: an entry has no score, places nothing and makes nothing due. It
  keeps what was explored, the questions raised, the holes found in a claim (the tutor's own included) and one line in
  your words of what stuck. The `ken-explore` skill runs the conversation.
- **Bridges from curiosity into study.** A bridge links an entry to a concept you study, so the tutor can use your own
  conversation as the example. It needs one sentence saying what the two share underneath, it is scored instead of you
  (unused, landed, extended), and it fades after 60 days unless it lands.
- **An experiment on yourself, `ken explore pair` and `pairs`.** A coin picks which of two concepts may be bridged; the
  other is the control. `pairs` compares cold recall at 7 and 30 days and a transfer question, beside the smallest effect
  that many pairs could detect with a paired t-test, and gives no verdict below it.
- **`ken session` with no topic** says where things stand (focus, last close, an exam date near or past, what is due) and
  stops. The tutor now asks what you want to do before it picks a topic, a mode or a recall.
- **Practice exams follow the real exam.** Put `:: weight:N` on a `## Path` rung and `ken cert exam` draws by those
  shares; it names the share of the exam it could not cover. `ken next` offers a practice exam once a topic you mean to
  pass is half studied, then every two weeks, and asks about an exam date that has passed.
- **`ken due SLUG --warmup`** picks the few recalls that open a session, most likely forgotten first, and lists apart what
  must be taught again before it is asked.
- **`ken held`** answers whether the teaching held: each taught concept's first cold answer, by how long it waited and by
  month, beside how much you felt you learned.
- **`ken calibration` checks the schedule too:** the recall it predicted at each review against what you recalled, across
  all topics, with no verdict before 200 reviews.
- **`--json` on the views** scripts and assistants read: `board`, `due`, `session`, `mastery`, `held`, `gaps`, `lens`,
  `links`, `doctor`, `jobs digest`, `jobs wants`, `jobs gaps` and `jobs check-claims`, as `next` had. Each document carries
  `code`; a view that cannot run prints `{"code", "error"}`. docs/commands.md lists every field and a test holds the list.
- **`ken doctor --study`** leaves the job search out, so the exit code speaks for the study record alone.
- **`ken jobs check-claims` takes a role slug**, and the digest puts a board missed several days running at the top.
- **ken-mcp** gains seven `ken_explore_*` tools, `json` on eight views, `before` on `ken_record`, `warmup` on `ken_due`
  and `study` on `ken_doctor`; `ken_session` works with no topic. Every argument now has a description.

### Record fixes

- **Lines added to `syllabus.md` and not yet synced are said.** `due` read 0 due, `doctor` CLEAN and `board` 0% as if they
  did not exist; the views now exit 2 and name `ken sync`.
- **A verdict on you waits for evidence.** `calibration` said OVERCONFIDENT or UNDERCONFIDENT from five answers, and
  `mastery` named a blind spot from a handful. Both now need the 95% range to rule out chance.
- **`ken close` no longer doubles a session** when it refuses the `--fuzzy` line: it checks before it writes.
- **A second sitting's printout** takes its own close, not the morning's.
- **A job's coverage report survives a moved home.** Copying or moving the home, or reading it with another install, marked
  every report stale. Reports already written stay fresh where they are.
- **`jobs upskill` with no facts.md** counted every wanted skill as one you lack; it is now NOT EVALUABLE.
- **`ken rename`** no longer warns of a drift it is about to repair.

### Exit codes

- **Damage is said on every study view.** With `scouts.jsonl` damaged, `branch`, `session`, `next` and `talk` changed what
  they offered and said nothing; all four now name it, and `branch` and `session` exit 2. `session` exited 0 on a damaged or
  emptied log; `ask` called a concept gone when the file saying where it moved could not be read; `jobs org` skipped a
  damaged role in silence; `jobs digest` exited 0 with a board read in part. Each now exits 2 and says why. A test damages
  every ledger in turn and runs the study views.
- **`doctor` reports more:** unsynced lines, a past exam date, an unreadable `.ken-format`, a damaged `upskill.json`, a
  checked role whose posting is gone, and one row number given out by two machines before a merge.
- **Text that could drive a terminal or hide from you is refused.** A command-line value holding a control, a bidirectional
  or an invisible character, or a line break (some options already refused those), exits 64. Text already stored or fetched
  from a posting is shown with them replaced. Before, a stored value could print as if ken had said it.

### Docs and tests

- The reference is split by reader: `docs/jobs.md`, `docs/mcp.md` and `docs/text-reading.md` came out of `commands.md` and
  `trust-rules.md`; the old headings point there. SECURITY.md lists every request and program ken runs.
- CI replays the homes that released versions wrote, checks every command and flag the docs and skills name against the
  parser, and lints with ruff. `sh tests/parallel.sh` runs the suite in four parts.

## 0.2.0 (2026-12-05)

**Upgrading from 0.1.2:** run `ken rebuild <topic>` once for each topic, then `ken doctor`. Stored
schedules gain the last review date and the log's row count, and a few scheduling rules changed, so
until the rebuild `doctor` may read a topic as drifted. Nothing in the log is rewritten. A home used by
this version is stamped (`.ken-format`); an older ken reading it says to upgrade.

- **Comments, tests and this changelog say why, not where a fix was found.** Internal tracker ids,
  review-ledger row numbers and dated audit tags are gone from the code, tests and docs, and
  `tests/test_public_copy.py` fails if one comes back (with a negative control for each pattern). Two
  test files took behaviour names: `test_found_in_real_use.py`, `test_credit_and_ledger_fixes.py`.
- **Four rough edges found in use.**
  - A concept whose line was removed from `syllabus.md` no longer lends height through its links.
    Its history stays in the log, and `links` names the link as a problem.
  - A second `close` on the same day with nothing new in it (no `--three`, `--idea`, `--fuzzy`,
    `--perceived` or count) is refused. It used to write a second empty journal row.
  - `doctor` reports drift when a topic's log holds fewer rows than it once did, which means rows were
    removed by hand. `rebuild SLUG --accept-shorter` records the shorter log on purpose.
  - With an exam date set, a concept whose predicted recall on the exam day is still at least 90% is
    no longer pulled in to review every few days. Only concepts that would fade before the exam are.
    Upgrade note: a schedule stored under the old rule reads as drift in `doctor`; `ken rebuild SLUG`
    re-derives it.

- **Fixes from the independent review of the version-skew and view changes**.
  - A row written by a newer ken keeps its place when regrades are matched. A regrade names "the n-th
    answer that day", and dropping the newer row had moved a regrade onto the next answer.
  - `move` refuses a concept that has rows from a newer ken. It used to copy only the rows it could
    read and hide the rest behind moves.jsonl. It also refuses when either topic's marks ledger is
    damaged, so a mark is never lost.
  - A newer-value finding names its topic (`net/log.jsonl line 2`), each topic's rows are listed, and
    doctor lists them after every module has read its data. A newer `.ken-format` is a doctor FINDING. A
    stamp this ken cannot read is never overwritten.
  - `cert assessment` says how many rows from a newer ken it left out of the record.
- **Guards that hold the line**. Every `ken ...` command a skill or contract writes is now
  parsed with the real parser, positionals included. The convention: `<x>` is a placeholder, `[...]` is
  optional, `a|b` means one of them, and a bare verb in prose is a name, not a command. It found
  `--rung N` in ken-place, now `<N>`. The test that only learn.history and integrity read a log raw now
  names the integrity functions (move, problems, validate) instead of the whole file. `comment_safe`
  moved to core/home: certs had imported graduation's private helper.
- **Home-wide and side ledgers follow renames and moves; doctor always finishes**.
  - Tutor gaps are read under where the concept lives now. A gap on a concept moved to another topic
    used to stay behind and count as a gap on an untaught concept.
  - A promotion follows a rename of its concept. A promotion is a decision about one interest topic,
    so a concept moved elsewhere leaves its promotion behind; promote it again there.
  - `move` takes the concept's current mark (problem, fuzzy, solid) to the new topic. The old topic no
    longer reads it under an id that is gone.
  - A strict ledger that cannot be read (focus.jsonl, for one) is reported by `doctor` as NOT EVALUABLE
    with its module named, and the remaining checks still run. Before, doctor stopped part-way.
  - `jobs ... --jd ~/posting.txt` expands `~`, as every other path does.
- **Views agree on what is due, studied and right; damaged lines are named**.
  - One rule for "is it due" (`learn.due_now`): `due`, quiz order and `next` all count a taught
    concept on its first cold-recall day. Quiz used to rank it with the never-studied ones, and
    `next`'s fresh rule counted a taught concept as never studied (`learn.studied`).
  - The study graph no longer says "taught first" for a concept above your start that was taught
    without a foundations note. `mastery` names a bank heading with no question as unbanked.
  - A failed answer that outweighs a solid mark is lifted only by a real success. A guess, a hint
    or lookup, or a same-day repeat no longer lifts it; a dialogue still does, because a dialogue is
    never a repeat. The log is read by day, as replay reads it.
  - `cert assessment`'s record column counts answers as an exam would take them: fresh, unhinted,
    not a read-through. A right guess counts as right. Same-day repeats used to raise the record's
    percent.
  - `note` refuses a line break: one could forge a dated section in learner.md. `note`, `profile` and
    `session` read profile.md and the notes files as strict UTF-8 and name the file. A decode error
    elsewhere now says it was a read, not a write. `taught --help` no longer says "no schedule".
  - `sessions` names a damaged sessions.jsonl line and exits NOT EVALUABLE, where it used to leave the
    line out of its totals without saying so. The session scaffold warns when damaged log or journal
    lines were left out. An existing print .html that is not UTF-8 is rewritten, not a crash.
- **A home survives a version gap and a broken job-search setting**.
  - A malformed career section in config.toml ([wants], [digest], [ats], ...) used to stop every
    command, `ken due` and `ken record` included. Now only `ken jobs` stops. Study verbs run and warn,
    `next` turns the job-search rules off and says why, and `doctor` reports NOT EVALUABLE for the job
    search. A config.toml that is not valid TOML still stops everything.
  - A study-log row holding a value this ken does not know, in plain-word shape (a newer question type,
    mode, error type, confidence or depth), is kept on disk. It is warned about, earns no credit, and
    `doctor` reports it as a FINDING. Before, it counted as damage, and the strict log then refused
    every read and write: an older ken locked a home the moment a newer one wrote `pbq`. `result` stays
    strict, because every credit rule reads it. A value that is not a plain word is still damage. Kens
    from before this release still lock on such a row, so upgrade every ken that reads the home.
  - `.ken-format` records the home's data format (1). A newer format warns "upgrade ken". The file is
    machine-owned and written once, so config.toml is never rewritten. Bump `FORMAT` (core/home.py)
    whenever a ken starts writing something an older one would misread.
- **Doctor and validate say less, and only what is true**. Roles with stale coverage
  are one finding (count, first five, the verb), not a line each; the LaTeX-is-heuristic warning is
  said once per command, not once per resume. A concept name that appears only as the start of a
  longer capitalised name ("Singularity" in "Singularity Control") no longer reads as that concept
  in `## Held`. `pbq` (a performance-based item) is a question type: validate and record accept it,
  and it resolves a misapplication like `applied`. ken-climb's close names the topic in `ken print
  <topic> --pdf`.

- **Career security hardening**. Every board fetch is https only, and every redirect
  is checked again: it must stay on the same host, carry no credentials, and resolve only to public
  addresses (a board's 302 to `http://localhost/...` was followed and read). A Workday `externalPath`
  that could leave the board's site (`//host`, `..`, encoded slashes) is neither fetched nor linked.
  `\input`/`\include` inline only files inside the resume's own folder. In the digest and the
  application drafts, text from a board or posting is escaped in table cells, a link is made only for
  an http(s) URL, and quoted posting text is marked as the employer's: data, never instructions.
  After an independent review: the Workday path check is linear (the first form could hang a fetch
  on a long path) and reads decoded dot segments and encoded slashes; an address that is not global
  (carrier-grade NAT and tailnets, NAT64, IPv4-mapped loopback) is refused; a link whose URL holds
  `|`, brackets, backticks or similar is plain text; the digest's tracked list and the drafts'
  company, role and job id are escaped. Known gap: the address is checked when the name is resolved,
  not on the connection (a board host whose DNS you do not control could rebind between the two), and
  an `HTTPS_PROXY` in the environment is used as is.

- **A depth asserted deeper than the line's setting is kept, and marked**.
  `record --depth first-principles` on a line set to `depth:exam` still counts at the depth given, but
  the row carries `above_setting` (the line's setting), height's reason says the answer was asked
  deeper than the line is set to, and mastery shows how many such answers a concept has. A line with
  no depth setting is never marked.

- **Career correctness**. Demand: an edit to a lexicon (home packs, the user lexicon)
  makes upskill.json stale; a term a role asked only through its interview probe counts that role (it
  printed "0 role(s)"); a bucket's `[STALE?]` notice is added once. Wants: a range starting at 0 is
  implausible; "Berlin, DE", "Bengaluru, IN", "Tel Aviv, IL" and "Remote (DE)" are no longer read as
  Delaware, Indiana, Illinois (a known city of that country, or the code alone for DE/IN/IL; a ZIP code
  settles it). Jobs: a role slug is at most 100 characters including the posting-id suffix (a long
  title could not be taken in); the posting text is stripped once; the fit label and the drop decision
  read the same rounded fit. ATS: an equivalent never covers through a `do_not_claim` anchor or term,
  and matches the anchor under any spelling; or-lists merge transitively; a pack's `acronym_noise` must
  be a list of strings. Sources: impossible dates and huge epochs are no date; iCIMS reads `</A>` and
  keeps other query parameters. Digest: `near` matches whole words; `[profile] years` must be a finite
  number of 0 or more; a `seen.json` that is not an object is NOT EVALUABLE; the hint names `jobs board`.
  Facts: held-wrap detection reads setext headings and rules as `_analyse` does; dead `QUALIFIER_RE`,
  `_JOIN`, `qualified_in_held` and two duplicated lookalike pairs removed. Build: each tool run has a
  300 s timeout and reads UTF-8 with replacement; a PDF its tools could not read is reported NOT
  checked (it read as fine); `--cover` must be a .tex file.

- **Printouts**: a PDF counts as current only when it is newer than its page, so a
  render that failed is tried again instead of being called unchanged; the failure keeps the browser's
  last error line and says the old PDF is out of date. A page saved with Windows line ends renders the
  same; an HTML comment inside inline code is shown, not dropped; a `//host` link is printed as text.

- **Ledgers survive a hand edit, a crash and a second writer**. An append to a file
  whose last line has no newline adds one first (the row joined the line before it and both were lost),
  and is flushed to disk before concepts.json is written. One command runs at a time per study home: an
  advisory lock on the home directory, held for the whole command, so the CLI and ken-mcp can no longer
  each write a concepts.json missing the other's row (two real processes recording at once drifted 7 of
  8 concepts). A second command waits up to `KENLOOP_LOCK_WAIT` seconds (default 60), then refuses with
  NOT EVALUABLE. Not on Windows (no flock). `move` into a syllabus headed `## concepts` works.
- **One day of grace for a row from tomorrow**: two machines appending to one home with skewed clocks
  wrote rows that read as damage. A row dated tomorrow is now read, but earns nothing until its day; the
  day it arrives, `ken rebuild TOPIC` takes it in (until then the topic reads as drifted). Two days
  ahead is still damage, and nothing written now may be dated after today.

- **One way to read a topic's history**. `learn.history()` is the log as every
  reader should see it: regrades applied, each row under its concept's current id (renames followed;
  `logged_as` keeps the id it was written under), and rows of a concept moved away left out. Suspects,
  interference and graduation, beliefs and open questions, branch offers, marks, quiz, height and the
  printout read it, so a renamed concept reads exactly as one written under its new name (suspects,
  offers and beliefs read the old id). `recall.jsonl`, `scouts.jsonl` and `branches.jsonl` read under
  where each concept lives now; a branch decision's `source` is never rewritten, so a decided offer
  stays decided after a rename. Only the integrity verbs (rename, move, doctor) read the log raw, and a
  test holds that line.

- **A batch of small correctness fixes**. `next --topic X` is no longer taken over by
  a faded passed cert elsewhere. `sync` clears a `cluster:` removed from the line. A lone partial on
  placement asks the one more question (it fell back to the fresh-topic protocol). Height's reason names
  a shallower or deeper answer that lifted it from 0, and says when an ok was helped or guessed. A guess
  stays a guess across two regrades; rows written before `result` existed regrade from what they were.
  Refused now: `record --mode teach` (use `taught`), `note TOPIC --learner` (the topic was dropped
  silently), `sessions --n 0` (it showed everything), `cert assessment --overall/--on/--note` without
  `--source` and `--area` (it showed the list). `rename` follows another topic's `before:topic/old`, and
  refuses to merge into an id with any history (a teaching or dialogue too, not only answers).

- **Lens and links read the right way round**. Each relation on a pair is its own
  link: a `before` proposed beside a `related` was swallowed, and confirming one confirmed the other.
  `before` is directional, and a link that reverses a standing one is refused (retract it first). The
  lens shows the holder most likely still held (it showed the worst), shows `A before B` as `after A` on
  B's line, and carries the key (it was printed under `ken links`). Predicted recall is rounded down,
  so the percent never reads above its band (0.696 printed `70% (faded)`). A retract still ends every
  relation on its two ends, by design: it says the two are not linked.

- **ken-mcp can run a credit-honest lesson**. `ken_record` takes `hint_depth`, `lookup`,
  `piece` and `depth`: before, a hinted or looked-up answer could only be recorded as unaided, full credit.
  It no longer offers `mode` dialogue (always refused: graded by a rubric) or teach (use `ken_taught`).
  `ken_taught` takes `overview`, `ken_talk` takes `protocol` with the concept optional, `ken_next` takes
  `lane`, `ken_settings` takes a list for `clear`, and `ken_regrade` refuses a date that does not exist.
  The server finds `ken` beside itself before PATH. A call that did nothing (exit 64: an unknown topic or
  concept, a malformed call) sets `isError`; NOT EVALUABLE (exit 2) is an answer, labelled in the text.
  A relative path with a line break, a null request id, and a non-numeric or out-of-range
  `KENLOOP_MCP_TIMEOUT` / `KENLOOP_MCP_MAX_OUTPUT` are refused or fall back to the default.
  `ken regrade --on` with a date that does not exist is a usage error, not a crash. A new test reads ken's
  own parser: every option of a mirrored verb is exposed by its tool or excluded with a reason.

- **A damaged or drifted topic lends nothing anywhere**. The lens already refused to
  lend from a topic whose log is damaged or whose state drifted from it, but `height` (and so `session`)
  still read its readable rows as cover. Every reader of cover evidence now goes through one check
  (`height.holders`), and the height line says which topic was not lent and why.

- **A re-taught miss is still a miss until a cold recall decides it** (independent audit, 2026-12-05).
  Teaching a concept the day it was missed cleared the re-teach mark, and the recall curve reads 100% on
  any review day, so `mastery`, `lens` and `session` showed the miss as fresh. A re-taught concept now
  reads `missed` (re-taught on DATE: the next cold recall decides it) until an unaided answer. The last
  review is now kept (`last_review`) instead of inferred as due minus interval: teaching an overdue
  concept moved its due date and so invented a review day, which also skewed the scheduler's elapsed
  time. **Upgrade:** run `ken rebuild <topic>` for each topic; until then the old inference is used.

- **The smaller findings from the same run.** `doctor` reports a concept whose history lost its syllabus
  line (a hand rename) as a finding, not CLEAN; `rebuild` names every concept it moved and says when the
  log now holds fewer answers than the record did (rows removed by hand). `plan` names an existing topic
  a new slug is one typo from. A concept matched loosely (`open` for `chords:open-chords`) says what it
  was read as. The no-banked-question warning is said once per concept (`mastery` keeps the label).
  `due` says how late an overdue review is. `calibration` names no verdict from fewer than five answers at
  a confidence level. `cert assessment --area a=90,b=85` names the right form. `close` refuses a session
  where nothing happened. `jobs board` and `jobs rank` on a home with no roles exit 2 (NOT EVALUABLE),
  not an empty table. `next` says welcome back after 45 days away. The proposal stat in `session` says it
  counts every topic.
- **Fixes from an adversarial real-world run** (five agents: a strong, an average and a weak learner, a
  newcomer installing from this README, and an adversary trying to make the record show knowledge it never
  earned; 56 confirmed findings). Credit and freshness:
  - A ledger row dated after today (a wrong clock when it was written, or a hand-written row) is damage,
    named with its line, never evidence: answers recorded while the clock ran ahead had read mastered and
    fresh, lending cover to other topics, with doctor CLEAN. Recall reads UNMEASURED, never fresh, when
    the last review is after today. A `KENLOOP_TODAY` that is not a date is a usage error for every
    command (doctor printed CLEAN).
  - `ken lens`: a concept whose last answer was wrong reads `missed` (re-teach it first), never fresh
    (the scheduler puts recall at 100% on the day of any review, a miss included). A topic whose record is
    damaged or drifted lends nothing, and the lens exits 2 naming it. Confirmed related/before links are
    shown beside the line, and a key under the list says what each word means.
  - Forgetting reaches the other views: `mastery` shows each concept's predicted recall, `board` counts
    the faded and marks a passed topic as off the schedule, `next` offers a re-check of a passed topic
    whose recall has faded (it had said nothing was ripe months after a pass), and a faded concept is held
    back from `jobs graduate` until re-checked.
  - Credit the record cannot back is labelled: `mastery` marks good or mastered credit with no banked
    question; `cert passed` prints what the record holds beside the pass you report.
  The checks agree: `validate` reads the home ledgers the modules keep (it passed a damaged links.jsonl
  that links, lens and doctor refused); `doctor` names a read-only home, and no longer sends a home with
  no roles to the job search. `next`: an untaught concept is gone over first (`dive`), never sent
  straight to a cold dialogue; due concepts missed last time are named, to be taught again first; a first
  `ken ask` on an empty home is followed up, not read as nothing to do. Smaller: an unknown concept
  suggests near names; usage errors point at `--help`; `ken link` says `--rel related` when the levels
  cannot orient a contains; a practice exam longer than the topic says how many questions each concept
  gets; the README gives the Claude Code setup step by step; owner names are gone from code comments.
  **Upgrade note:** a home whose clock once ran ahead now reports those rows as damaged; fix their dates
  or wait until the clock passes them.

- **Coverage through links (lens model, stage 2).** Height reads a concept's own rows plus those of every
  concept that holds it through a CONFIRMED `contains` link, one way down the ladder (crypto's recall
  covers the Sec+ line it holds; a Sec+ recall never raises crypto). A `:: same:` key alone no longer
  pools height across topics: turn keys into links with `ken links --from-same`. `ken lens SLUG` shows
  each line as held here, covered from a holder (still asked: no schedule reads a link), or a lower
  slice's part held, with the rest UNMEASURED. A link the levels now contradict covers nothing and reads
  NOT EVALUABLE. Each line also shows its evidence's age and predicted recall now (FSRS retrievability:
  fresh, fading, faded), so a cert passed months ago reads as a foundation, never as known.
**Upgrade note:** run `ken rebuild TOPIC` once for each topic. A missed answer now marks its concept
"re-teach first" in the stored state, so state written by an older ken reads as drift (exit 3) until it
is rebuilt from the log. Re-teaching a concept that is already due now moves its cold recall to the
next day, which also changes replayed state.

- **Links between topics (lens model, stage 1).** `ken link A B --why` records how a concept in one
  topic relates to one in another: `contains` (the end with the higher `level` holds the other as its
  slice; the levels decide the direction, and unset or equal levels refuse it), `related` (peers) or
  `before` (you need the first to reach the second). A tutor row is a proposal that counts for nothing
  until the learner confirms it (`ken links --confirm`). Ends are resolved through renames and moves at
  read time; an end that no longer resolves is reported, never dropped. `ken links --from-same` turns
  `:: same:` keys into proposals (two different levels: contains, the higher holding the lower, as a
  landscape topic holds a cert slice and CySA+ builds on Sec+; one level: related). New ledger `links.jsonl` (strict). Nothing moves credit yet.
- **`level` and `knowledge` settings.** `ken settings SLUG --level beginner|intermediate|advanced|landscape
  --knowledge concept|practical|mixed`, and `:: level:` / `:: knowledge:` on a syllabus line. A cert
  takes its public tier; a topic of your own covering the field is `landscape`, above every tier.
- **The tutor's proposed starts are recorded.** `ken propose SLUG START --why "..."` keeps where the
  tutor proposed to start and its evidence; `--verdict agree|corrected --chose X` keeps the learner's
  answer. `ken proposals` shows how often the learner agreed, and `ken session` shows that record
  before the tutor proposes again. A new ledger, `proposals.jsonl` (never evidence).
- **Wide, then deep, is recorded.** `ken taught SLUG CONCEPT --overview` marks the wide pass on an idea.
  Going down into one of its pieces (`trail`, or a piece in play in `session`) before its whole had an
  overview prints "wide first".
- **`ken doctor` names a Held item that wraps mid-line.** A term is matched on one line only, so
  "Microsoft" / "365" split across a wrap holds neither; doctor prints a hint with the line and the
  two words. A hint, never a finding: it changes no exit code.
- **A concept stays `new` until you are tested on it.** A check inside a teaching block (`--mode
  learn`) or a same-day repeat after teaching used to turn the badge `weak`; weak now means tested and
  weak. A test is a fresh look: not a learn row, not a same-day repeat. (Upgrade: `ken rebuild`.)
- **Re-teaching a due concept moves its cold recall to tomorrow.** A concept due on 11-28 and taught
  again on 11-30 still said "cold recall due 11-28", so a quiz right after the teaching looked like the
  cold recall. Now the recall is the day after the teaching; a schedule further out is kept.
- **`ken-mcp` can run a whole lesson.** New tools: `ken_close`, `ken_gap`, `ken_gaps`, `ken_regrade`,
  `ken_focus`, `ken_settings`, `ken_foundations` and `ken_print`. `ken_due` takes a topic (`slug`) or a
  lane, as `ken due` does; `ken_next` takes `slug` like every other tool (`topic` still works). An exit
  64 (an unknown topic or concept: nothing was done) sets `isError`, so a model that reads the flag
  cannot take it for success. A source (editable) install reports its version as `X+source`, from the
  source, not the version it was installed at.
- **`ken print` leaves untouched pages alone.** `--pdf` re-rendered every page in the topic, and
  Chrome stamps each PDF it writes, so old printouts churned in the study home's git. A page whose
  HTML comes out the same, with its PDF already there, is skipped; `--all` renders them all.
- **A second sitting the same day gets its own printout.** `ken print SLUG --scaffold session
  --subject genai` writes `session-<date>-genai.md`, filled from that sitting's own close (today's
  second `ken close`), never the first one's; the mode is left to the tutor, since the log does not
  say which sitting a row belongs to.
- **`ken close` counts say they are counts.** `--why "why does attention scale?"` was refused with
  argparse's "invalid int value"; the help now reads `--why N: how many why/what-if questions you
  asked`, and text gets a message saying what the flag counts.
- **`ken regrade`: a wrong grade can be corrected.** A tutor who graded an answer wrong (a partial
  for leaving out what the question never asked for) had no way back: the grade stayed in the record
  and kept the concept "re-teach first". `ken regrade SLUG CONCEPT RESULT --why "..." [--by learner]`
  writes the correction to a new ledger, `regrades.jsonl`; the answer's own log row is never rewritten,
  and every reader of the log sees the answer as regraded.
- **`ken notes`: every note in one place.** Printouts, foundations, reading notes and dialogues, listed
  per topic newest first; `--html` renders them all to `<home>/notes/index.html`, and `ken close` rebuilds
  that page after every lesson.
- **A session printout starts from the record.** `ken print SLUG --scaffold session` fills the ideas
  and modes from today's log, the close (three things, fuzzy point, felt) from `ken close`, and what the
  next session opens on (the fuzzy point, each idea taught today with its first cold recall). Run again
  after `ken close` to fill what was still blank; a tutor's own words are never overwritten.
- **`ken-mcp`: an MCP server for assistants.** A fixed allowlist of ken verbs over stdio (stdlib only,
  argv, never a shell): values are validated before ken runs, a value starting with `-` and a path
  outside the study home are refused, output is clipped, and ken's exit codes come back as answers.
  Register it with `claude mcp add kenloop -- ken-mcp`.
- **A teaching day reads as teaching.** After `ken taught`, `session` says `taught today: X; first cold
  recall DATE` and `next` no longer offers X again that day.
- **A cert topic warns when its exam lines are set to understand.** `session` prints `exam readiness NOT
  MEASURED` and how to split the depth lines out (`:: scope:depth` or `ken move`).
- **check-claims skips the LaTeX preamble**: `\usepackage{...}` names are no longer read as claims.
- **The tool offers branches from quiz records, not only dialogues.** A partial whose `--piece` names
  nothing on the syllabus, and the same `--etype` open twice on one concept, are now offers; a single
  miss is still only re-taught. Short names (TLS, SQL, L2, SVD, dot) now count as named on the
  syllabus, so they are no longer offered as gaps. Two dialogues on one concept in one day get their
  own keys (`#2`), so deciding the first no longer hides the second. A damaged `log.jsonl` or
  `placement.jsonl` makes `ken branch SLUG` NOT EVALUABLE (exit 2) where it used to say "no open offers".
- **iCIMS boards.** `{board = "icims", org = "acme", host = "careers-acme.icims.com"}` reads an iCIMS
  career site's own search page (iCIMS has no public posting API), searched with your search words and
  read page by page to its "Page X of Y"; a posting's date, location and text come from the schema.org
  JobPosting its page embeds, read only for titles in your families. A real application on an iCIMS
  board was found by hand, too late, because no board type could watch it.
- **A mistyped pay range is shown as posted but never judged.** A range whose annualised top is more
  than 8x its bottom, or above $2,000,000, reads as unknown against your floor (it used to pass it) and
  the digest marks it "as posted; looks mistyped". A real posting stated "$92,000 - $11,500,000 USD".
- **A second posting of a tracked title says so.** A posting with a new id but the same company and
  title as a role you track keeps its row and is marked "same title as tracked `slug`, already applied
  11-10: a different posting", so a repost or second opening is not read as unrelated news.
- **Workday boards are read to the end of their listing.** A search used to stop at 200 postings and
  report the rest as partial (a real digest read 200 of 382, of 1,659 and of 2,000 matches). It now reads
  up to 2,000; listing pages are one paced request per 20, and a posting's detail is still read only for
  titles in your families. A board holding more than 2,000 matches still reads as partial and says so.

- **A partial that lacked a piece is re-taught too.** `ken record TOPIC CONCEPT partial --piece "what was
  missing"` marks the concept RE-TEACH FIRST, and `ken due` names the piece; `ken taught` clears it and
  sets the cold recall for the day after. A partial without `--piece` (a slip of wording) just comes back.
  No rebuild needed: only rows recorded with `--piece` carry the mark.
- **A miss is taught again before it is asked again.** A cold miss marks the concept RE-TEACH FIRST in
  `ken due`; `ken taught` clears the mark and sets the next cold recall for the day after the teaching
  (it was the day after the miss, so a learner was asked cold twice with no teaching between). An unaided
  right answer also clears it; a partial does not set it. `ken-tutor` teaches these outside the 3-4 warm-up.
- **`ken jobs research`, `jobs prep` and `jobs email`** write `research.md`, `prep.md` and `email.md` in a
  role's folder from the posting, facts.md, a fresh `jobs check`, your story bank (`[profile] stories`,
  matched to the posting's terms) and `[profile]` (name, email, phone, location). Each needs a fresh
  check, marks what only you can supply `[FILL]`, and never rewrites a file without `--force`.
- **`jobs check` reads a sectioned LaTeX resume.** `\input{...}` and `\include{...}` files are inlined, so
  a resume that keeps its content in section files no longer reads as stating nothing, and editing a
  section makes the coverage report stale.
- **A drop bar, opt-in** (`[next] drop = true`): `jobs score` under the bar needs `--years` (experience
  length) and/or `--gaps "KQL, macOS"`, sets the role passed and records why; a later score above the
  bar puts it back in play. `jobs upskill` adds "Why roles were dropped": each missing skill with the
  companies it cost, and experience length apart, since it is not a study gap.
- A role applied to and later closed, passed or rejected keeps its PDFs in `sent/` (closing one as
  `no_response` moved what the employer received into `old/`), and `jobs build` refuses to rewrite them.
- **Three more spellings in the security pack** (now 208 terms, 67 aliases): "vulnerability mgmt",
  "nist cybersecurity framework" and "security event monitoring" read as the terms they spell, so a
  facts.md line written that way holds the term.
- CI lock: setuptools 84.2.1 (a Windows path escape was fixed in 84.1.0).

## 0.1.2 (2026-11-10)

**Upgrade note:** `ken gap` has three new kinds (`unverified`, `misread`, `process`). A ken older than
this release reads a row with one of them as a damaged line, so upgrade every ken that reads a study
home before recording a new kind there. `-` as the concept and `--by` are read fine by older versions.

Found while running the daily digest beside a tracked pipeline:

- **`ken jobs digest` knows the roles you track.** A posting you applied to, passed on or closed
  leaves the tables for one line under "Already tracked"; one in your work queue stays, marked
  "tracked". Matched on the posting URL, or the job id at the same company.
- **Start here.** The digest opens with the five best new apply-first postings and a count of the rest;
  `[digest] place_order` ranks them by the places you would rather.
- **Follow-ups.** Roles in status `applied` are listed at day 7 (check the portal), day 14 (a short
  note) and day 30 (the command that closes it as `no_response`).

Moved in from a private helper, so the whole application runs from `ken`:

- **`ken jobs build SLUG`** compiles a role's LaTeX resume, and the cover letter beside it, with
  tectonic, and checks each PDF: one page, the last words of every bullet and of the closing
  paragraph present in the PDF text (a line that ran off the page is named), and no text in the
  bottom 0.25in. Missing tectonic, pdfinfo or pdftotext exits 2 and builds nothing.
- **PDFs are filed by whether the employer has them**: `sent/`, `ready/` and `old/<slug>` under
  `[build] pdf_root`. `ken jobs status` moves the folder when a role crosses over; `sent/` is the
  record of what was submitted, so `build` refuses to write there (`--outdir` builds a copy
  elsewhere) and a move never overwrites a folder.

Found while studying a new topic with the tool:

- **`ken profile --folded`** marks every learner note written so far as taken into the profile
  (Updated today, `Folded:` their count), so a note folded in on the day it was written stops
  showing as new. A count larger than the notes on file is not trusted; the day rule holds.
- **`ken session --brief`** leaves the profile's text out on a second look; new notes still show.
- **Empty rungs are named.** `ken place` and `ken session` say which rungs of a scale have no
  concept yet, and `place` offers `--start 0` before the placement steps.
- **Foundations notes are the lesson's preparation.** The scaffold says to write the note before
  teaching, from sources read that day; it has a say-back section and separates what was read
  from what was written from memory. `ken-tutor` has the tutor write it first; `ken-climb` teaches from it and finishes it after.
- **Tutor skills.** A question with parts is numbered and a short reply is matched part by part
  before any part is called skipped; `ken-place` offers "start at the bottom" before it asks.
- A note that opens with today's date no longer shows the date twice.
- **The tutor reviews its own teaching at the close.** `ken gaps SLUG --review` prints what to
  re-read the session for, the gaps logged today, and one question for the learner ("did you
  notice any sharp edges?"). `ken gap` takes three new kinds (`unverified`, `misread`,
  `process`), `-` for a miss about the session, and `--by learner` for what the learner noticed,
  kept in their words. `ken close` points at the review and `ken session` opens with the last
  three gaps on the topic.
- **A session opens with 3-4 recalls**, weakest and most overdue first; the other due reviews are
  folded into the lesson where they fit, and the rest wait.
- **References cite the human studies** behind self-explanation, question generation and
  curiosity (`docs/references.md`).

## 0.1.1 (2026-11-09)

- Python 3.11 or newer is required (3.9 and 3.10 are end-of-life). CI tests 3.11 to 3.14 on `ubuntu-latest`.
- **Author.** The package metadata and NOTICE name the author, locke.
- **The same-day rule follows renames.** An answer after `rename` on the same day is a
  repeat, as it would be under the old name.
- **Damage is named, not a crash.** A concept field or a role's `coverage_pct` of the wrong
  type, and a `deadline` or `complete` that is not a real date, are NOT EVALUABLE with the
  file and the fix; a date typo no longer takes a topic off the schedule.
- **One-line inputs.** `bank`, `branch`, `rung` and `scout` refuse a value holding a line
  break instead of writing a second section into the file.
- **Practice exams** never print a banked question twice; extra draws ask for a new one.
- **Job search.** A board that lists a posting twice no longer stops `discover --intake`;
  pay parsing stays linear on long board text.
- **Concept ids** for names outside Latin script are distinct (an ASCII punycode tail),
  and a domain or name with no letters is refused.
- **Docs.** The skills point at the rule documents by URL; the README says what a clone
  adds over the package and how the tool is built; `ken validate` is back in the command list.

## 0.1.0 (2026-11-09)

First public release, Apache-2.0. The command is `ken` (`kenloop` also works). How it was built and
what its reviews found: [DESIGN.md](DESIGN.md).

**Study**

- Topics and syllabuses, spaced review with FSRS-6, quizzes and practice exams from a question bank.
- Credit only for unaided recall: hints, lookups, guesses and same-day repeats earn none.
- A same-day repeat earns no credit but is still scheduled: a concept predicted or taught first, then answered right the same day, is due tomorrow instead of due now.
- A prediction keeps what was predicted (`record --mode predict --before "..."`), and `ken beliefs` shows each one beside the next answer on it.
- `ken board` shows a topic's dialogue reasoning (`reasoning 1.3/2 on 2`) beside the badges, which quiz credit alone moves.
- Teaching schedules the first cold recall: `ken taught` makes the concept due tomorrow (still no credit), `ken due` lists it, and the tutor skills open each session with it as a cold explain-back recorded as a plain answer.
- A session close takes how much you feel you learned as 1-5 or in your own words, kept as said.
- `ken profile`: a curated learner profile the tutor reads first; `session` shows it, then only the notes written since.
- `before:TOPIC/CONCEPT` in a syllabus line: a concept learned before one in another topic; validate checks it names a real one.
- `ken print`: a topic's reference sheet and session printouts (templates via `--scaffold`) rendered to pages to print, PDF with Chrome.
- `ken gap` / `ken gaps`: a miss the teaching caused is counted against the tutor, never the learner.
- A passed exam topic can stay on the schedule (`settings SLUG --keep-studying on`): the exam is done, the material is not.
- Graded dialogue that records what you believed before and after and where your reasoning broke,
  kept apart from credit.
- A scale to place you on, pieces of a concept, question ladders, and branches for gaps found mid-study.
- `ken mark` and `ken trail`: say what feels like a problem and keep the way back to what started it.
- `ken next` names one thing to do and why; `ken focus` pins it to a topic or lane.
- `ken session`, `ken note` and the `ken-*` skills, so any assistant can pick up where the last stopped.

**Job search and exams, both optional**

- Postings from Greenhouse, Lever, Ashby and Workday, a daily digest, and coverage against your skills.
- `## Held` in `facts.md` as the only source of what you hold, which `jobs check-claims` enforces on a resume.
- Keyword packs for web, security (202 terms, 56 aliases) and data, plus your own.
- Exam dates that shorten reviews, and `ken cert passed` for a credential line you paste yourself.

**The record**

- Plain append-only files, checked against a replay of the log.
- Absence: `doctor` exits 2 on an empty or missing `facts.md`, and every command that could not look says so.
