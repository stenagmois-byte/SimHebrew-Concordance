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
  glosses. It also records intercadence segments (seg, with contours
  segc) and the verse's etnahta count — see build_segments. It also records phrases: the verse divided as the site
  divides it (see build_phrases) — each phrase with its boundary
  accent, its collapsed contour, its context relative to the
  subdominant, and the word span it covers.

Phrase shape (Bob's language, musicalterms.html):
  - mid-verse subdominant (A4 in the contour before the final
    note) is the atnah cadence; ole (ornament_name "ole") is the
    ole-veyored cadence on the supertonic.
  - neither  -> (1-1)   colon
  - ole only -> (1-2-1) bi-colon-f#
  - mid-A only -> (1-4-1) bi-colon-A
  - both     -> (1-2-4-1) tri-colon
  This is a first derivation from the JSONs, reconciled against the
  site's own phrase division (reconciliation_occurrences.json): the
  phrases recorded per verse (see build_phrases) reproduce the
  site's segments — 8,898 of 8,899 verses in the twelve books match
  exactly, the one divergence being Genesis 33:4, where the site
  lists a single "Approaching the subdominant" segment and the
  etnahta rule gives approaching + returning [A4 E4]. Psalm 145:13
  (the added nun verse, DSS/LXX) is one verse with two 1-4-1 halves;
  verse-level shape here is 1-4-1 and the verse is flagged in the notes.

Join problems (Bob's ruling 2026-12-08: do not fix the data by hand;
the analysis must be aware and ignore/correct on the fly):
  - A score row with lyric_syll "--" is an empty lyric in the MusicXML
    (Psalm 27:13) — treated as a word boundary, not a syllable.
  - Chapters rows that merge two words (Psalms 98:3, 102:4) cannot be
    corrected on the fly: the verse is listed in meta.mismatches as
    pending review and left out of the index for now.

Usage: run from the repo root (or with --repo <path>). Writes
ai_analysis_index.json into the repo root, next to this script.
The repo is taken to be the folder this script lives in, unless
--repo is given — so it works unchanged on Windows or on Linux.
Covers twelve books: Genesis, Exodus, Leviticus, Psalms, Proverbs,
Job, Jonah, Song, Ruth, Lamentations, Qohelet, Esther.
"""

import argparse
import glob
import html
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
    # own files may be read. Ordered by book number.
    ("GENESIS", "Genesis", 1, "GENESIS"),
    ("EXODUS", "Exodus", 2, "EXODUS"),
    ("LEVITICUS", "Leviticus", 3, "LEVITICUS"),
    ("NUMBERS", "Numbers", 4, "NUMBERS"),
    ("DEUTERONOMY", "Deuteronomy", 5, "DEUTERONOMY"),
    ("JOSHUA", "Joshua-Judges", 6, "JOSHUA"),
    ("JUDGES", "Joshua-Judges", 7, "JUDGES"),
    ("1_SAMUEL", "Samuel", 8, "1_SAMUEL"),
    ("2_SAMUEL", "Samuel", 9, "2_SAMUEL"),
    ("1_KINGS", "Kings", 10, "1_KINGS"),
    ("2_KINGS", "Kings", 11, "2_KINGS"),
    ("ISAIAH", "Isaiah", 12, "ISAIAH"),
    ("JEREMIAH", "Jeremiah", 13, "JEREMIAH"),
    ("EZEKIEL", "Ezekiel", 14, "EZEKIEL"),
    ("HOSEA", "The Twelve", 15, "HOSEA"),
    ("JOEL", "The Twelve", 16, "JOEL"),
    ("AMOS", "The Twelve", 17, "AMOS"),
    ("OBADIAH", "The Twelve", 18, "OBADIAH"),
    ("JONAH", "The Twelve", 19, "JONAH"),
    ("MICAH", "The Twelve", 20, "MICAH"),
    ("NAHUM", "The Twelve", 21, "NAHUM"),
    ("HABAKKUK", "The Twelve", 22, "HABAKKUK"),
    ("ZEPHANIAH", "The Twelve", 23, "ZEPHANIAH"),
    ("HAGGAI", "The Twelve", 24, "HAGGAI"),
    ("ZECHARIAH", "The Twelve", 25, "ZECHARIAH"),
    ("MALACHI", "The Twelve", 26, "MALACHI"),
    ("PSALMS", "The Psalms", 27, "PSALMS"),
    ("PROVERBS", "Proverbs", 28, "PROVERBS"),
    ("JOB", "Job", 29, "JOB"),
    ("SONG", "The Five Scrolls", 30, "SONG"),
    ("RUTH", "The Five Scrolls", 31, "RUTH"),
    ("LAMENTATIONS", "The Five Scrolls", 32, "LAMENTATIONS"),
    ("QOHELET", "The Five Scrolls", 33, "QOHELET"),
    ("ESTHER", "The Five Scrolls", 34, "ESTHER"),
    ("DANIEL", "Daniel-Ezra-Nehemiah", 35, "DANIEL"),
    ("EZRA", "Daniel-Ezra-Nehemiah", 36, "EZRA"),
    ("NEHEMIAH", "Daniel-Ezra-Nehemiah", 37, "NEHEMIAH"),
    ("1_CHRONICLES", "Chronicles", 38, "1_CHRONICLES"),
    ("2_CHRONICLES", "Chronicles", 39, "2_CHRONICLES"),
]

# Audio: musicscores/audio/<BOOK>/<Proper>_<chapter>_<verse>.mp3
AUDIO_PROPER = {"GENESIS": "Genesis", "EXODUS": "Exodus", "LEVITICUS": "Leviticus", "NUMBERS": "Numbers", "DEUTERONOMY": "Deuteronomy",
                "JOSHUA": "Joshua",
                "JUDGES": "Judges",
                "1_SAMUEL": "1_Samuel",
                "2_SAMUEL": "2_Samuel",
                "1_KINGS": "1_Kings",
                "2_KINGS": "2_Kings",
                "ISAIAH": "Isaiah",
                "JEREMIAH": "Jeremiah",
                "EZEKIEL": "Ezekiel",
                "PSALMS": "Psalms",
                "PROVERBS": "Proverbs",
                "JOB": "Job",
                "HOSEA": "Hosea",
                "JOEL": "Joel",
                "AMOS": "Amos",
                "OBADIAH": "Obadiah",
                "JONAH": "Jonah",
                "MICAH": "Micah",
                "NAHUM": "Nahum",
                "HABAKKUK": "Habakkuk",
                "ZEPHANIAH": "Zephaniah",
                "HAGGAI": "Haggai",
                "ZECHARIAH": "Zechariah",
                "MALACHI": "Malachi",
                "SONG": "Song",
                "RUTH": "Ruth",
                "LAMENTATIONS": "Lamentations",
                "QOHELET": "Qohelet",
                "ESTHER": "Esther",
                "DANIEL": "Daniel",
                "EZRA": "Ezra",
                "NEHEMIAH": "Nehemiah",
                "1_CHRONICLES": "1_Chronicles",
                "2_CHRONICLES": "2_Chronicles"}

def open_key(token):
    """Single-note key for DEGREE: low octave (C4-G4) lower-case,
    high octave upper-case, so C4 (c) differs from C5 (C)."""
    letter = token[0]
    if token[-1] == "4" and letter in "CDEFG":
        letter = letter.lower()
    return letter

# Movable doh: E4 is doh (1); below doh counts down -1, -2; above
# counts up to the octave doh (8) and beyond. 0 remains unknown.
DEGREE = {"c": -2, "d": -1, "e": 1, "f": 2, "g": 3, "A": 4, "B": 5,
          "C": 6, "D": 7, "E": 8, "F": 9, "G": 10}

# Semantic-domain hierarchy: subdomain -> top-level (parent) domain.
# Extracted 2026-12-11 from domains.json (305,377 word records; the
# export is a fragment beginning '"items":', parsed line by line,
# fields d=subdomain, p=parent). Embedded as a constant so this
# generator does not depend on reading the 50MB export at runtime.
# To refresh: re-parse domains.json the same way and replace this map.
# Seven parents, 107 subdomains, no subdomain under more than one
# parent. Covenant sits under CULTURE and Destroy under TROUBLE,
# where Bob put them. "Star" sits under NAMES (8 rows in the export:
# Pleiades, Orion, Great Bear); Bob confirmed 2026-12-11.
DOMAIN_PARENTS = {
    "CREATION": ["Animal", "Birth", "Bodypart", "Distant", "Fire", "Form",
                 "Heaven", "Human", "Life", "Light", "Mineral", "Number",
                 "Planting", "Time", "Valley", "Water", "Wild", "Wings"],
    "CULTURE": ["Character", "City", "Clothe", "Container", "Covenant",
                "Defense", "Eat", "Economy", "Family", "Group", "Measure",
                "Music", "Office", "Place", "Plan", "Poor", "Quiet",
                "Rule", "Tool", "Work"],
    "ENGAGEMENT": ["Appeal", "Approach", "Chance", "Hurry", "Look", "Meet",
                   "Receive", "Seek", "Send", "Speak", "Stand", "Walk", "Way"],
    "GRAMMAR": ["Conj", "Exists", "Modifier", "Negative", "Particle", "Prep",
                "Pronoun-Sa", "Question"],
    "NAMES": ["Feast", "God", "Location", "Month", "Mountain", "People",
              "Person", "River", "Sign", "Star", "Stick"],
    "PROMISE": ["Cut", "Flourish", "Harvest", "Holy", "Joy", "Judgment",
                "Love", "Offer", "Pardon", "Praise", "Protect", "Rest",
                "Strength", "Teaching", "Trust", "Whole"],
    "TROUBLE": ["Bound", "Death", "Decay", "Destroy", "Empty", "Enemy",
                "Exile", "Fear", "Foolish", "Grief", "Hate", "Hide",
                "Illness", "Injury", "Rebel", "Shame", "Sin", "Trap",
                "Vexation", "Violence", "Wrath"],
}
DOMAIN_PARENT_OF = {sub: parent for parent, subs in DOMAIN_PARENTS.items()
                    for sub in subs}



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


def build_phrases(items, words, chap):
    """Phrase segmentation of one verse, reconciled with the site's own
    phrase division (reconciliation_occurrences.json).

    Boundaries, in word order; a phrase ends at the word carrying the
    boundary accent:
      - atnah: the word whose Hebrew carries the etnahta accent
        (U+0591), except on the last word, where it is no division
        (the verse then has no subdominant). The harmonic cadence on
        the subdominant; a second etnahta inside the returning part
        (e.g. Psalm 145:13, Genesis 35:22) is noted as a further
        atnah boundary.
      - ole-veyored: the word carrying an "ole" ornament, extended
        to the following merkha word when the merkha syllable (F#4)
        falls in the next word — the cadence is ole plus merkha, so
        the boundary falls after the merkha word (Psalm 1:3). Always
        before the atnah when both occur.
      - zaqef-qatan: the word carrying a "zaqef-qatan" ornament; a
        Masoretic breath division, not a harmonic cadence.
      - silluq: the end of the verse; every verse ends on the tonic.
    Where two accents fall on one word, the harmonic cadence wins
    (atnah over ole-veyored over zaqef-qatan); in the twelve books
    this happens only three times, all zaqef-qatan sharing a word
    with etnahta.

    Each phrase records bnd (boundary accent), cont (its collapsed
    contour as pitch tokens), ctx (context relative to the
    subdominant: approaching / returning / no-subdominant — the
    phrase ending at the atnah word is the last "approaching" one),
    and w (word span, first-last word numbers, 1-based).

    A "--" score row is a continuation note and is assigned to the
    preceding word, so it stays inside the phrase its word belongs to.
    Verified against reconciliation_occurrences.json: concatenating
    the phrases of each context and collapsing reproduces the site's
    segments for 8,898 of 8,899 verses in the twelve books; the one
    divergence is Genesis 33:4, where the site lists a single
    "Approaching the subdominant" segment and this rule gives
    approaching + returning [A4 E4].
    """
    n = len(words)
    word_of = {}
    for wi, w in enumerate(words):
        for it in w:
            word_of[id(it)] = wi
    row_word = []
    last = 0
    for it in items:
        if id(it) in word_of:
            last = word_of[id(it)]
        row_word.append(last)
    bnd = {}
    for wi, c in enumerate(chap):
        if wi == n - 1:
            continue
        if "\u0591" in html.unescape(c["h"]):
            bnd[wi] = "atnah"
    for wi, w in enumerate(words):
        if wi == n - 1:
            continue
        toks = set()
        for it in w:
            toks.update((it.get("ornament_name") or "").split())
        if "ole" in toks:
            # Ole-veyored is ole plus merkha: the cadence completes on
            # the merkha word, so the phrase boundary falls after that
            # word, not after the ole word (Bob, 2026-12-12; Psalm 1:3,
            # where the merkha word is מים, "water", and the inner
            # phrase starts on the following word). When the merkha
            # syllable is in the ole word itself the boundary is
            # already right. The following syllable is the merkha when
            # it sounds F#4; other following notes are left as they
            # stand (possible text errors, Bob's call).
            end_wi = wi
            for idx, it in enumerate(items):
                if row_word[idx] == wi and "ole" in (
                        it.get("ornament_name") or "").split():
                    # The merkha F#4 usually sounds on the next syllable,
                    # but in 25 of 406 ole verses it arrives one syllable
                    # late, the intervening syllable repeating the ole
                    # pitch; in two of those (Psalms 53:3, 142:7) the
                    # delayed F#4 crosses a word boundary. So look ahead
                    # two syllables for the first F#4 and end the phrase
                    # after its word.
                    for j in (idx + 1, idx + 2):
                        if j < len(items) and items[j].get("syll_note") == "F#4":
                            if wi < row_word[j] < n - 1:
                                end_wi = row_word[j]
                            break
                    break
            bnd.setdefault(end_wi, "ole-veyored")
        if "zaqef-qatan" in toks:
            bnd.setdefault(wi, "zaqef-qatan")
    bounds = sorted(set(list(bnd.keys()) + [n - 1]))
    first_atnah = min([wi for wi, a in bnd.items() if a == "atnah"], default=None)
    phrases = []
    start = 0
    for end in bounds:
        span = [it for it, rw in zip(items, row_word) if start <= rw <= end]
        if first_atnah is None:
            ctx = "no-subdominant"
        elif end <= first_atnah:
            ctx = "approaching"
        else:
            ctx = "returning"
        phrases.append({
            "bnd": bnd.get(end, "silluq"),
            "cont": " ".join(collapse(span)),
            "ctx": ctx,
            "w": [start + 1, end + 1],
        })
        start = end + 1
    return phrases


def segment_of(phrases, ctx):
    """Concatenated, collapsed contour of a verse's phrases in one
    context (approaching / returning / no-subdominant) — the site's
    segment for that context."""
    toks = []
    for p in phrases:
        if p["ctx"] == ctx:
            toks.extend(p["cont"].split(" "))
    out = []
    for t in toks:
        if not out or out[-1] != t:
            out.append(t)
    return out


# Intercadence segments (Bob, 2026-12-11): the harmonic structure
# between cadences. A segment runs from one cadence to the next and
# is named by degrees, previous cadence -> boundary: atnah = 4,
# ole-veyored = 2, silluq = 1. Only the verse-end silluq cadences;
# internal E4 notes are part of the phrase, not cadences. Zaqef-qatan
# is breathing, not a cadence, so its phrases merge back into the
# segment. There is no 4-4 segment: in the two double-atnah verses
# that would produce one (Genesis 35:22, Psalms 145:13) the second
# atnah is effectively an ornament resolving to E4, so its phrase
# merges into the returning 4-1 segment. The exceptions stay
# discoverable through the per-verse etnahta count.
SEGMENT_DEGREE = {"atnah": 4, "ole-veyored": 2, "silluq": 1}


def build_segments(phrases):
    """Intercadence segment types and contours for one verse, derived
    from its phrases. Returns (seg, segc): parallel lists, e.g.
    (["1-4", "4-1"], ["E4 F4 G#4 B4 A4", "E4"]) for Genesis 1:3."""
    seg, segc = [], []
    prev = 1
    toks = []
    for p in phrases:
        toks.extend(p["cont"].split(" "))
        if p["bnd"] == "zaqef-qatan":
            continue
        deg = SEGMENT_DEGREE[p["bnd"]]
        if p["bnd"] == "atnah" and prev == 4:
            continue  # second atnah: an ornament, not a new segment
        cont = []
        for t in toks:
            if not cont or cont[-1] != t:
                cont.append(t)
        seg.append(f"{prev}-{deg}")
        segc.append(" ".join(cont))
        prev = deg
        toks = []
    return seg, segc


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
            phrases = build_phrases(items, words, chap)
            seg, segc = build_segments(phrases)
            etnahta = sum(html.unescape(c["h"]).count("\u0591") for c in chap)
            verses.append({
                "b": num, "c": key[0], "v": key[1],
                "g": "poetry" if items[0].get("poetry") == "1" else "prose",
                "cont": " ".join(cont),
                "cad": cadence,
                "ole": ole_n,
                "shape": phrase_shape(cont, has_ole),
                "phrases": phrases,
                "seg": seg,
                "segc": segc,
                "etnahta": etnahta,
                "open": DEGREE.get(open_key(cont[0]), 0),
                "audio": f"musicscores/audio/{book.replace('_', ' ')}/{AUDIO_PROPER[book]}_{key[0]}_{key[1]}.mp3",
                "fw": [chap[0]["e"], chap[0]["r"], chap[0]["d"]],
                "lw": [chap[-1]["e"], chap[-1]["r"], chap[-1]["d"]],
                "dom": sorted({c["d"] for c in chap}),
                "eng": english,
                "gloss": [c["e"] for c in chap],
                "heb": [c["h"] for c in chap],
            })
    books = {num: book.replace("_", " ").title() for book, _, num, _ in BOOKS}
    # Niceties: Jonah not "Jonah" via title is fine; Psalms/Proverbs/Job fine.
    phrase_counts = Counter()
    segment_counts = Counter()
    for v in verses:
        for t in set(v["seg"]):
            segment_counts[t] += 1
    present_domains = sorted({d for v in verses for d in v["dom"]})
    returning_e4 = 0
    no_sub_e4 = 0
    for v in verses:
        for p in v["phrases"]:
            phrase_counts[p["bnd"]] += 1
        if segment_of(v["phrases"], "returning") == ["E4"]:
            returning_e4 += 1
        if segment_of(v["phrases"], "no-subdominant") == ["E4"]:
            no_sub_e4 += 1
    index = {
        "books": {str(k): v for k, v in books.items()},
        "domains": sorted({d for v in verses for d in v["dom"]}),
        "verses": verses,
        "meta": {
            "verses": len(verses),
            "mismatches": mismatches,
            "cadence_counts": dict(Counter(v["cad"] for v in verses)),
            "shape_counts": dict(Counter(v["shape"] for v in verses)),
            "phrase_counts": dict(phrase_counts),
            "segment_counts": dict(segment_counts),
            "domains": {
                "parents": list(DOMAIN_PARENTS),
                "parent_of": {d: DOMAIN_PARENT_OF.get(d)
                              for d in present_domains},
            },
            "returning_E4": returning_e4,
            "no_subdominant_E4": no_sub_e4,
            "note": "Contour = pitch tokens of the verse (C4, D4, E4, F4/F#4, "
                    "G4/G#4, A4, B4, C5), repeats collapsed — the site's word "
                    "for the collapsed contour is contour, or shape. Low c "
                    "is C4, high C is C5; notes above C5 occur only with a "
                    "few ornaments and are never recitation notes. "
                    "Final cadence = last distinct pitch before the final E4. "
                    "Phrase shape derived from ole + mid-verse A; see generator header. "
                    "Phrases divide the verse as the site divides it: atnah "
                    "(subdominant, the caesura), ole-veyored (supertonic, "
                    "always before the atnah when both occur), zaqef-qatan "
                    "(a Masoretic breath division, not a harmonic cadence), "
                    "and silluq at the verse end. A phrase's ctx is "
                    "approaching (up to the atnah), returning (after it), or "
                    "no-subdominant (no atnah in the verse). returning_E4 "
                    "counts verses whose returning segment is just the tonic "
                    "E4; no_subdominant_E4 counts whole verses that are a "
                    "single E4 (the psalm headings). "
                    "Psalm 145:13 is one verse (mem + nun, DSS/LXX) with two 1-4-1 halves. "
                    "Intercadence segments (seg, contours segc) run cadence to "
                    "cadence — atnah 4, ole-veyored 2, silluq 1 at the verse "
                    "end only; internal E4 is phrase, not cadence, and "
                    "zaqef-qatan is breathing, merged back in. No 4-4 "
                    "segment: a second atnah (Genesis 35:22, Psalms 145:13) "
                    "is an ornament resolving to E4; etnahta counts the "
                    "etnahta marks so the exceptions stay discoverable. "
                    "meta.domains gives each subdomain's parent domain.",
        },
    }
    out = args.out or os.path.join(repo, "ai_analysis_index.json")
    json.dump(index, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"{len(verses)} verses, {len(mismatches)} mismatches -> {out}")
    print("cadence:", index["meta"]["cadence_counts"])
    print("shapes:", index["meta"]["shape_counts"])
    print("phrase boundaries:", index["meta"]["phrase_counts"])
    print("segments (verses containing):", index["meta"]["segment_counts"])
    print(f"returning [E4]: {returning_e4} | no-subdominant [E4]: {no_sub_e4}")
    for m in mismatches:
        print("mismatch:", m)


if __name__ == "__main__":
    main()
