# Phrases build — verification note

2026-12-10. The phrases feature for the AI Analysis section: per-verse
phrase division in the generator, a Phrase segment filter and a Phrases
column on the page. Work in workspace copies only; nothing committed,
nothing on Bob's PC, no change to the Findings page's "Laws" heading.

## The book count is twelve, not thirteen

The task says "13 books" but lists twelve, and twelve is correct: Bob's
6,838-verse run covers ten books (Genesis, Psalms, Proverbs, Job, Jonah,
Song, Ruth, Lamentations, Qohelet, Esther) plus Exodus and Leviticus.
Verse math: 6,838 + 1,213 (Exodus) + 859 (Leviticus) − 10 mismatches =
8,900. The parent's MEMORY.md entry repeating "13 books" and "8,910"
is the same slip.

## The segment rule (the key research problem)

Candidate rules were tested against `reconciliation_occurrences.json`
(the site's whole-Bible phrase data, 44,752 records) over the 8,899
joining verses in the twelve books (harness:
`phrases-build/research_atnah.py`):

- (a) split the collapsed contour after the first interior A4: 1,861 exact.
- (b) split after the last A4 before the final E4: 1,861 exact.
- (c) split after the **atnah word**, identified by the etnahta accent
  mark (U+0591) in the chapters Hebrew (HTML-unescaped): 8,897 exact.
- (c′) rule (c) refined: etnahta words **excluding any on the last word**
  (an etnahta on the last word is no division — the verse then has no
  subdominant); split after each remaining etnahta word; phrases ending
  at or before the first etnahta word are "approaching", after it
  "returning": **8,898 of 8,899 exact (99.99%)**.

Rule (c′) is what the generator implements (`build_phrases`).

Sole divergence: **Genesis 33:4**. The chapters Hebrew and the score's
`heb_text` both carry etnahta on word 8 ("and kissed him"), so the rule
gives approaching E4 C5 E4 F4 G♯4 A4 + returning [A4 E4]; the
reconciliation data lists a single "Approaching the subdominant"
segment with the whole contour. A diagnostic showed 21 verses have a
single etnahta on the penultimate word and the reconciliation data
splits 20 of them — only 33:4 is unsplit. Treated as a one-verse gap in
the reconciliation data (33:4 was one of the three unmarked Genesis
merges Bob hand-fixed), not a rule failure; documented here, not
special-cased in the code.

Etnahta statistics (joining verses): 1 mark in 8,305 verses, 0 in 590,
2 in 4 verses (Genesis 35:22, Exodus 20:2, Exodus 20:5, Psalms 145:13).
For the two-mark verses the split is after the first etnahta, matching
the reconciliation data; the second etnahta is noted as a further atnah
boundary inside the returning part (Psalm 145:13 is Bob's "two 1-4-1
halves" verse). In Exodus 20:2 and 20:5 the second etnahta is on the
last word and is ignored as a boundary.

Boundaries, in priority order: atnah > ole-veyored > zaqef-qatan.
Ole comes from ornament_name "ole" in the score rows (406 verses,
always one ole word, always before the atnah or in a verse with no
atnah, never on the last word, never sharing a word with etnahta).
Zaqef-qatan comes from ornament_name "zaqef-qatan" (including compound
names such as "zaqef-qatan pazer"). Conflicts are negligible: 3 verses
where zaqef-qatan shares a word with etnahta (atnah wins), 2 where
zaqef-qatan is on the last word (silluq wins). A `--` score row is
assigned to the preceding word, so it stays inside its word's phrase.

## Verification build (new generator, current files)

Work repo `phrases-build/repo/`: Genesis and Psalms score + chapters
JSONs fetched fresh from raw.githubusercontent.com on 2026-12-10; the
other ten books symlinked into `workspace/simhebrew-data/repo` (current
as of the 2026-12-09 tests). **8,899 verses, 11 mismatches.**

Cadence: F4 1,889, A4 635, G♯4 2,512, B4 1,795, F♯4 2,010, C5 37, G4 13,
E 8. Shapes: 1-4-1 7,953, 1-1 540, 1-2-4-1 355, 1-2-1 51. Atnah rate
(1-4-1 + 1-2-4-1) = 8,308/8,899 = **93.4%**. Phrase boundaries: atnah
8,310, silluq 8,899, zaqef-qatan 5,514, ole-veyored 406. Phrases per
verse: 1–7 (383 with 1, 4,831 with 2, 2,088 with 3, 1,209 with 4, 347
with 5, 38 with 6, 3 with 7). Every verse's last phrase is silluq and
every verse's phrase word spans cover all words contiguously.

- **Returning [E4]: 36** — Genesis 8 (1:3, 1:7, 1:9, 1:11, 1:15, 1:24,
  1:30, 27:23), Psalms 17, Proverbs 4, Job 7; **0 from
  Exodus/Leviticus**. (Meta fields `returning_E4` / `no_subdominant_E4`
  carry these counts in the index.)
- **No-subdominant [E4]: 8** — the psalm headings (Psalms 36:1, 44:1,
  47:1, 49:1, 61:1, 69:1, 81:1, 85:1).

### Mismatches (11)

The ten expected one-word merges, all score words = chapter words − 1:
Exodus 2:11, 3:8, 12:15, 12:19, 18:14; Leviticus 11:26, 13:11, 17:11,
23:3, 25:10 — **plus Ruth 3:12** (11 vs 12).

**Deviation from the task's expected 8,900 verses / 10 mismatches:**
Ruth 3:12 appears only because Bob's fix for it (the `)m` placeholder
for אם) is not yet committed to GitHub — the fetched Ruth files still
have 22 rows with the lyrics skipping אם. Once Bob commits, the same
generator should produce 8,900 verses and exactly the ten listed
mismatches. Nothing else differs.

### Back-compatibility (pre-phrases generator, same 12 books)

A pristine pre-phrases generator (`/tmp/gen_orig12.py`, 12 books only)
run on the same work repo also gives 8,899 verses and the same 11
mismatches. Per-verse comparison of the two built indexes
(`phrases-build/verify_build.py`): **0 differences** in cont, cad,
shape, open, genre, ole, first/final word, domains, English, Hebrew,
audio; cadence and shape counts identical; mismatch lists identical.
Only the added `phrases` field and the meta additions differ.

### Reconciliation check from the built index

Concatenating each verse's phrases by context and collapsing, against
`reconciliation_occurrences.json`: **8,898/8,899 exact**, sole
divergence Genesis 33:4 (see above). Spot checks of the first 25
verses with a returning segment: **25/25** match.

### Staged-rules copy

The staging copy (Rule D + lone `-`, staged group_words preserved)
builds **8,909 verses, 1 mismatch** (Ruth 3:12 only — the staged rules
fix the ten merges). Returning [E4] 36, no-subdominant [E4] 8, same as
the unstaged build. Its cadence/shape counts differ slightly from the
unstaged build (F4 1,893 vs 1,889; G♯4 2,518 vs 2,512; 1-4-1 7,963 vs
7,953) — that is the ten newly joined verses themselves, not a phrases
effect.

## The page

Both `ai_analysis.html` copies updated identically (and the package
copy matches):

- New Phrase segment filter: context dropdown (Any / Approaching the
  subdominant / Returning to the tonic / No subdominant), contour text
  input (e.g. `E4`; brackets and extra spaces are stripped), boundary
  dropdown (Any / atnah / ole-veyored / zaqef-qatan / silluq).
- New Phrases column per verse, each phrase as
  `contour (boundary, words a–b)`, e.g.
  `E4 F4 G#4 B4 A4 (atnah, words 1–4) · E4 (silluq, word 5)`. Verses
  without a `phrases` field (older indexes) show `—` and are excluded
  only when a segment filter is active.
- **Filter semantics (important):** context + contour match a
  *segment* — the concatenated, collapsed contour of all phrases in
  that context, as the reconciliation page divides it. Boundary
  matches any phrase in the verse with that accent. An earlier
  phrase-level implementation matched returning + E4 on 60 verses
  (verses with a single returning *phrase* of E4 inside a longer
  returning segment); the segment-level version matches the 36 the
  task specifies.
- Method text now describes phrases, boundaries, and the zaqef-qatan
  note (Masoretic breath division, not a harmonic cadence), and
  replaces "to be reconciled with the site's own phrase division"
  with the verified reconciliation statement (8,898/8,899).
- Summary-box book list is now dynamic from the index meta (was
  hard-coded "(Psalms, Proverbs, Job, Jonah, Song)").
- **Findings box fixed:** it hard-coded "The B4→E4 close never occurs
  in prose (0 of N verses)". With Exodus in the index that is false:
  prose B4 = **3** (Exodus 20:4, 20:9, 20:10 — the Ten Words verses),
  poetry B4 = 1,792 of 4,464. The box now computes the prose and
  poetry B4 counts and refs from the index and words it as a finding.
- The three new filter ids are in the URL-params restore and listener
  lists; table colspans updated 8 → 9.

Page filter logic tested without a browser (`phrases-build/test_page.js`:
the page's own inline script run in a Node vm against the built index):

- returning + E4 → **36**; cadence E → **8**; boundary ole-veyored →
  **406**; boundary zaqef-qatan → **3,485**; no-subdominant + E4 → **8**;
  returning + E4 + Genesis → **8**; no filters → 8,899; bracketed
  input `[ E4 ]` → 36. Old verses without a `phrases` field: segment
  filter excludes them without crashing; no filter includes them.

Zaqef-qatan count reconciled: 3,488 verses carry a zaqef-qatan mark in
the chapters Hebrew; the score carries it (exact or compound ornament)
in the same 3,488 — Exodus 20:4 and 20:9 have it only as compounds
("pazer zaqef-qatan", "zaqef-qatan tsinnor"); the index records a
zaqef-qatan phrase in 3,485, the other three being Exodus 20:2, 20:6,
20:15, where the verse's only zaqef-qatan word is also the atnah word
and atnah wins. All five are Ten Words verses.

## What changed in each file

- `generate_ai_analysis_index.py` (main), `package/generate_ai_analysis_index.py`
  (identical copy), `staging-rules-D/generate_ai_analysis_index.py`
  (same changes, staged `group_words` preserved): BOOKS expanded to
  the twelve books and AUDIO_PROPER to all twelve proper names;
  `build_phrases(items, words, chap)` and `segment_of(phrases, ctx)`
  added; each verse dict gains `phrases`; meta gains `phrase_counts`,
  `returning_E4`, `no_subdominant_E4`, and an expanded note; run
  output prints the phrase boundary counts and the two [E4] counts.
  DEGREE table and all pre-existing fields untouched.
- `ai_analysis.html` and `package/ai_analysis.html` (identical):
  segment filter controls, Phrases column, Method text, dynamic book
  list and dynamic B4 finding in the findings box, URL params, colspans.

## How Bob runs it

Copy the generator and the page into
`C:\Users\Bob\GitHub\SimHebrew-Concordance` and run
`python generate_ai_analysis_index.py`. Check first: set the Phrase
segment filter to context "Returning to the tonic" and contour `E4` —
expect **36 verses**; set the Cadence filter to `E` — expect **8**
(the psalm headings). Once the Ruth 3:12 fix is committed, the build
should read 8,900 verses and 10 mismatches.

## Not verified

- The updated page has **not** been checked in a live browser (no
  browser in this session); the filter logic was tested by running the
  page's own script in Node against the built index. A localhost check
  of the rendered page is still worth doing.
- The work repo's non-Genesis/Psalms books come from the local clone
  (current as of the 2026-12-09 tests), not a fresh GitHub fetch.
- Pre-existing stale note, untouched: the staging copy's "STAGED COPY"
  paragraph still says the package carries the unpatched generator and
  a 6,195-verse index — that was already out of date before this build.
