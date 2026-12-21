# The job search (`ken jobs`)

[Commands](commands.md) lists every `jobs` command. Here: what `jobs check` reads from a posting,
how a posting is tracked and matched, the application files, what you want, the daily digest and the
lexicon packs. What a resume may claim is in the [trust rules](trust-rules.md); how a resume's text is
read before any matching is in [how text is read](text-reading.md).

The claim check covers
recognized terms: it cannot verify whether you actually hold a skill, or judge every claim on a
resume. It reads Markdown and plain text (LaTeX best-effort) and writes no resumes or cover letters.

## What `jobs check` reads from a posting

Beside the overall coverage, `jobs check` reports where each term was asked:

- **Required vs preferred.** Headings split the posting. A heading is a line that looks like
  one (a Markdown `#` heading, an HTML `<h1>`-`<h6>`, a line wholly in bold, a line ending in a
  colon, a line in capitals) and starts with a cue, or a line that is nothing but a cue. So
  "Experience" alone is a heading, while "Experience with Splunk", "Annual bonus" or "health
  insurance through our preferred provider" are not; nor is a cue followed by a
  with/in/of/and clause of more than three words, even in capitals or bold ("EXPERIENCE WITH
  KAFKA AND HELM IN PRODUCTION" is a requirement line, kept and counted); an HTML list item is always a line of
  its section, never a heading. Preferred cues are read first ("Preferred Qualifications",
  "Nice-to-haves", "Bonus points", "What we value"), then required ("Requirements", "Minimum
  qualifications", "What you'll bring to the role", "What we require", "About you"), then
  the rest, each its own type: **responsibilities** ("Responsibilities", "What you'll do",
  "About the role", "Roles and Responsibilities", "Job Description", "What you'll be
  doing", "What success looks like"), **company** ("About us", "About Acme Corp", "Our
  mission", "The Acme experience"), **benefits** ("Benefits", "Benefits at Acme", "What we
  offer you", "Compensation & Benefits", "Salary and Benefits"), **legal** ("Equal
  opportunity", "Accommodations") and **logistics** ("How to apply", "Location",
  "Travel"); "Education" is a required cue. A `#` heading with no
  known cue also closes the section above it, and its lines are kept as `other` (unknown);
  a colon line with no cue ("Strong knowledge of:") does not. Safe first: only a clear
  heading types a line, and no line is dropped. Every line is kept under its type in
  `coverage.json` `parts`, so each use reads its own part: coverage reads required,
  preferred and responsibilities; tailoring reads company and responsibilities. Inside a required
  section a line that says "a plus", "preferred" or "ideally" reads preferred. A term asked
  in several places takes the strongest. The line is `required x/y · preferred x/y ·
  responsibilities x/y · elsewhere in the posting x/y`: a skill named under
  responsibilities is what the job does, counted apart from both. A posting with no such heading has no split, and says so
  (NOT EVALUABLE), never "0 required". Lever postings are read with their `lists` (where
  Lever keeps the requirements), each list as a heading.
- **Your own headings.** `jobs headings` lists every heading-shaped line the reader did not
  type, with how many of your postings use it (figures, job codes and board tags are left
  out); `--all` lists the typed ones with their type too. Map one once in `config.toml` and
  every later `check`, `wants` and census reads it that way; a mapping beats the built-in
  reading:

  ```toml
  [headings]
  "where you will grow" = "preferred"
  "our stack" = "required"     # required | preferred | responsibilities | company |
                               # benefits | legal | logistics | other
  ```
- **A company's template.** A line that appears in most (60%, and at least 3) of one
  company's postings is its template: the about-us text, the benefits list, the legal
  notices. It is labelled, never deleted: `jobs check` keeps it out of the "not looked at"
  list and still reads it for skills, and `parts.template` holds it. A template never
  claims a line that sits in a required, preferred or responsibilities section in ANY of
  the company's postings (a line one posting leaves unheaded and three others list under
  Requirements is a requirement): a company that posts many similar roles repeats its
  requirements too. The about, benefits and legal text comes from the kind a line takes in
  the postings that have headings, whatever order the postings are read in. Postings under
  `[sources] aliases` names are pooled with the company. Fewer than 3 postings from a
  company give nothing to compare (NOT EVALUABLE: `jobs org NAME` still writes the profile
  and exits 2). `jobs org NAME` prints the template with its
  counts and writes `orgs/NAME.json` with the about, benefits and legal text, kept for
  tailoring a resume and cover letter to that company. The template is learned when
  `check` runs, so re-run `check` after more of a company's postings arrive.
- **Acronyms are placed.** An acronym is an unvetted term, so when a posting has sections
  it counts only where the job is described (requirements, preferred, responsibilities, or
  untyped text). One that appears only in company, benefits, legal or logistics text or
  the company template ("HSA", "AD&D", "RRSP") is set aside and listed in
  `coverage.json` `acronyms_set_aside`. A short capitalised line with a long word
  ("UNITED STATES", "REFERRAL INSTRUCTIONS") is a heading, not a run of acronyms. Capitalised
  English words ("NOT", "AND", "ALL", "ANY", "FOR"), a hyphenated adjective ("AI-generated"
  reads as "AI", "SIEM-based" as "SIEM"), a short pair joined by "&" ("DE&TH", "R&D"), and a
  two-letter acronym ("ES", "TS") are not skills; a two-letter one counts only when it is in
  your lexicon or on a line that also holds a lexicon term ("Splunk ES").
- **Experience.** A number of years on a line that mentions experience (`5+ years`,
  `3-5 years`), with its section. Set `[profile] years = "3"` in `config.toml` and a
  larger ask reads `below the ask`; a value that is not a number says the comparison is
  NOT EVALUABLE.
- **Not looked at.** Every requirement line (each line of a required or preferred
  section; with no sections, each bullet) in which no lexicon term or acronym was
  found is listed, with the count beside the total. A skill no pack knows (Kafka,
  Helm, Django in the shipped packs) shows here instead of reading as "no gap". `jobs
  upskill` adds the totals across roles, so its demand table says how much of the
  postings it could not read; a role whose `coverage.json` predates the count is named
  as not measured (re-run `jobs check`), never as having no lines.

All of it lands in `coverage.json` (`sections`, `term_sections`, `years`, `unread`).

## A posting's history and duplicates

`jobs discover` remembers each posting's text (a hash in `meta.json`):

- **CHANGED**: a posting you already have whose text changed on the board (compared with
  whitespace normalised: re-spacing, blank lines and CRLF are not a change; a role stored by
  an older version is compared by its stored `jd.txt`). It is printed on
  every discover while it differs, recorded once in the role's history (`board_changed`),
  and the stored text is kept; `jobs intake ... --force` takes the new text and keeps your
  status and history.
- **DUPLICATE**: a new posting with the same company, title and location as a role you
  already track (another posting id, or another board, including a board earlier in the same run) is not
  taken in again; two postings of one title in the same board listing are two openings. `[sources] aliases = {"acme-careers" = "acme"}` says two board org names
  are one company. A role you track counts unless its status is `rejected`, `passed` or
  `closed` or it has vanished from the board: `found`, `scored`, `tailoring`, `applied`,
  `interviewing`, `offer` and `on-hold` all count. Where a closed role and an active one
  share the job, the active one is the one named.
- **REPOSTED**: the same job back after the only role you had was closed (`rejected`,
  `passed`, `closed`) or vanished from the board is taken in as a new role with
  `reposted_from` naming the old one.

## A suggested fit

`jobs check` prints a suggested fit, and `jobs score SLUG` (no `--fit`) shows its working:
`1 + 4 x (0.7 x required held share + 0.3 x preferred held share)`, minus 0.5 when the
experience asked is above `[profile] years`, clamped to 1-5 and rounded to the half point.
Held means held by facts.md (under any alias), not stated on the resume: a resume can be
tailored, what you hold cannot. Without a required/preferred split it uses every term.
Nothing is written until you accept it with `--fit suggested` (recorded as
`fit_source: suggested`) or give your own `--fit N` (`fit_source: you`). It needs a fresh
`jobs check`; coverage measured against another resume than the one the role names is stale.

The shares count requirements, not words. Alternatives a requirement line offers in one list
("GCP and/or AWS", "Claude Code, Cursor, or Codex") are one requirement, met when any of them is
held; the working names each such list. A requirement line that names no known term cannot be
scored: the working says how many there were ("2 of 9 requirement line(s) name no known term and
are NOT scored"), and `jobs check` lists them to read. The company's own name, including a board
slug with its generic tail cut ("guidepointsecurity" as "GuidePoint"), is never a skill.

## Writing the application: `jobs brief`

`jobs brief SLUG` prints one Markdown bundle to hand to whoever writes the tailored resume
and cover letter (you, or your assistant). kenloop writes no prose of its own; the brief
is deterministic and holds:

- rules: claim only what facts.md holds, trace each claim to the line quoted; never claim
  what is listed under "Do not claim"; name the requirement each bullet answers; use the
  company's own words for what it does; finish with `jobs check-claims`;
- the role typed: required, preferred and responsibilities, each term marked `[held]` or
  `[not held]`, the responsibilities in the posting's words, and the experience asked;
- the company in its own words: from its template when kenloop has learned one (3 or
  more postings), else from this posting, and it says which;
- the benefits the posting states, plus the company's standing benefits (its template
  lines of kind benefits, in most of its postings), for your judgement, not the letter;
- "You hold", each term with the facts.md line that holds it; "Do not claim"; and the
  requirement lines no known skill was found in, to read yourself.

It needs a fresh `jobs check` (NOT EVALUABLE otherwise, as `tailor`).

## Research, interview prep and the email: `jobs research`, `jobs prep`, `jobs email`

Each writes one Markdown file in the role's folder, put together like `jobs brief` from the posting,
facts.md and a fresh `jobs check` (NOT EVALUABLE otherwise); what only you or a read of the company's
site can supply is marked `[FILL]`. None rewrites a file that exists (exit 1) unless you pass `--force`.

- `jobs research SLUG` -> `research.md`: the posting's fields, the company in its own words (its template
  when there is one), your other roles at the company, the benefits it states, and your angle: each
  responsibility that names a skill you hold. Then `[FILL]` sections for size, news, who interviews and tone.
- `jobs prep SLUG` -> `prep.md`: what the job does; each required and preferred term with the facts.md
  line to say, or NOT HELD (bridge, never claim); the experience asked; lines no known skill was found in;
  the stories from your story bank that name the posting's terms, best first; and research.md, with the
  sections still `[FILL]` named. When the posting's sections were not recognised, every term is listed
  untyped rather than none. The story bank is `[profile] stories`: a Markdown file, one `### Title` per story.
- `jobs email SLUG` -> `email.md`: a draft application email and a short note, signed from `[profile]`
  `name` (NOT EVALUABLE without it), `email`, `phone` and `location`, with the built PDFs to attach and the
  posting's asks you hold, each with its facts.md line. kenloop never sends anything.

## Building the PDFs: `jobs build`

`jobs build SLUG` compiles the role's LaTeX resume with tectonic, and its cover letter when one sits
beside it (`cover-letter-<x>.tex` for `resume-<x>.tex`, or `--cover`). The resume is `--resume`, else
the role's `resume` field, else the one its last `jobs check` measured. Each PDF is checked:

- one page (pdfinfo);
- the last three words of every `\item`, and of the document's last paragraph, are in the PDF text
  (pdftotext); a line that ran off the page is missing, and the build names it;
- no text within 0.25in of the bottom edge (`pdftotext -bbox`).

Any failure exits 1 and names the file and the line. Missing tectonic, pdfinfo or pdftotext exits 2 and
builds nothing; so does a PDF whose text positions cannot be read, since the margin was not checked.

PDFs are filed by whether the employer has them, one folder per role under `[build] pdf_root`
(default `pdf`, relative to the home):

| Folder | Statuses | |
|---|---|---|
| `sent/<slug>` | applied, interviewing, offer, rejected | the record of what was submitted: `build` refuses to write here (exit 1); `--outdir` builds a copy elsewhere and leaves the record alone |
| `ready/<slug>` | found, scored, tailoring, on-hold | |
| `old/<slug>` | passed, closed | |

`jobs status` moves the folder when a role crosses from one to another, and records it in
`meta.json` (`pdf_dir`). A folder already at the destination is never overwritten: the status
change stops (exit 2) before anything is written, and you move one aside by hand.

## What you want: `[wants]`

Filters for what you want from a job, kept apart from `facts.md` (that is what you hold
and what your resume may claim). Each filter is its own module and answers **pass**,
**fail** (with the reason) or **unknown**, and each has its own policy for an unknown:
`keep` (the default: a posting that does not say is not a posting that says no), `flag`
or `drop`.

```toml
[wants]
workplace = ["remote"]        # remote, hybrid, onsite
workplace_unknown = "keep"    # keep | flag | drop
pay_min = 120000              # a yearly floor
pay_currency = "USD"
pay_unknown = "drop"          # the "no pay range stated" policy
benefits = ["unlimited pto", "pet insurance"]
benefits_unknown = "keep"     # applies to every benefit row

[wants.benefit_phrases]       # more spellings for any benefit, yours or the catalogue's
"four day week" = ["32-hour week"]
```

- **workplace** reads the board's own field when it has one (Ashby and Lever
  `workplaceType`), else an explicit word in the location or title ("Remote - US",
  "Hybrid"). An office city alone is unknown, not on-site. A negated remote ("not remote",
  "no remote", "non-remote") is on-site when the text says on-site, else unknown;
  "remote sensing", "remote access" and the like are not a workplace; a text naming two
  workplaces ("Hybrid / Remote") is unknown unless your `workplace` list holds both.
- **pay** reads the board's field (Ashby compensation, Lever `salaryRange`), else every
  pay *range* in the posting text, each with its label, interval and currency
  ("$120,000 - $150,000", "$120K–$150K", "USD 95,000 to 110,000", "$55 - $65 per hour").
  A single amount or a funding round is not a range. A range labelled stipend, allowance,
  reimbursement, bonus, sign-on, equity, stock, RSU, grant, relocation, budget or
  commission is not pay and is ignored; a range labelled salary, base, pay or compensation
  is preferred to an unlabelled one; a posting with only the ignored kinds has no pay
  stated (the reason says so). Hourly is compared at 2,080 hours a year, monthly ("per
  month", "monthly") at x 12 and weekly at x 52, and the reason shows the conversion. When
  several pay ranges remain (location or level tiers) the highest top is judged against
  your floor and the reason says "N pay ranges stated (location or level tiers); judged on
  the highest". A range passes when its top reaches the floor. The currency is read from a
  code or symbol before or after the range or in the line's label ("CAD $120,000",
  "Salary (CAD):", "HK$900,000", "$110,000 to $140,000 AUD"; USD, GBP, EUR, CAD, AUD, NZD,
  SGD, HKD, MXN, INR, JPY and CHF are known); another currency is unknown (no conversion).
  A bare "$" names no currency: it counts as USD only when the location says United States
  (US, USA, a state name, or a state code that ends the location or a part of it, such as
  "Austin, TX" or "OR / WA"; not "Latin America", not "Hybrid OR Remote") and the posting
  does not name one; elsewhere (Australia, Canada, "Toronto, ON", or no location) the currency is
  unstated, so unknown.

- **benefits**: each wanted benefit is its own row. It passes when a line of the posting
  that states benefits (a benefits, other or unheaded line; never responsibilities,
  about-the-company, legal, required or preferred text) names it, or when the board states it as a field (Ashby
  equity); the row quotes the line it rests on, so you can judge a spelling such as
  "Flexible PTO" counted as unlimited PTO. "Equity" counts only with a compensation sense
  (equity grant, compensation or package; stock, stock options, RSUs; "offers equity") or
  as a bare item in a benefits section; "pay equity" and "diversity, equity and inclusion"
  are not equity. It fails when a line rules it out: a negation beside the phrase ("Not
  eligible for equity", "We do not offer unlimited PTO"), or, for unlimited PTO, a fixed
  allowance stated as the allowance ("20 days of vacation", "15 days of PTO per year")
  when no line anywhere in the posting says open PTO. A year-end shutdown or holiday block
  is not an allowance. Unlimited PTO's spellings include "take what you need", "not accrual
  based", "untracked PTO", "discretionary time off", "open time off" and "no set limit".
  Every pass spelling is looked for in the whole posting before any rule-out. Otherwise it
  is unknown: a posting that does not mention pet insurance has not said there is none. A
  catalogue of common spellings ships for unlimited pto, pet insurance, 401k match,
  health insurance, parental leave, equity, learning budget, home office stipend and four
  day week; any other benefit is matched as written.

`jobs discover --intake` sets aside what fails (and unknowns under `drop`), printing each
as `EXCLUDED ... : <reason> [wants]`, and never takes it in; nothing already taken in is
touched. `jobs wants` reports every stored role: each filter's pass / fail / unknown with
its denominator, then the roles it would set aside or flag, with the reason. The unknown
count is the number to watch: it says how far each reader can be trusted on your boards.

## The daily digest: [digest]

`jobs digest` reads every `[sources]` board once and sorts each posting into a bucket, so a
scheduled run each morning shows what went up overnight. Applying early matters: the digest
leads with what is NEW since the last digest and says how old each posting is (`posted`, the
board's own date, where it gives one).

```toml
[digest]
families = [   # the title picks the family; first match wins
  {name = "Security operations", match = ["soc", "incident response", "detection"], prefer = true},
  {name = "Threat intelligence", match = ["threat intel"]},
]
near = ["austin", "texas"]   # a non-remote posting fits when its location holds one of these
exclude = ["product manager", "sales"]   # titles that are never this search
search = ["security"]        # Workday and iCIMS are searched server side, once per word
fresh_days = 14
place_order = ["austin", "remote", "texas"]   # optional: which places you would rather; ranks the top picks
```

| Bucket | When |
|---|---|
| apply first | a `prefer` family, not senior, in a place that fits, `[wants]` not failed |
| stretch | a `prefer` family at a senior level (not management), in a place that fits |
| worth a look | another listed family in a place that fits, or a `prefer` family elsewhere in the US |
| set aside | a `[wants]` filter failed, a management title (director, manager, head of, VP, chief), a posting outside the US, or neither family nor place fits (counted by reason) |

A place fits when the posting is remote and its location says US or nothing beyond "remote",
or when it is not remote and its location holds a `near` word. A remote posting naming another
country does not fit. A title matching no family, or holding an `exclude` word, is outside
your search and only counted.

The digest opens with **Start here**: the five best NEW apply-first postings, and a count of
the rest. Without `place_order` they are newest first; with it, a posting in an earlier place
comes first (`"remote"` stands for a remote posting, any other word is looked for in the
location of one that is not remote).

The digest reads the roles you track (`roles/<slug>/meta.json`). A posting is a tracked role
when its URL is the role's `source_url`, or its id is the role's `job_id` at the same company
(for Workday, the requisition number its `/job/...` path ends with also counts).

| The role's status | In the digest |
|---|---|
| applied, interviewing, offer, rejected, passed, closed | leaves the tables; one line under **Already tracked** ("already applied 03-18") |
| found, scored, tailoring, on-hold | stays in its table, marked "(tracked: scored)"; never a Start-here pick |

A posting that is NOT a tracked role but has the same company and title as one (a repost, or a second
opening under a new id) keeps its row and says so: "(same title as tracked `slug`, already applied
11-10: a different posting)". A pay range the posting states as mistyped (its top more than 8x its
bottom, or above $2,000,000 a year) is shown "as posted; looks mistyped" and reads as unknown against
`pay_min`.

**Follow-ups** lists every role in status `applied` by days since the applied date: from day 7,
check the portal and that the posting is still up; from day 14, send a short note if you have a
recruiter contact; from day 30, the command that closes it as `no_response`. These are
suggestions; nothing is changed for you. "It was in today's listing" is said only when the
posting was read today; a posting not seen is not called gone. A role record that cannot be
read is counted at the top, since a posting may then be one you already track.

It writes `digests/<date>.md` and `digests/seen.json` (the day each posting was first listed:
what "new" means); `--dry-run` prints and writes nothing. A board that did not answer is named
at the top and the exit code is 2: an unreachable board is never "no new jobs". A board missed
on more than one day is lifted above the board count with the day it was first missed and how many
days in a row (`digests/unreached.json`; reaching it again ends the streak). A Workday
or iCIMS listing is searched and paged, so it can be partial; the digest says so, and
`jobs reconcile` never marks a role gone from a partial listing.

Workday targets need the career site beside the org:
`{board = "workday", org = "acme", host = "acme.wd1.myworkdayjobs.com", site = "External"}`.
A Workday search is read to the end of its listing, up to 2,000 postings.

iCIMS targets need the career site's host: `{board = "icims", org = "acme", host = "careers-acme.icims.com"}`.
iCIMS has no public posting API, so its own search page is read (HTML, one paced request per page of
20) to its "Page X of Y", up to 50 pages; a posting's date, location and text come from the schema.org
JobPosting its page embeds, read only for titles in your families.

## Lexicon packs

A pack is a TOML file of categorised terms. Three ship with the package (`web`,
`security`, `data`); one of yours in `HOME/lexicons/<name>.toml` replaces the shipped
pack of the same name, and `[ats] packs = [...]` in `config.toml` picks which are read.

```toml
name = "security"
[categories]
tools = ["splunk", "microsoft sentinel", "crowdstrike"]
frameworks = ["mitre att&ck"]
[aliases]                       # another spelling of a term above: the same skill
"sentinel" = "microsoft sentinel"
"att&ck" = "mitre att&ck"
[extraction]
acronym_noise = ["soc"]         # capitalised words that are not skills
```

An alias counts as its term everywhere: in a posting (`ATT&CK` and `MITRE ATT&CK`
are one term, asked once), on a resume (`k8s` covers a posting's Kubernetes), and in
`facts.md` (`- k8s` under `## Held` holds Kubernetes, for `check`, `check-claims`
and `upskill`). That is the difference from `[ats] equivalence` in `config.toml`,
which maps a term to a *related* one you hold (OpenAPI via REST) and still asks you
to state the term itself. An alias whose term no loaded pack has is skipped with a
warning; a word that is both a term and an alias reads as the term.

The shipped `security` pack (208 terms, 67 aliases) names products and
certifications as postings do (Splunk, Microsoft Sentinel, CrowdStrike, KQL, Sigma
rules, Security+, CySA+), beside functions and frameworks. Most words that are also
ordinary English appear only in an unambiguous form (`elastic security`, `windows
server`, `golang`, `web proxy`, `intrusion detection`, `sigma rules`), so "Six Sigma" or
"unique IDs" read as nothing. A few short words are kept because security postings
use them bare and mean the skill: `sentinel` (Microsoft Sentinel; "Sentinel One" reads
as SentinelOne), `playbooks`, `pam`, `bash`, `rust`, `jira`, `sso`. Outside a security
posting those can misread.
