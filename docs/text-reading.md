# How text is read: disguised words and Markdown

Every check that matches a term (the claim check, `doctor`'s resume scan, a posting's terms) first
reads the text the same way. This file is that reading; what it is used for is in the
[trust rules](trust-rules.md) and [the job search](jobs.md).

## Disguised words

**What is stripped, and what the disguise rule checks.** Before anything is matched,
in the facts sheet, the resume and the posting alike:

1. Every Default_Ignorable_Code_Point character is removed (the ranges are written out
   from DerivedCoreProperties of Unicode 15.1, because Python has no property API):
   soft hyphen, combining grapheme joiner U+034F, zero-width and bidi controls, word
   joiner and invisible operators, the Hangul fillers U+115F, U+1160, U+3164 and U+FFA0,
   Mongolian and other variation selectors (U+FE00 to U+FE0F, U+E0100 to U+E01EF), tag
   characters, the byte-order mark. U+2800 (braille blank) is removed as well. Trademark
   marks (the trademark, registered, copyright, service-mark and sound-recording-copyright
   signs) are removed before NFKC, which would otherwise turn the trademark sign into the letters "TM"
   and glue them to the word. Then NFKC is applied (full-width and compatibility forms
   become plain). A skill written with any of the removed characters inside it
   (`Doc<U+034F>ker`) is therefore read as the plain skill, and held or not held like it.
2. **How a term is matched.** A term of several words is found however its words are joined: by
   a space, by an ASCII hyphen, U+2010 to U+2015, the minus sign U+2212, U+FE58, U+FE63 or U+FF0D,
   or by a slash with or without spaces round it. `rate limiting` is found in `rate-limiting`,
   `Rate‑Limiting` (U+2011), `Rate–Limiting`; `ci/cd` in `CI / CD`, `CI–CD` and `CI CD`; `nist 800-53`
   in `NIST 800 53`. A soft hyphen (U+00AD) is read both ways: removed (`Dock<U+00AD>er` is `Docker`)
   and as a space (`Load<U+00AD>Balancing` is `load balancing`). Nothing else joins words: `ratelimiting`,
   `rate_limiting` and `Open ID Connect` (the lexicon lists `openid connect` only) do not match.
   **Words are joined on one line only.** The joining white space is horizontal: a space, a tab, a
   no-break space or another Zs space (two spaces or a tab between the words are fine). A line break
   (LF, CR, VT, FF, NEL, U+2028, U+2029 and the C0 separators), a list item, a paragraph or a Held
   block never joins words: `- Cloud` / `- Security` does not hold `cloud security`, `Built rate`, a
   blank line and `limiting` does not state `rate limiting`, and `machine` / `- learning` is two
   things. In `facts.md` every Held block is matched on its own (the blocks are joined by a blank line
   for speed, which no match crosses), and the hard-wrapped lines of ONE item are separate lines too.
   The one exception is **end-of-line hyphenation, which is allowed**: a word that ends the line with a
   hyphen glued to it (ASCII `-`, U+2010, U+2011, or the small and full-width hyphen-minus U+FE63 and
   U+FF0D, which NFKC folds to `-`; an en or em dash or a slash at the end of a line is not
   hyphenation), then any line break (LF, CRLF, CR, VT, FF, NEL, the C0 separators, U+2028, U+2029),
   then the next word (`machine-` then `learning`), reads as `machine-learning`, so it states
   `machine learning`, because a hard-wrapped paragraph breaks words that way. Invisible characters
   between the word and the hyphen, and white space or invisible characters on either side of the
   break (an indent, a tab, a no-break space, a zero-width or bidi mark, a soft hyphen), do not
   matter; a space before the hyphen, a bullet marker or a blank line after it breaks the join. ONE
   function applies this rule to the raw text before anything else, and both the matcher and the
   disguise check (rule 3) call it, so the two read a wrap the same way (a `-` bullet directly after a hyphen-ended line is read
   as part of the wrap by the disguise check, which can only add a report): `rate-` then an indented
   `lim<Cyrillic i>ting` is reported as a disguise of `rate limiting`. In a Markdown or text resume a phrase hard-wrapped at a plain space
   (`rate` / `limiting` on two lines) is two words, not one phrase.
   Structure in other formats is a line break too: in a posting's HTML, block tags (`<li>`, `<p>`,
   `<br>`, `<div>`, headings, table cells and rows, `<center>`, `<form>`, `<fieldset>`, `<caption>`,
   `<body>` and the other elements a browser lays out as blocks) separate lines while inline tags
   (`<b>`, `<a>`, a custom element such as `<td-x>`) are a space, and a line break in the markup
   source (LF, CRLF or CR) is a space, except inside `<pre>` and
   `<textarea>`, which keep their lines. Comments, declarations and the bodies of `<script>`,
   `<style>` and `<template>` are dropped (an unclosed one hides the rest, as in a browser). A
   posting with no block tag is plain text: it keeps its lines, only common inline tags (`<b>`,
   `<a>`, `<span>`, ...) are removed from it, and any other `<word>` (`List<String>`) is text; a `<`
   that starts no tag (`<3 years`) is text. In a LaTeX resume (LF, CRLF or CR line endings) a single
   line break is a space and a blank line a paragraph break, as LaTeX reads them; `\item`, `\par`,
   `\section` and the other sectioning commands, `\begin`/`\end`, `\newline`, `\break`, the vertical
   skips, two backslashes, a table cell `&`, and the common template item macros (`\cvitem`,
   `\cvlistitem`, `\cventry`, `\resumeItem`, `\resumeSubItem`, `\resumeSubheading`, `\skillitem`,
   `\entry`, ...) separate lines, and each argument of such a command stands on a line of its own
   (`\section*{Python}Rate` reads `Python`, then `Rate`); inline formatting
   (`\textbf{rate} limiting`) does not separate. A soft-hyphen text is read in two readings (removed, and as a space) that are kept
   apart, so no term is matched across them. Cost: the disguise windows read as many consecutive words
   as the longest lexicon term has, so a term longer than 8 words is skipped with a named warning when
   the lexicon is loaded.
   The same rule decides held-or-not in `facts.md`. A qualifier word written with a look-alike letter
   or a combining mark (`(l<Cyrillic e>arning)`, `(p<U+0332>lanned)`) is read as the plain word.
3. **The disguise rule (`suspicious-characters`). One rule.** The text is split on whitespace.
   Each token is examined in these readings, and nothing else:
   (a) whole, and whole without the punctuation at its two ends;
   (b) split into parts at every character that is ASCII punctuation or a symbol, or a Unicode
   punctuation, symbol or separator character (`P*`, `S*`, `Z*`) that is not a look-alike letter,
   does not expand to a letter or digit under NFKC (the numero sign) and is not a superscript,
   subscript or fraction form. So `Docker-based`, `Skills:Docker`, `Docker&Redis`, `Docker+Redis`,
   `Docker_Redis`, `Docker.io`, `Docker(Redis)`, an em or en dash, an ellipsis, a full-width comma
   and the ideographic comma all give `Docker` as a part. A private-use character (a Word
   symbol bullet, U+F0B7) and NEL or another C1 control are separators too, so at a word's end they
   are not a disguise (inside a word they still are: the whole-word reading drops them);
   (c) with a curly or ASCII possessive `'s` removed (`Docker's`, `Docker’s`, `Docker′s`, `Docker´s`);
   (d) for a lexicon term of several words, every run of 2 up to that many consecutive words (the
   longest term's word count; a word that is only a dash or a slash is not counted), joined by a
   space and read whole, without the punctuation at its ends, and possessive-free. So
   `Rate Limit<Cyrillic i>ng` is reported as `rate limiting`; words further apart, or on another line,
   are not a window. A soft hyphen is also read as a space here (`Load<U+00AD>Balanc<Cyrillic i>ng`).
   Parts and the possessive-free form only ADD readings; the whole-word reading is never dropped.
   Each reading is rewritten: NFKC (full-width forms and ligatures become plain), invisible,
   format and control characters removed, accents and combining marks removed, curly apostrophes
   read as `'`, and the fixed table of look-alike letters (Cyrillic including a few lower-case
   ones such as к, г, т, м, н, в and the palochka, Greek including the lunate sigma, some Cherokee
   capitals, Armenian, dotless i, o with stroke, a few hooked or small-capital Latin letters, a few
   symbols drawn like a letter such as the element-of sign, the division slash) mapped to the Latin
   letter. A hyphen-like character (U+2010 to U+2015, U+2212, U+FE58, U+FE63, U+FF0D) is a joiner:
   it is read as a hyphen in the whole-word reading and compared like an ASCII one, never silently
   removed, so `Java‑Script`, `Web–Sockets`, `Open‑API` and `Post‑greSQL` (fragments of a one-word
   term) are clean, like `Java-Script`. In the whole-word reading (not in a part, which holds no
   punctuation) any other non-ASCII punctuation or symbol character inside the word, and a
   superscript, subscript, ordinal or fraction form (`Docker⁺`, `Docker¹`, `Docker²`, `Dockerª`, `Docker½`), is also dropped, as is the
   numero sign.
   A reading is **altered** only if that result differs from the NFKC form of the same reading.
   An altered reading that equals a lexicon term **exactly** (ignoring case, one plural `s`
   tolerated) is a `suspicious-characters` finding, whether or not you hold the term. An
   unaltered reading never is: `ﬁrewalls,`, `ＡＷＳ.`, `Python’s`, `(ﬁrewalls)`, `“Docker”` and
   `Docker…` are ordinary text, read as `firewalls`, `aws`, `python` and `docker` like any other
   word. A combining mark drawn over or around a letter (a stroke, solidus, tilde, ring or
   parentheses overlay such as U+0334 to U+0338, U+20D2, U+20D3, or an enclosing circle, square or
   sign such as U+20DD and U+0488) is a disguise, not an accent, even in a term of three letters
   (`S<U+0336>QL`). Examples that are reported: `Dock` with a Cyrillic e (alone, or in
   `Dock<Cyrillic e>r-based`, `Skills:Dock<Cyrillic e>r`, `Dock<Cyrillic e>r…Redis`),
   `Dock·er` (the middle dot is dropped from the whole-word reading, so one word is
   `Docker`), `Dock` + the element-of sign + `r`, `CI` + division slash + `CD`, `Docker⁺`,
   `Docker№`, `Docker¹`, a bell character inside `Docker`, a word written wholly in Cyrillic
   look-alikes that spells `TCP`, `S<U+0336>QL`, `S<U+20DD>QL`.
   There is never a fuzzy or subsequence match, and two limits keep ordinary text clean:
   a one-letter term (such as `r`) is only ever matched as a whole token (`R&D`, `Ré` and
   `Ŕ` are not `r`), and a term of three letters or fewer is not reported on an accent
   alone. In `check-claims` a finding exits 1. `jobs check` applies the same rule to the
   resume (exit 1, the coverage report is still written) and to the posting, where it
   prints `WARNING suspicious-characters (posting)` and does not change the exit code: the
   posting is third-party text you cannot retype. `doctor` reports a disguised word in the
   resume of a checked role as a finding, so it does not say CLEAN while `check-claims`
   exits 1 (see "Which resumes `doctor` scans" in [commands](commands.md#which-resumes-doctor-scans)). A message quotes
   the word cut at 80 characters.
   A LaTeX resume is read best-effort, with a warning on every read: comments and commands are
   removed (see Known limits). Two backslashes, list items,
   sectioning commands, `\par` and table cells are line breaks (see rule 1), an empty group `{}`
   prints nothing, a group glued to a word (`\textbf{Dock}er`, `Dock{}er`) reads as one word, and
   `\_` stays an underscore (`rate\_limiting` is not `rate limiting`).
4. A line under `## Held` that spells a skill with such characters (`- Dock<Cyrillic e>r`)
   does not hold it: `check-claims` reports the resume term as a `contradiction` naming
   that line and the code points, and `jobs check` gives the same cause.

What the rule does and does not catch. It catches a lexicon term (from your packs) written
as a whitespace-separated word, or a part of one between punctuation, with characters in it that
the rewrite above removes or maps. It does not catch: a word that is not rewritten into an exact term (a misspelling,
`Dockr`, or a letter missing); a look-alike character that is not in the table (the table is
a list, not a complete Unicode confusables set); a multiword term split over words further apart
than its own word count, or glued to
a neighbouring word or to Chinese, Japanese or Korean text (`熟悉Docker部署` is one word that
is not examined); a skill outside your packs, or a name (`--acronyms` adds capitalised
acronyms and names to the terms checked, not to this rule); a term that is a
word in another language once an accent is removed, only because it is one: ordinary words such as
`São Paulo`, `Łódź`, `Ödön`, `été`, `está`, `así`, `Zürich`, `café`, `Straße`, `Москва`
are clean because they do not spell a term. A word that does equal a term of four or more letters once its
accents are removed is reported even when innocent (`régression` is the term `regression`, `azuré` is
`azure`); retype it without the accent. The rule runs on lexicon
terms; it does not establish that anything else on the resume is true.

This is a list of phrasings, not language understanding, and it can miss yours.
That is why it is only a tripwire: the structure, not the wording, keeps an
unheld skill off a resume. The tool trusts what you file under Held; it checks
structure, not truth.

Known limits of the Markdown reading (a full parser would be needed): an indented
code block is read as text unless it is a setext title candidate, a code span that
continues over several lines is not recognised, and link reference definitions,
HTML blocks other than comments, and tables are read as plain text.
