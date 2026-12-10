# AI Analysis section — design and prototype (2026-12-08)

Bob's brief: the joined word-and-music data needs to be visible on the
GitHub site, in an AI analysis section with filters by book, cadence
structure, and word/phrase subdomain — combining filters that currently
exist only separately (phrase, domain, book, chapter).

## What was built (prototype, not yet on the site)

Files in `workspace/goals/te-amim-contour-theory/files/ai-analysis/`:

- `generate_ai_analysis_index.py` — builds the verse-level index from
  the score JSONs + chapters JSONs in the local repo clone. Follows the
  site's own pattern: `accent_sequence_browser.html` reads
  `accent_sequence_index.json`, built by `generate_accent_sequence_index.py`.
- `ai_analysis_index.json` — 4,558 verses, 3.0 MB. Psalms, Proverbs,
  Job, Jonah (the books fetched so far).
- `ai_analysis.html` — the page. Same look as the Accent Sequence
  Browser: `qstyles.css`, `menu.js`, filter bar, paginated table,
  shareable URL parameters.

Nothing has been copied into the repo or pushed to GitHub. The prototype
lives on Muse's computer; Bob decides whether and when it goes live.

## What each verse carries

Book, chapter, verse, genre (prose/poetry), collapsed contour (pitch
letters only, accidentals stripped), final cadence (last distinct pitch
before the final E), phrase shape in Bob's language, opening scale
degree, first word and final word (gloss, SimHebrew root, domain), every
domain in the verse, the English verse assembled from the word glosses,
and the Hebrew words.

## Filters (all combinable — that is the point)

Book · Genre (prose/poetry) · Final cadence (B→E, F→E, A→E, G→E, C→E,
E only) · Phrase shape (1-1, 1-2-1, 1-4-1, 1-2-4-1) · Domain, with a
scope choice: any word in the verse / first word / final word ·
Search by reference, gloss, root, or Hebrew word. Results show the
contour, cadence, shape, first and final word, and the English verse,
with a link to the chapter page. A findings panel states the verified
counts (B→E never in prose; selah 56/69; "his kindness" 33/33) and
invites the reader to check them against the verses.

## Phrase shape — derivation and its limit

Shape is derived from the JSONs: ole present (ornament "ole") is the
ole-veyored cadence; a mid-verse A in the collapsed contour is the
atnah cadence. Neither → (1-1); ole only → (1-2-1); mid-A only →
(1-4-1); both → (1-2-4-1). Distribution over the 4,558 verses:
1-4-1 3,947; 1-2-4-1 354; 1-1 206; 1-2-1 51. The dominance of 1-4-1
is consistent with atnah occurring in ~93% of verses
(The-accents.html), but this derivation must be reconciled against the
site's own phrase division before it is presented as the site's
phrase structure. The page says so in its method note.

## Join problems, handled on the page

Psalms 98:3 and 102:4 are excluded and listed in the page footer, not
silently dropped. Psalm 27:13 joins via the "--"-as-boundary rule.
Psalm 145:13 is flagged in the method note: one verse, mem + nun,
two 1-4-1 halves.

## Decisions for Bob — answered 2026-12-08

1. Title: **AI Analysis**, subtitle **Words and Music**.
2. Coverage: Genesis plus poetry (Psalms, Proverbs, Job) plus the Song and Jonah —
   6,195 verses. The Song is flagged as prose in the data and its
   cadences behave as prose cadences (final step only F4→E4 or G♯4→E4),
   which strengthens the prose laws: 1,733 prose verses, B4→E4 0, F→A4 anywhere 0.
   Genesis denies the old Law 4 ("prose never closes A4→E4"): 21 Genesis verses
   close A4→E4, clustered in Genesis 1 (7) and the genealogy (Genesis 5: 8, 9:29).
   F→A anywhere 0.
3. Findings: a subpage, `ai_analysis_findings.html` — the Findings
   page, with verse MP3 players and links back to filtered views.
   The main page keeps a short findings panel pointing to it.
   Findings vs laws (Bob 2026-12-08): findings are observations that
   may differ from book to book, and such differences may reveal
   something about authorship; laws are things that never happen in
   a particular genre, distinguishing groups of accents below or
   above the text, some of which occur only in one genre.
4. Publishing: Muse cannot write to Bob's PC or push to GitHub.
   The package in `ai-analysis/package/` is ready to copy into
   `C:\Users\Bob\GitHub\SimHebrew-Concordance` (repo root) — four
   files plus `README-PACKAGE.md`, a Menu Map snippet, a menu.js
   button snippet, and a catalog entry. Bob tests on localhost
   first (`python -m http.server 8000`, open
   `http://localhost:8000/ai_analysis.html` in Chrome); Muse in
   Chrome can reach that localhost page when the message comes from
   that Chrome.
5. Terminology, per Bob: notes are never abbreviated to a single
   upper-case letter — the prose scale is c d e f g A B C, low c is
   C4, high C is C5; contours are pitch tokens, e.g.
   [ E4 G♯4 A4 G♯4 E4 ]. A contour is called a contour, or shape,
   on the site (sometimes motif). Ornaments produce melismas rather
   than motifs (though they signal to each other within stories too).
6. Findings and laws, all computed live from the index on
   `ai_analysis_findings.html` (nothing typed in by hand). Findings:
   B4→E4 rate by book; selah; "his kindness"; Job speech; Jonah 2:9;
   the A4→E4 close in prose (21 Genesis verses — this was Law 4
   until Genesis denied it); how prose closes, book by book. Laws:
   (1) every verse ends on the tonic; (2) prose never closes B4→E4;
   (3) prose never uses F→A4; (4) ole occurs only in poetry
   (0 ole syllables in prose, 405 in poetry). Plus the Psalm 145:13
   note. Attribution note on the page: some laws may already be
   known in the Hebrew tradition; they were discovered here through
   Haïk-Vantoura's key.
