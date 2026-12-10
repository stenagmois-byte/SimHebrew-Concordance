"""Build ai_analysis_index.json — the verse-level index behind the
AI Analysis page (ai_analysis.html).

Joins the score JSONs (syllable, pitch, ornament) to the chapters JSONs
(Hebrew word, SimHebrew root, English gloss, semantic domain) by the
verified hyphen rule, following the site's own pattern:
accent_sequence_browser.html reads accent_sequence_index.json, built by
generate_accent_sequence_index.py. This index is the same idea for the
word-and-music join.

Per verse it records:
  book, chapter, verse, genre (prose/poetry), contour (pitch tokens
  with octave, repeats collapsed), final cadence (the last distinct
  pitch token before the final E4), phrase shape in Bob's abbreviated
  language, first word and final word (gloss, root, domain), every
  domain in the verse, and the English verse assembled from the word
  glosses.

Phrase shape (Bob's language, musicalterms.html):
  - mid-verse subdominant (A4 in the contour before the final
    note) is the atnah cadence; ole (ornament_name "ole") is the
    ole-veyored cadence on the supertonic.
  - neither  -> (1-1)   colon
  - ole only -> (1-2-1) bi-colon-f#
  - mid-A only -> (1-4-1) bi-colon-A
  - both     -> (1-2-4-1) tri-colon
  This is a first derivation from the JSONs, to be reconciled against
  the site's own phrase division. Psalm 145:13 (the added nun verse,
  DSS/LXX) is one verse with two 1-4-1 halves; verse-level shape here
  is 1-4-1 and the verse is flagged in the notes.

Join problems (Bob's ruling 2026-12-08: do not fix the data by hand;
the analysis must be aware and ignore/correct on the fly):
  - A score row with lyric_syll "--" is an empty lyric in the MusicXML
    (Psalm 27:13) — treated as a word boundary, not a syllable.
  - Chapters rows that merge two words (Psalms 98:3, 102:4) cannot be
    corrected on the fly: the verse is listed in meta.mismatches and
    excluded from the index, not silently dropped.

Usage: run from the repo root (or with --repo <path>). Writes
ai_analysis_index.json into the repo root, next to this script.
The repo is taken to be the folder this script lives in, unless
--repo is given — so it works unchanged on Windows or on Linux.
Currently covers the books whose score + chapters JSONs are fetched
locally: Psalms, Proverbs, Job, Jonah. Extend BOOKS to add a book.
"""

import argparse
import glob
import json
import os
import sys
from collections import Counter

BOOKS = [
    # book name (chapters dir), score dir, book number (menu.js bookSequenceMap),
    # score-file prefix. The prefix matters: several books share one
    # score folder ("The Twelve", "The Five Scrolls"), so globbing the
    # whole folder pools other books' verses onto the same
    # (chapter, verse) keys — e.g. Hosea 14 and Micah 1 land on Jonah,
    # and Ruth/Esther/Lamentations land on the Song. Only the book's
    # own files may be read.
    ("GENESIS", "Genesis", 1, "GENESIS"),
    ("PSALMS", "The Psalms", 27, "PSALMS"),
    ("PROVERBS", "Proverbs", 28, "PROVERBS"),
    ("JOB", "Job", 29, "JOB"),
    ("JONAH", "The Twelve", 19, "JONAH"),
    ("SONG", "The Five Scrolls", 30, "SONG"),
]

# Audio: musicscores/audio/<BOOK>/<Proper>_<chapter>_<verse>.mp3
AUDIO_PROPER = {"GENESIS": "Genesis", "PSALMS": "Psalms", "PROVERBS": "Proverbs", "JOB": "Job",
                "JONAH": "Jonah", "SONG": "Song"}

DEGREE = {"E": 1, "F": 2, "G": 3, "A": 4, "B": 5, "C": 6, "D": 0}


def collapse(items):
    """Collapsed contour as pitch tokens with octave, e.g. E4 G#4 A4.

    Bob's correction 2026-12-08: notes cannot be abbreviated to a
    single upper-case letter — the prose scale is c d e f g A B C, low
    c (C4) distinguished from high C (C5). The contour is therefore
    stored as full pitch tokens (C4, D4, E4, F4/F#4, G4/G#4, A4, B4,
    C5), in the Sublinear-phrases format: [ E4 G#4 A4 G#4 E4 ].
    Repeats are collapsed; accidentals are kept. The final cadence is
    the last distinct pitch token before the final E4.
    """
    out = []
    for it in items:
        note = it["syll_note"]
        if not out or out[-1] != note:
            out.append(note)
    return out


def letters(cont):
    return "".join(n[0] for n in cont)


def group_words(items):
    words, cur = [], []
    for it in items:
        if it["lyric_syll"] == "--":
            if cur:
                words.append(cur)
                cur = []
            continue
        cur.append(it)
        if not it["lyric_syll"].endswith("-"):
            words.append(cur)
            cur = []
    if cur:
        words.append(cur)
    return words


def phrase_shape(cont, has_ole):
    letters_cont = letters(cont)
    mid_a = "A" in letters_cont[1:-1] if len(letters_cont) > 2 else False
    if has_ole and mid_a:
        return "1-2-4-1"
    if has_ole:
        return "1-2-1"
    if mid_a:
        return "1-4-1"
    return "1-1"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=None,
                    help="repo root (default: the folder this script lives in)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    repo = args.repo or os.path.dirname(os.path.abspath(__file__))
    verses, mismatches = [], []
    for book, score_dir, num, prefix in BOOKS:
        scores = {}
        for path in sorted(glob.glob(os.path.join(repo, "musicscores", score_dir, prefix + "_*.json"))):
            data = json.load(open(path, encoding="utf-8"))
            for res in data["results"]:
                for it in res["items"]:
                    scores.setdefault((int(it["chapter_cd"]), int(it["verse_cd"])), []).append(it)
        chapters = {}
        for path in sorted(glob.glob(os.path.join(repo, "chapters", book, "*.json"))):
            for r in json.load(open(path, encoding="utf-8")):
                parts = r["k"].split("_")
                chapters.setdefault((int(parts[1]), int(parts[2])), []).append(r)
        for key in sorted(scores):
            items = scores[key]
            cont = collapse(items)
            if not cont or cont[-1] != "E4":
                mismatches.append({"book": book, "chapter": key[0], "verse": key[1],
                                   "why": "does not end on E4"})
                continue
            words = group_words(items)
            chap = chapters.get(key, [])
            if len(words) != len(chap):
                mismatches.append({"book": book, "chapter": key[0], "verse": key[1],
                                   "why": f"score words {len(words)} != chapter words {len(chap)}"})
                continue
            has_ole = any(it["ornament_name"] == "ole" for it in items)
            ole_n = sum(1 for it in items if it["ornament_name"] == "ole")
            cadence = cont[-2] if len(cont) >= 2 else "E"
            english = " ".join(c["e"] for c in chap).replace(" -- ", " ").strip()
            verses.append({
                "b": num, "c": key[0], "v": key[1],
                "g": "poetry" if items[0].get("poetry") == "1" else "prose",
                "cont": " ".join(cont),
                "cad": cadence,
                "ole": ole_n,
                "shape": phrase_shape(cont, has_ole),
                "open": DEGREE.get(cont[0][0], 0),
                "audio": f"musicscores/audio/{book}/{AUDIO_PROPER[book]}_{key[0]}_{key[1]}.mp3",
                "fw": [chap[0]["e"], chap[0]["r"], chap[0]["d"]],
                "lw": [chap[-1]["e"], chap[-1]["r"], chap[-1]["d"]],
                "dom": sorted({c["d"] for c in chap}),
                "eng": english,
                "heb": [c["h"] for c in chap],
            })
    books = {num: book.title() for book, _, num, _ in BOOKS}
    # Niceties: Jonah not "Jonah" via title is fine; Psalms/Proverbs/Job fine.
    index = {
        "books": {str(k): v for k, v in books.items()},
        "domains": sorted({d for v in verses for d in v["dom"]}),
        "verses": verses,
        "meta": {
            "verses": len(verses),
            "mismatches": mismatches,
            "cadence_counts": dict(Counter(v["cad"] for v in verses)),
            "shape_counts": dict(Counter(v["shape"] for v in verses)),
            "note": "Contour = pitch tokens of the verse (C4, D4, E4, F4/F#4, "
                    "G4/G#4, A4, B4, C5), repeats collapsed — the site's word "
                    "for the collapsed contour is contour, or shape. Low c "
                    "is C4, high C is C5; notes above C5 occur only with a "
                    "few ornaments and are never recitation notes. "
                    "Final cadence = last distinct pitch before the final E4. "
                    "Phrase shape derived from ole + mid-verse A; see generator header. "
                    "Psalm 145:13 is one verse (mem + nun, DSS/LXX) with two 1-4-1 halves.",
        },
    }
    out = args.out or os.path.join(repo, "ai_analysis_index.json")
    json.dump(index, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"{len(verses)} verses, {len(mismatches)} mismatches -> {out}")
    print("cadence:", index["meta"]["cadence_counts"])
    print("shapes:", index["meta"]["shape_counts"])
    for m in mismatches:
        print("mismatch:", m)


if __name__ == "__main__":
    main()
