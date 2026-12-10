# Genesis hand-fixes — checklist for the score (mscz) errors

Bob, 2026-12-08: fixed Genesis 18:9 and 22:13 by hand. The rest are
still to do, and the work is a day's work for a book like Genesis, so
this is a slow, volume-by-volume job. Nothing here changes the data;
it is a tracking sheet for Bob's hand work.

## Verses changed — the list that matters (Bob, 2026-12-09)

- **Genesis 18:9** — 2026-12-08 — dots over אֵלָיו removed in the
  database; verse regenerated from Oracle. Now joins.
- **Genesis 22:13** — 2026-12-08 — hand fix. Now joins.
- **Psalm 102:4** — 2026-12-09 — ASCII hyphen added to the
  syllables; score now 7 words = chapters' 7 rows. Now joins.
  Hebrew top line still wrong (maqaf), music itself right.
- Pending: **Psalm 98:3** — dgmkwd record missing; insert still
  to do in Oracle.
- **Genesis, all done 2026-12-09** — the remaining eleven:
  13:10, 19:38, 22:24, 32:19, 33:1, 33:4, 37:12, 42:27, 45:14,
  45:27, 47:18. Bob: "Genesis is all done."

Sometimes the difference in the music is no more than a stray
hyphen in the lyrics, likely not noticed. Bob will not regenerate
the XML either — anyone who needs the XML will find the music
needs a lot of formatting in a new music program.

## Bob's process, as he described it

1. Look at the mscz file, find the verse, remove the extra confusion
   of words joined by a hyphen that should not be there.
2. Save the score.
3. Generate the SVG images.
4. Rename the images with the batch file.
5. Replace the single image in the EPUB.
6. Later, when the whole volume is done, update the production
   PNG EPUB and the PDF.
7. While doing it, fix the error in the score file by hand too
   (not hard, just manual) — except where regeneration from Oracle
   does the job, see 18:9 below.

Risks at every step are manual errors, so do not run the pipeline
for a volume until its hand fixes are done — no point, the
regenerated JSONs would just carry the old errors again.

## Staging idea (Bob's, to think about)

Leave the corrected SVGs lying around in a folder until all are done
for a given volume, then alter the Python program that replaces
SVGs so it does the replacement in a batch: loop over the folder,
replace each SVG in the EPUB by filename, log every replacement,
keep a backup of the EPUB, and verify the count afterwards.
One batch run and one verification pass, instead of replacing
one image at a time in the EPUB.

## Two different causes — do not confuse them

- **Dots in the database (Genesis 18:9 only, so far).** The dots over
  אֵלָיו made the music algorithm misconstrue the syllabification
  of אֵלָיו אַיֵּה, stretching one score "word" over the zaqef-qatan.
  Bob fixed this one in the database, using Microsoft Word to remove
  the dots, so it will work next time. He is regenerating that one
  verse from the repaired 18:9 in Oracle — he cannot figure the
  score-file change out by hand, and regeneration does it.
- **Programming error in final open syllables (the others).** The
  13-year-old music program joins words when the first word ends
  in an open syllable. Bob doubts this could be fixed without a
  rewrite of that program, which he is not sure he can do safely.
  For these, regeneration would just reproduce the error, so the
  score file has to be fixed by hand, verse by verse.

That is also why the alignment split in the AI Analysis generator
is only a workaround for the analysis: it would let a verse join,
but it would not fix the score, the SVG, the EPUB or the PDF.
The hand fix is the real fix for publication.

## Genesis verses to fix (from join-errors-trace.md)

13 mismatches in Genesis. 12 are score merges (one score word
joining two chapter words); 1 is a score split.

- [x] **Genesis 18:9** — score word 2 joins אליו + איה. Dots case.
  Fixed by Bob 2026-12-08. Database dots removed; verse being
  regenerated from Oracle. **Verified 2026-12-08: regenerated index
  no longer lists it — it now joins.**
- [x] **Genesis 22:13** — score word 5 joins וירא + והנה.
  Fixed by Bob 2026-12-08. **Verified 2026-12-08: regenerated index
  no longer lists it — it now joins.**
- [x] **Genesis 13:10** — score word 5 joins וירא + את. Done 2026-12-09.
- [x] **Genesis 19:38** — score word 3 joins הוא + ילדה. Done 2026-12-09.
- [x] **Genesis 22:24** — score word 6 joins הוא + את. Done 2026-12-09.
- [x] **Genesis 32:19** — score word 5 joins הוא + שלוחה. Done 2026-12-09.
- [x] **Genesis 33:1** — score word 4 joins וירא + והנה. Done 2026-12-09.
- [x] **Genesis 33:4** — score word 8 (last word) joins וישקהו + ויבכו. Done 2026-12-09.
  No boundary marker at all.
- [x] **Genesis 37:12** — score word 4 joins את + צאן (את־צאן,
  maqaf-joined in the Hebrew text). No boundary marker at all.
- [x] **Genesis 42:27** — score word 9 joins וירא + את. Done 2026-12-09.
- [x] **Genesis 45:14** — the odd one out: one chapter word,
  צוארי (word 3), is split across two score words (words 3+4,
  'tsau-' and '-rei'). A split, not a merge.
- [x] **Genesis 45:27** — score word 10 joins וירא + את. Done 2026-12-09.
- [x] **Genesis 47:18** — score word 3 joins ההוא + ויבאו. Done 2026-12-09.

## Regenerated index, verified by Bob 2026-12-08

After fixing 18:9 and 22:13 and regenerating the index (and clearing
the browser cache, which had been showing the old list), the excluded
list on the AI Analysis page is exactly:

Genesis 13:10, 19:38, 22:24, 32:19, 33:1, 33:4, 37:12, 42:27,
45:14, 45:27, 47:18; Psalms 98:3, 102:4.

11 Genesis + 2 Psalms = 13. Genesis 18:9 and 22:13 are gone —
they now join. The hand-fix process works end to end.

## Update 2026-12-09 — Psalm 102:4 now joins

Bob added an ASCII hyphen to the syllables, so the score counts
7 words against the chapters' 7 rows, and confirmed the verse
now joins. The excluded list is now 11 Genesis + Psalms 98:3 = 12.

## Update 2026-12-09 — Genesis is all done

Bob: "Genesis is all done." All 13 Genesis mismatches are now
fixed — 18:9 and 22:13 on 2026-12-08, the remaining eleven on
2026-12-09. Genesis should now have no excluded verses. The
only excluded verse left from the original 15 is Psalms 98:3,
pending its dgmkwd insert in Oracle.

## Not score errors — different track

- Psalm 98:3: the chapters file is missing its last word
  (אלהינו). That is an Oracle chapters fix, not a music fix,
  and is not in this checklist. (Psalm 102:4 was in this class
  but is now fixed — see "Verses changed" above.)
- Psalm 145:13: passes the count check; row 13 repeats row 14's
  analysis. Also an Oracle chapters fix, not music.

## Sequencing

1. Finish the hand fixes for a volume, staging the corrected
   SVGs in a folder.
2. Batch-replace the SVGs in the EPUB, verify.
3. Regenerate the score JSONs for that volume from the fixed
   source, and let Muse check the regenerated JSONs.
4. Only then run the AI Analysis generator / pipeline for that
   volume, and update the PNG EPUB and PDF.
