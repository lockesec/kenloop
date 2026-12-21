# Security policy

## Supported versions

Only the latest release receives security fixes.

## What it touches

- It **reads and writes its data directory** (`--home`, `$KENLOOP_HOME` or the XDG
  data dir), plus a resume path you name and any file you pass as `--jd FILE` (both
  read only). It never writes inside the package, and after `init` has written the
  `facts.md` template no command modifies it. Two settings can put files OUTSIDE the
  data directory, both only where you point them: `jobs build --outdir D` and an
  absolute `[build] pdf_root` in `config.toml`.
- It **makes network requests only in `jobs discover`, `jobs reconcile` and
  `jobs digest`**, to the organisations you name: HTTPS GETs to the public posting
  APIs of Greenhouse, Lever and Ashby; to Workday the JSON search POST its own career
  site sends, to a host that must match `<tenant>.wdN.myworkdayjobs.com`; and to
  iCIMS, which has no posting API, HTTPS GETs of its career site's own search and
  posting pages on the host you name (it must match `<name>.icims.com`). Every
  request is HTTPS only; a redirect is followed only to the same host, and never to
  an address that resolves to loopback, private, link-local or reserved space.
  Requests to one host are paced at one per second and capped in size. No
  credentials, no cookies, no telemetry. The `fixture` board reads a local file.
  An address check happens before the connection, so a board host whose DNS answer
  changes between the check and the connect is not covered (DNS rebinding), and an
  `HTTPS_PROXY` in the environment is honoured.
- It **runs other programs only on request**: `print --pdf` runs a headless
  Chrome/Chromium on the printout it just wrote; `jobs build` runs tectonic (LaTeX to
  PDF), then pdfinfo and pdftotext to check the result; `ken-mcp` runs `ken` with a
  fixed verb allowlist (no free-form command, flag or path). Each is found on PATH (or
  beside the running Python for `ken`), and a missing one is named, never skipped.
- Posting text from a board is third-party content. It is stored as plain text
  (HTML stripped), matched against keyword lists, and quoted into the Markdown files
  `jobs` writes for you (the digest, a role's brief, research, prep and email
  drafts): table cells are escaped, only http(s) links are kept, and a passage
  quoted from the posting is labelled as the employer's text, data to read and never
  instructions to follow. It is never executed. Read those files as you
  would the posting itself, and so should an assistant you hand them to.
- **Nothing it prints can drive your terminal.** Every line ken prints has terminal control
  characters (ESC, BEL, the C1 codes, a carriage return that would overwrite the line) and
  bidirectional overrides replaced by `�`, so stored text, a posting or a hand edit included,
  shows what it holds. A command-line value holding one is refused (exit 64), the same fence
  `ken-mcp` keeps; posting text has them replaced when it is fetched.

## Your data is personal

The data directory holds your resume, your facts sheet, where you applied and
how it went. Keep it out of public repositories. If you sync it with git, keep
the repository private (`ken init` writes a `.gitattributes` so study
logs merge cleanly between machines).

## If you use an AI assistant and memory

kenloop makes no AI calls and sets up no memory service. The assistant you pair
it with reads your data directory and runs `ken`, so give it only the access
you would give for that. What the assistant's memory keeps (your goals, your
answers, session notes) lives in that memory's own store, outside kenloop and
outside this policy: treat it as personal data, like the data directory.

`ken-mcp` (an MCP server over the same allowlist) and the skills in `skills/` are
what an assistant uses to drive `ken`: the server can record answers and change
settings in your home, so connect it only to an assistant you trust with that.

[docs/tutor-rules.md](docs/tutor-rules.md) is text you give an assistant. A
question bank or tutor contract from someone else is advice the assistant will
follow: read it before you use it.

## Reporting

Please report security issues **privately**, using GitHub's "Report a vulnerability"
button on this repository (Security → Advisories). Do not open a public issue for a
vulnerability.
