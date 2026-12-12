# Intercadence filters — build note

Built 2026-12-11 on Bob's go-ahead ("Build it into your page for me
to install"), following his rulings the same day: intercadence
segments are the unit (previous cadence degree → boundary degree;
atnah 4, ole-veyored 2, silluq 1 at the verse end only); zaqef-qatan
is breathing, not a cadence; no 4-4 segment — a second atnah is an
ornament resolving to E4, with the exceptions discoverable; filters
constrain each other, impossible options greyed out, clear-filters
as safety net; domain filter grouped under the seven top-level
domains, "label · PARENT"; "Psalm" accepted as well as "Psalms".

## What changed

Generator (`generate_ai_analysis_index.py`, package copy identical,
staging-rules-D copy same changes with its staged `group_words`
preserved):

- Per verse, in addition to every pre-existing field (unchanged):
  `seg` (intercadence segment types in order, e.g. `["1-4","4-1"]`),
  `segc` (segment contours, parallel), `etnahta` (count of etnahta
  marks U+0591 in the verse's Hebrew: 0, 1 or 2).
- Segments derive from the phrases by merging zaqef-qatan phrases
  back in and merging a second atnah into the returning segment.
  Possible types: 1-4, 4-1, 1-1, 1-2, 2-4, 2-1. Never 4-4.
- Meta gains `segment_counts` (verses containing each type) and
  `domains` hierarchy (`parents` in order, `parent_of` per
  subdomain present). The subdomain→parent map (107 subdomains,
  7 parents) is embedded in the generator as a constant extracted
  from `domains.json`, with a comment on refreshing it; the
  generator does not read the 50MB export at runtime.
- Run output prints the segment counts alongside the existing lines.

Page (`ai_analysis.html`, package copy identical):

- The Phrase segment filter (context / contour / boundary) is
  replaced by: Intercadence segment dropdown (Any, 1-4, 4-1, 1-1,
  1-2, 2-4, 2-1), First note dropdown (c d e f f♯ g g♯ B C),
  Segment contour text input (brackets/spaces stripped; with a
  segment type chosen, contour and type must match the same
  segment), and a Two atnahs checkbox (etnahta == 2).
- Choosing a book forces its genre and disables the genre select;
  only Job (and All books) leaves the choice. Cadence, shape,
  segment and first-note options that cannot occur are greyed out,
  not hidden — data-driven from the loaded index when a book is
  chosen (so Exodus keeps its three Ten Words B4 cadences), by
  genre rules otherwise. A selection that becomes impossible is
  reset rather than left to return nothing.
- Domain dropdown grouped under the seven parents with optgroups,
  options "label · PARENT"; falls back to a flat list if the index
  meta has no hierarchy.
- Clear filters button resets every filter.
- Search: "Psalm 136:1" and "Psalms 136:1" both find the verse
  (exact reference, not 136:10–19); a bare "Psalm" finds the book.
- Phrases column shows intercadence segments, e.g. Genesis 1:3
  `1-4: E4 F4 G#4 B4 A4 (atnah, words 1–4) · 4-1: E4 (silluq,
  words 5–6)`. Zaqef-qatan divisions are marked ¦ inside a segment;
  two-atnah verses are prefixed ‡ and the second atnah marked †
  where it falls, e.g. Genesis 35:22 `‡ two atnahs · 1-4: E4 C5 B4
  ¦ B4 ¦ B4 G#4 B4 A4 (atnah, words 1–12) · 4-1: A4 G#4 E4† F4 E4
  G#4 F4 E4 (silluq, words 13–19; † second atnah ornament)`.
- Method text rewritten in Bob's terms (harmonic structure between
  cadences; only verse-end silluq cadences, internal E4 is phrase;
  zaqef-qatan breathing; second atnah an ornament, exceptions
  discoverable). Wording is his to alter.
- URL parameters updated to the new filter ids; old parameters are
  ignored without crashing. Verses from an older index (no
  seg/segc/etnahta) are excluded under segment/contour/two-atnah
  filters and included otherwise.

`ai_analysis_findings.html` untouched, "Laws" heading included.
BOOKS, AUDIO_PROPER, DEGREE and every pre-existing index field
preserved exactly.

## Verification

Index rebuilt with the updated generator from the phrases-build work
repo (`phrases-build/repo`) to
`phrases-build/ai_analysis_index_12books_intercadence.json`:
8,899 verses, 11 mismatches, as before. Back-compatibility: every
pre-existing per-verse field identical to the pre-change build
(0 differences); cadence/shape/phrase counts, returning [E4] 36,
no-subdominant [E4] 8, and the mismatch list all unchanged.

Counts verified (verses containing): segment 1-4 → 7,953;
4-1 → 8,308; 1-1 → 540; 1-2 → 406; 2-4 → 355; 2-1 → 51.
Total segments 17,613; no 4-4 anywhere. First note: c → 13,
d → 22, f♯ → 53, g♯ → 17 (prose c13 d22 e4114 f37 g♯17 B130 C102;
poetry e3264 f♯53 g670 B232 C245 — poetry never opens on d).
Two atnahs → exactly 4: Genesis 35:22, Exodus 20:2, Exodus 20:5,
Psalms 145:13. Segment contour E4 → 46 verses (36 as 4-1, 8 as
1-1, and 2 as 1-2 — Psalms 2:7 and Job 21:33, where the
ole-veyored segment is just the tonic; the 44 figure first quoted
missed those two). E4 + 4-1 → 36; E4 + 1-1 → 8. Cadence E → 8,
unchanged.

Page filter logic tested without a browser (Node vm harness,
`intercadence-build/test_page.js`, all checks passed): the counts
above; book→genre forcing (Psalms forces poetry and greys F4/G♯4
cadences; Job leaves the choice, Job prose enables only F4/G♯4
cadences; Exodus forces prose but B4 stays enabled); genre-level
greying (prose disables B4/F♯4/G4/C5/E cadences, supertonic shapes
and segments, f♯/g first notes; poetry disables F4/G♯4 cadences,
c/d/f/g♯ first notes); incompatible selection reset; clear-filters
reset; "Psalm" search; old-index robustness; Genesis 1:3, Genesis
35:22 and Psalms 145:13 display text. The staged generator also
runs clean (8,909 verses, 1 mismatch on this snapshot).

One data note: the subdomain "Star" (Job 9:9, 38:31, 38:32) occurs
in the chapters data but not in `domains.json`, so it has no parent
in the map and shows ungrouped at the end of the domain list rather
than under a guessed parent.

Not verified: the page has not been checked in a live browser; a
localhost render check is still worth doing once installed.

## What Bob checks after installing

Copy `generate_ai_analysis_index.py` and `ai_analysis.html` into
the repo, run `python generate_ai_analysis_index.py`, then:

- Intercadence segment 2-4 → 355 verses.
- First note c → 13 verses.
- Two atnahs ticked → 4 verses.
- Clear filters → back to the full set.
- Book Psalms → genre locks to Poetry; book Job → genre stays a
  choice.

Caveats: the verification snapshot predates Bob's latest commit
(Ruth reads 84 verses here, not 85; Leviticus 854), so prose
counts will shift slightly on his rerun; the poetry books are
complete in the index, so poetry counts stand. Nothing committed,
nothing sent to Bob's PC.
