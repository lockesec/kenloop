<h1 align="center">kenloop</h1>

<p align="center"><b>Do you ken?</b> <br> An honest record of what you know</p>

To *ken* something is to know it: to reach the answer yourself, not just recognize it.

kenloop is a command-line study tool that grows with you. You learn with your AI assistant, and
kenloop keeps an honest record of what you can answer without it.

Designed for:

- **The assistant teaches:** helps build your syllabus, explains concepts, asks questions, and
  follows your reasoning.
- **Persistent memory carries context:** your goals, useful explanations, and unfinished questions,
  through your assistant's memory or a tool such as claude-mem.
- **kenloop keeps the learning record:** what you recalled unaided, where your reasoning broke, and
  what needs review. Remembered context never substitutes for study evidence.

Everything kenloop keeps stays in plain files, so any assistant can pick up where the last one stopped.

Optional job-search and exam tools connect your study to a practical goal.

How it is built: a plain-Python CLI with no AI calls and plain files for every record; over
2,800 tests, property tests among them; a scheduler checked against the reference py-fsrs
implementation ([DESIGN.md](DESIGN.md)); and one rule throughout: when kenloop cannot read
what it needs, it says NOT EVALUABLE (exit 2) instead of reporting a clean result.

## See it in action

The offline demo uses invented data. This excerpt shows a changed belief, a review
recommendation, and a resume claim that fails the check. CI checks each line against the
demo's actual output.

```console
$ ken beliefs http-fundamentals
    before (high): a cookie is sent to every site
    after  (med): a cookie goes back only to the site that set it
    right up to: the server sets it with a response header
    broke at   : so every later request carries it
    learn next : the Domain and SameSite attributes
$ ken next
NEXT: ken due http-fundamentals  — 3 review(s) due in http-fundamentals (~6 min)
$ ken jobs check-claims resumes/draft-example-folio.md
VIOLATION not held     oauth: not under ## Held: - OAuth — planned
```

The full demo runs from a clone: `sh examples/demo.sh` after [installing](#install).

## How it works

Choose a question or topic → learn the concepts → try them yourself → review what needs work.

Start with something you want to understand; you and your assistant build from there. A gap
can become a prerequisite, a piece of a concept, or a new topic. Over time, your map grows
with your questions and understanding. You do not need to plan the whole course up front.
Go as fast as you like: an early unaided answer can earn credit, subject to the daily rules below.

| What you need | What kenloop does | Commands |
|---|---|---|
| Remember what you learn | Quizzes, spaced reviews, and confidence compared with results | `quiz`, `record`, `due`, `calibration` |
| Understand your mistakes | Records beliefs before and after a dialogue, where reasoning held, and where it broke | `talk`, `beliefs` |
| Find a starting point | Breaks a question into prerequisites and records your starting rung in a topic | `ask`, `rung`, `place` |
| Learn before you're tested | You guess first; the assistant teaches. Teaching earns nothing but books a cold recall for your next session, and that recall is the credit | `record --mode predict`, `taught`, `due` |
| Follow a gap deeper | Connects concepts to their parts and to the same idea in other topics, and turns gaps into further study | `map`, `branch` |
| Say what feels shaky | Puts what you mark as a problem first and keeps the way back to what started it; marks earn no credit | `mark`, `trail` |
| Decide what to do now | Suggests one next action and explains why; you can pin it to a topic | `next`, `focus` |
| Keep the teaching honest | A miss caused by a gap in the explanation counts against the tutor, never you; at each close the tutor reviews its own teaching and asks what you noticed | `gap`, `gaps --review` |
| Take it with you | A reference sheet and session printouts, as pages or PDF | `print` |

Topics can mark concepts as **settled**, **frontier** (active research), or **open**. Your
own knowledge gaps and the field's unanswered questions stay distinct.

## Install

Requires Python 3.11+. Install from a clone, in a virtual environment:

```sh
git clone https://github.com/lockesec/kenloop && cd kenloop
python3 -m venv .venv && . .venv/bin/activate
pip install .                                 # `ken` and `ken-mcp`, on PATH while the venv is active
ken --version
ken init                                      # creates your data directory and prints where it is
sh examples/demo.sh                           # optional: the offline demo, on invented data
```

An assistant runs `ken` from its own shell, where this venv is not active. Link both commands onto
your PATH, from the clone:

```sh
mkdir -p ~/.local/bin && ln -s "$PWD/.venv/bin/ken" "$PWD/.venv/bin/ken-mcp" ~/.local/bin/
```

The clone carries the skills, the rule documents and the demo. `pip install
git+https://github.com/lockesec/kenloop` installs the package alone, without them.

The command is `ken`; `kenloop` also works. All study data lives in plain files in your
data directory (normally `~/.local/share/kenloop`). Set `KENLOOP_HOME` to
choose another location.

## Quick start

For the intended workflow, use an assistant that can read your kenloop files and run `ken`,
with persistent memory configured in that assistant. kenloop makes no AI calls and does not
install or configure a memory service. It also works on its own with a question bank.

### With Claude Code (the intended way)

From the clone, give Claude Code the skills:

```sh
mkdir -p ~/.claude/skills && cp -r skills/ken-* ~/.claude/skills/   # all nine: ken-tutor hands off to the others
```

Start Claude Code and say what you want to learn ("teach me statistics", "quiz me on my topic").
`ken-tutor` picks it up; if it does not, type `/ken-tutor`. `/skills` lists the nine `ken-*`
skills once they are loaded.

`ken-tutor` is the router: it starts each session with `ken session` (which shows your learner profile,
`ken profile`, first), picks the mode from what you ask and how the topic is set (place, teach,
dialogue, drill, exam, scout), says which, and hands over to that mode's skill. Your assistant can
help create the syllabus and question bank as you go.

The package also installs `ken-mcp`, an MCP server over a fixed set of `ken` verbs, enough to run a
whole lesson: `claude mcp add kenloop -- ken-mcp`. It validates every value, takes no flag from the
model and no path outside the study home; [docs/mcp.md](docs/mcp.md) lists every tool.

### On your own, or with another assistant

```sh
ken plan black-holes --goal "why light cannot escape"
```

In your data directory, edit `topics/black-holes/syllabus.md` and add a line under `## Concepts`:

```markdown
- gravity :: event horizon :: why light cannot escape from inside it
```

Then load the concept and start a dialogue:

```sh
ken sync black-holes
ken talk black-holes
ken next
```

Give your assistant the `talk` output and [dialogue rules](docs/dialogue-rules.md).
For quizzes, use the [tutor rules](docs/tutor-rules.md); once you have a question bank,
`ken quiz black-holes --interactive` runs without an assistant. `ken brief black-holes`
prints the instructions and format for building that bank.

Every note a tutor writes (printouts, foundations, reading notes, dialogues) is listed by `ken notes`
and rendered to one page, `<home>/notes/index.html`, which `ken close` rebuilds after each lesson.

## Job search and exams

Two optional sidecars connect study to a goal: `jobs` for the job search and `cert` for exams.

**Job search.** List your skills under `## Held` in `facts.md` and put your resume at
`resumes/resume.md`, both in your data directory. Save a posting's text as `posting.txt`, then take
it in and check it:

```sh
ken jobs intake --company Acme --role "Site reliability engineer" --jd posting.txt
ken jobs check acme-site-reliability-engineer   # the slug intake printed: posting vs skills and resume
ken jobs check-claims resumes/resume.md          # every claim on the resume must be held in facts.md
ken jobs upskill                                 # demand for the skills you lack, across checked roles
ken plan web-security --from-gap "Web security"  # study a bucket upskill named
```

`check` matches the terms in the lexicon packs; a posting or resume naming none of them is NOT
EVALUABLE (exit 2), not a clean result. `ken jobs digest` lists new postings from the company boards
you configure in `config.toml`, and is made for a daily run. Boards, keyword packs and what the
claim check can and cannot see: [the job search](docs/jobs.md).

**Exams.** `ken cert exam-date TOPIC --set YYYY-MM-DD` schedules reviews before an exam. `ken cert assessment TOPIC --source ... --area DOMAIN=PCT` keeps a vendor's practice test beside your own record, so a tutor's marks get a second rater.
`ken cert exam TOPIC` runs a practice exam from your question bank; misses guide further study.
After you pass, `ken settings TOPIC --keep-studying on` keeps the material on the schedule.

## What the record means

- **Mastery comes from unaided recall.** Hints, lookups, guesses, and correct same-day
  repeats earn no credit. You can review early; progress does not require waiting until due.
- **Dialogue records reasoning separately.** Each grade names its grader. When a transcript
  is attached, `ken validate` checks it against its stored fingerprint. The tool does not
  independently judge understanding.
- **You control your skills sheet.** Study can suggest skills after retention and question
  variety checks, but you decide what to paste under `## Held`. No command except `init`
  writes `facts.md`.
- **The log is the record.** Attempts are appended to a log. Every view checks what it shows
  against a replay of that log and exits 3 if they disagree; `record` will not add to a
  damaged log.
- **Missing evidence is explicit.** An unavailable board, missing resume, or damaged log is
  reported as not evaluable, not clean. See [which commands report this](docs/commands.md#when-a-command-cannot-look-exit-2).

No accounts are required. The tool's only network use is fetching public job boards.
It uses the Python standard library only.
CI covers Python 3.11–3.14 and checks the demo transcript.

Exit codes: **0** clean/done · **1** findings · **2** not evaluable or internal error ·
**3** derived-state drift · **64** usage error.

## What's different

Quizzing and review come from the tutors in [Credits](#credits). Placement and picking the next
item are what ALEKS and Math Academy do, and kenloop is not ahead of them there. What it adds:

- **Reasoning is graded but kept out of credit**, with the grader named and the transcript
  fingerprinted.
- **Belief records:** what you thought before and after a dialogue, and where the reasoning broke.
- **The `## Held` rule:** a skill reaches your resume only after you list it yourself, and
  `jobs check-claims` catches one that has not.

## Where it falls short

- **Whether it makes you learn better has not been measured.** It has had one serious learner, its author.
- **The record is only as honest as what goes in.** It can't see whether you looked something up, and it doesn't judge understanding.
- **The resume gate reads wording, not the truth.**

How it was checked and known holes: [docs/limits.md](docs/limits.md).

## Documentation

- [Commands and data layout](docs/commands.md): full reference, configuration, and how `next` decides
- [The job search](docs/jobs.md): what `jobs check` reads from a posting, matching, `[wants]`, the digest, lexicon packs
- [ken-mcp](docs/mcp.md): the MCP server for an assistant, and every tool it offers
- [How text is read](docs/text-reading.md): disguised words, how a term is matched, the Markdown reading
- [Limits](docs/limits.md): how it was checked, known holes, what is untested
- [Trust rules](docs/trust-rules.md): what counts as held, credit, graduation, the record, and known limits
- [Dialogue rules](docs/dialogue-rules.md) and [tutor rules](docs/tutor-rules.md): instructions for your assistant
- [Research references](docs/references.md): sources behind the learning design
- [Design and review history](DESIGN.md): implementation decisions and what was checked

## Credits

kenloop began as careerloop, a job tracker joined to a study planner. The maintainer
designed and directed it; much of the code was written with AI coding agents and reviewed
in separate AI sessions.

- **Code:** the scheduler re-implements the FSRS-6 formulas and default parameters of
  [py-fsrs](https://github.com/open-spaced-repetition/py-fsrs) 6.3.2 (MIT).
  `benchmarks/fsrs_parity.py` compares them; [DESIGN.md](DESIGN.md) records the differences.
  See [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES).
- **Ideas adapted, no code taken:**
  [claude-tutor](https://github.com/kirilxd/claude-tutor) (MIT, plan, quiz, review);
  [agent-tutor-skill](https://github.com/Bhala-Srinivash/agent-tutor-skill) (MIT, zero-hint quizzing, misconception notes);
  [DeepTutor](https://github.com/HKUDS/DeepTutor) (Apache-2.0, question bank, typed errors);
  [tutor-skills](https://github.com/bevibing/tutor-skills) and [learn-faster-kit](https://github.com/hluaguo/learn-faster-kit) (MIT, same patterns);
  [career-ops](https://github.com/career-ops-hq/career-ops) (MIT, status enum, weighted fit scorecard);
  [ai-job-search](https://github.com/MadsLorentzen/ai-job-search) (MIT, ATS keyword coverage).
- **Research:** the learning-science sources are in [references](docs/references.md).

Attribution corrections are welcome.

## License

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
