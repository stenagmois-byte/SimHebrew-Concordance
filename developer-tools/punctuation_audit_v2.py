#!/usr/bin/env python3
"""Create an alignment-aware, per-verse punctuation review report.

The Hebrew accent flags identify places to inspect; they do not determine
English punctuation. This script never edits the source or inserts punctuation.
"""

from __future__ import annotations

import argparse
import html
import json
import re
from collections import Counter, defaultdict
from pathlib import Path


WORD_RE = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*", re.UNICODE)
MAX_GLOSS_GAP_WORDS = 5


def read_items(path: Path) -> list[dict[str, str]]:
    raw = path.read_text(encoding="utf-8-sig")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        # The supplied export is a JSON object fragment beginning at "items":.
        fragment = raw.strip()
        # Some SQL exports prepend a comma before the top-level property.
        if fragment.startswith(","):
            fragment = fragment[1:].lstrip()
        try:
            data = json.loads("{" + fragment + "}")
        except json.JSONDecodeError:
            # Some exports retain the closing wrappers from the larger JSON
            # document they were copied from. Read the items array itself.
            property_match = re.search(r'"items"\s*:\s*', fragment)
            if not property_match:
                raise
            array_start = property_match.end()
            while array_start < len(fragment) and fragment[array_start].isspace():
                array_start += 1
            items, _ = json.JSONDecoder().raw_decode(fragment, array_start)
            data = {"items": items}

    if isinstance(data, list):
        items = data
    elif isinstance(data, dict) and isinstance(data.get("items"), list):
        items = data["items"]
    elif isinstance(data, dict) and isinstance(data.get("results"), list):
        # SQL Developer can wrap a query result as
        # {"results": [{"columns": [...], "items": [...]}]}.
        result_sets = [
            result["items"]
            for result in data["results"]
            if isinstance(result, dict) and isinstance(result.get("items"), list)
        ]
        if not result_sets:
            raise ValueError("Oracle JSON has a results list but no result items")
        items = [item for result_items in result_sets for item in result_items]
    else:
        raise ValueError("Expected an items list at the top level or under results[]")

    if not isinstance(items, list):
        raise ValueError("Expected an items list")
    return items


def verse_key(item: dict[str, str]) -> str:
    return "_".join(item["k"].split("_")[:3])


def decode_gloss(text: str) -> str:
    return html.unescape(text or "").strip()


def normalize_delimited_notes(text: str) -> tuple[str, str]:
    """Ignore square-bracket notes and parenthesis marks, preserving their text.

    Delimiters must be balanced and properly nested. If they are not, return
    the original text with a review note so malformed markup is not silently
    interpreted as a valid note.
    """
    pairs = {"[": "]", "(": ")"}
    closing = {value: key for key, value in pairs.items()}
    stack: list[tuple[str, int]] = []
    matched: list[tuple[str, int, int]] = []
    for index, char in enumerate(text):
        if char in pairs:
            stack.append((char, index))
        elif char in closing:
            if not stack or stack[-1][0] != closing[char]:
                return text, "unmatched or mis-nested brackets/parentheses"
            opening, start = stack.pop()
            matched.append((opening, start, index))
    if stack:
        return text, "unmatched or mis-nested brackets/parentheses"

    chars = list(text)
    for opening, start, end in matched:
        if opening == "(":
            chars[start] = " "
            chars[end] = " "
        else:
            for index in range(start, end + 1):
                if chars[index] != "\n":
                    chars[index] = " "
    normalized = "".join(chars)
    normalized = "\n".join(
        re.sub(r"[ \t]+", " ", re.sub(r"[ \t]+([,;:.!?])", r"\1", line)).strip()
        for line in normalized.split("\n")
    )
    return normalized, ""


def gloss_spans(text: str, gloss: str, start: int = 0) -> list[tuple[int, int]]:
    """Find all exact, case-insensitive gloss phrase occurrences."""
    gloss = decode_gloss(gloss)
    if not gloss:
        return []
    # Normalize whitespace but preserve the original span for context checks.
    words = [re.escape(w) for w in gloss.split()]
    if not words:
        return []
    return [
        (start + match.start(), start + match.end())
        for match in re.finditer(r"(?<!\w)" + r"\s+".join(words) + r"(?!\w)", text[start:], re.I)
    ]


def gloss_span(text: str, gloss: str, start: int = 0) -> tuple[int, int] | None:
    matches = gloss_spans(text, gloss, start)
    return matches[0] if matches else None


def aligned_gloss_span(
    text: str, gloss: str, prefix_rows: list[dict[str, str]]
) -> tuple[int, int] | None:
    """Choose a repeated gloss occurrence following the prior Hebrew prefix."""
    matches = gloss_spans(text, gloss)
    if len(matches) <= 1:
        return matches[0] if matches else None
    prior_positions = [
        span
        for row in prefix_rows[:-1]
        for span in record_word_positions(text, row)
    ]
    if not prior_positions:
        return None
    anchor = max(prior_positions, key=lambda span: span[1])[1]
    following = [span for span in matches if span[0] >= anchor]
    return following[0] if len(following) == 1 else None


def repeated_gloss_boundary_span(
    text: str,
    gloss: str,
    next_gloss: str,
    kind: str,
) -> tuple[int, int] | None:
    """Resolve repeats only when boundary evidence identifies one occurrence."""
    matches = gloss_spans(text, gloss)
    if len(matches) < 2:
        return None

    if kind == "ATNAH":
        atnah_matches = [span for span in matches if line_break_after(text, span[1])]
        if len(atnah_matches) == 1:
            return atnah_matches[0]

    if kind == "ZAQEF-QATAN":
        comma_matches = [span for span in matches if punctuation_after(text, span[1]) == ","]
        # When every repeated occurrence carries the same comma, the repeated
        # gloss is ambiguous but the punctuation result is not.
        if comma_matches and len(comma_matches) == len(matches):
            return comma_matches[0]
        if len(comma_matches) == 1:
            return comma_matches[0]
        punctuated = [span for span in matches if punctuation_after(text, span[1])]
        if len(punctuated) == 1:
            return punctuated[0]

    # Use the following Hebrew gloss as a forward anchor only if it occurs
    # between exactly one candidate and the next repeated occurrence.
    if next_gloss:
        following_boundaries = []
        for index, span in enumerate(matches):
            window_end = matches[index + 1][0] if index + 1 < len(matches) else len(text)
            next_spans = [
                candidate
                for candidate in gloss_spans(text, next_gloss, span[1])
                if candidate[0] < window_end
            ]
            if not next_spans:
                # The English may insert a small word omitted from the Hebrew
                # gloss (e.g. "and they themselves" for "and themselves").
                # Use the ordered phrase matcher to anchor that next record.
                ordered = ordered_term_positions(text, next_gloss)
                if ordered and span[1] <= ordered[0][0] < window_end:
                    next_spans = [(ordered[0][0], ordered[-1][1])]
            if len(next_spans) == 1:
                following_boundaries.append(span)
        if len(following_boundaries) == 1:
            return following_boundaries[0]
    return None


def repeated_gloss_after_previous_record(
    text: str,
    gloss: str,
    previous_item: dict[str, str] | None,
) -> tuple[int, int] | None:
    """Anchor a repeated gloss to the immediately preceding Hebrew gloss.

    This resolves sequences such as ``and I will gather / you`` when ``you``
    also occurs earlier in the verse: the occurrence immediately following
    the aligned preceding gloss is the one marked by the current Hebrew accent.
    """
    if not previous_item:
        return None
    target_spans = gloss_spans(text, gloss)
    if len(target_spans) < 2:
        return None
    previous_gloss = decode_gloss(previous_item.get("e", ""))
    previous_spans = gloss_spans(text, previous_gloss)
    if not previous_spans:
        previous_gloss = decode_gloss(previous_item.get("lemma", ""))
        previous_spans = gloss_spans(text, previous_gloss)
    pairs = []
    for previous_span in previous_spans:
        for target_span in target_spans:
            if target_span[0] < previous_span[1]:
                continue
            gap = len(WORD_RE.findall(text[previous_span[1]:target_span[0]]))
            if gap <= 2:
                pairs.append((previous_span, target_span))
    return pairs[0][1] if len(pairs) == 1 else None


def reordered_prior_gloss_after_marked(
    text: str,
    marked_span: tuple[int, int],
    prefix_rows: list[dict[str, str]],
) -> tuple[str, str] | None:
    """Find an earlier Hebrew gloss translated just after a repeated mark.

    Example: Hebrew ``ear / his children's / right`` versus English
    ``his children's right ear,``. The prior-record anchor identifies the
    correct repeated ``right``; this finds the earlier ``ear`` gloss after it.
    """
    candidates: dict[tuple[int, int], tuple[str, str]] = {}
    # Exclude the immediately preceding Hebrew row and the marked row: the
    # former anchors the repeated occurrence, while earlier rows may be
    # reordered to its right in English.
    for row in prefix_rows[:-2]:
        terms = [decode_gloss(row.get("e", "")), decode_gloss(row.get("lemma", ""))]
        for term in dict.fromkeys(term for term in terms if term and term != "--"):
            for span in gloss_spans(text, term, marked_span[1]):
                if len(WORD_RE.findall(text[marked_span[1]:span[0]])) > 3:
                    continue
                mark = punctuation_after(text, span[1])
                if mark:
                    candidates[span] = (text[span[0]:span[1]], mark)
    return next(iter(candidates.values())) if len(candidates) == 1 else None


def repeated_gloss_reordered_prefix_boundary(
    text: str,
    prefix_rows: list[dict[str, str]],
) -> tuple[tuple[int, int], bool] | None:
    """Resolve a repeated marked gloss before reordered preceding glosses."""
    if len(prefix_rows) < 2:
        return None
    marked_gloss = decode_gloss(prefix_rows[-1].get("e", ""))
    candidates = gloss_spans(text, marked_gloss)
    if len(candidates) < 2:
        return None
    resolved = []
    for marked_span in candidates:
        following_prefix_spans = [
            span
            for row in prefix_rows[:-1]
            for span in record_word_positions(text, row)
            if span[0] >= marked_span[1]
        ]
        if following_prefix_spans:
            boundary = max(following_prefix_spans, key=lambda span: span[1])
            resolved.append((boundary, bool(punctuation_after(text, boundary[1]))))
    return resolved[0] if len(resolved) == 1 else None


def noun_this_boundary_span(
    text: str, item: dict[str, str], previous_item: dict[str, str] | None
) -> tuple[int, int] | None:
    """Align a Hebrew demonstrative to the corresponding English noun phrase."""
    demonstrative = decode_gloss(item.get("e", "")).casefold()
    if demonstrative not in {"this", "that", "these", "those"} or not previous_item:
        return None
    noun_terms = dict.fromkeys(
        term
        for term in (
            decode_gloss(previous_item.get("e", "")),
            decode_gloss(previous_item.get("lemma", "")),
        )
        if term and len(WORD_RE.findall(term)) == 1
    )
    if not noun_terms:
        return None
    noun_spans = list(
        dict.fromkeys(
            span
            for noun_term in noun_terms
            for span in gloss_spans(text, noun_term)
        )
    )
    demonstrative_spans = gloss_spans(text, demonstrative)
    pairs = []
    for demonstrative_span in demonstrative_spans:
        for noun_span in noun_spans:
            if noun_span[0] < demonstrative_span[1]:
                continue
            gap = len(WORD_RE.findall(text[demonstrative_span[1]:noun_span[0]]))
            if gap <= 2:
                pairs.append((demonstrative_span, noun_span))
    return pairs[0][1] if len(pairs) == 1 else None


def construct_trimmed_span(text: str, gloss: str) -> tuple[int, int] | None:
    """Match a construct gloss after trimming a terminal `of` only."""
    gloss = decode_gloss(gloss)
    if not gloss.casefold().endswith(" of"):
        return None
    trimmed = gloss[:-3].rstrip()
    return gloss_span(text, trimmed) if trimmed else None


def ordered_term_positions(text: str, term: str) -> list[tuple[int, int]]:
    """Align phrase tokens in order, allowing a small number of inserted words.

    A result is returned only when there is one uniquely tight alignment.
    """
    words = [word.casefold() for word in WORD_RE.findall(decode_gloss(term))]
    english = list(WORD_RE.finditer(text))
    if not words or not english:
        return []
    candidates = [
        [index for index, token in enumerate(english) if token.group().casefold() == word]
        for word in words
    ]
    if any(not found for found in candidates):
        return []

    paths: list[tuple[int, ...]] = []

    def extend(path: tuple[int, ...], depth: int) -> None:
        if len(paths) > 512:
            return
        if depth == len(words):
            paths.append(path)
            return
        for index in candidates[depth]:
            if path:
                gap = index - path[-1] - 1
                if gap < 0 or gap > MAX_GLOSS_GAP_WORDS:
                    continue
            extend(path + (index,), depth + 1)

    extend((), 0)
    if not paths:
        return []
    best_gap = min(path[-1] - path[0] - len(path) + 1 for path in paths)
    best = [path for path in paths if path[-1] - path[0] - len(path) + 1 == best_gap]
    if len(best) != 1:
        return []
    return [english[index].span() for index in best[0]]


def record_word_positions(text: str, item: dict[str, str]) -> list[tuple[int, int]]:
    """Align gloss tokens, then lemma tokens, to English positions."""
    gloss = decode_gloss(item.get("e", ""))
    if gloss and gloss != "--":
        aligned = ordered_term_positions(text, gloss)
        if aligned:
            return aligned
    lemma = decode_gloss(item.get("lemma", ""))
    if lemma and lemma.casefold() != gloss.casefold():
        return ordered_term_positions(text, lemma)
    return []


def repeated_gloss_followed_by_next_record(
    text: str,
    item: dict[str, str],
    next_item: dict[str, str] | None,
) -> bool:
    """Resolve a repeated gloss when only one occurrence precedes the next gloss."""
    if not next_item:
        return False
    gloss = decode_gloss(item.get("e", ""))
    next_gloss = decode_gloss(next_item.get("e", ""))
    if not gloss or not next_gloss:
        return False
    candidates = gloss_spans(text, gloss)
    if len(candidates) < 2:
        return False
    linked = []
    for _, end in candidates:
        following = gloss_spans(text, next_gloss, end)
        if following and len(WORD_RE.findall(text[end:following[0][0]])) <= 2:
            linked.append((_, end))
    return len(linked) == 1


def line_break_after(text: str, end: int) -> bool:
    return re.match(r"(?:[,;:.!?—–][ \t]*)?\r?\n", text[end:]) is not None


def reordered_prefix_boundary(
    text: str, prefix_rows: list[dict[str, str]], kind: str
) -> tuple[tuple[int, int], bool] | None:
    """Find a boundary after the rightmost English token aligned to the Hebrew prefix.

    This fallback applies only when the marked Hebrew word's English position
    is earlier than an aligned token from a preceding Hebrew word.
    """
    scope = text.split("\n", 1)[0] if kind == "ATNAH" else text
    previous_positions: list[tuple[int, int]] = []
    for row in prefix_rows[:-1]:
        previous_positions.extend(record_word_positions(scope, row))
    current_positions = record_word_positions(scope, prefix_rows[-1])
    if not previous_positions or not current_positions:
        return None
    previous_rightmost = max(previous_positions, key=lambda span: span[1])
    current_rightmost = max(current_positions, key=lambda span: span[1])
    if current_rightmost[1] >= previous_rightmost[1]:
        return None
    boundary = max(previous_positions + current_positions, key=lambda span: span[1])
    if kind == "ATNAH":
        # A repeated prior gloss can be ambiguous on its own (for example,
        # ``to me``), yet uniquely align after the reordered phrase's known
        # endpoint (``gave``). Include that occurrence before judging where the
        # atnah line break falls.
        for row in prefix_rows[:-1]:
            if record_word_positions(scope, row):
                continue
            terms = [decode_gloss(row.get("e", "")), decode_gloss(row.get("lemma", ""))]
            candidates: list[tuple[int, int]] = []
            for term in dict.fromkeys(term for term in terms if term and term != "--"):
                candidates = gloss_spans(scope, term)
                if candidates:
                    break
            following = [
                span for span in candidates
                if span[0] >= boundary[1]
                and len(WORD_RE.findall(scope[boundary[1]:span[0]])) <= MAX_GLOSS_GAP_WORDS
            ]
            if len(following) == 1:
                boundary = following[0]
        return boundary, line_break_after(text, boundary[1])
    return boundary, bool(punctuation_after(text, boundary[1]))


def reordered_clause_boundary(
    text: str, prefix_rows: list[dict[str, str]]
) -> tuple[str, str] | None:
    """Find punctuation after a uniquely covered, reordered Hebrew prefix.

    Work within punctuation-delimited English clauses. This catches cases where
    a gloss before the Hebrew accent is translated after its marked gloss, while
    avoiding a punctuation mark later in the verse. Start after the previous
    zaqef boundary when there is one, so each check considers its local phrase.
    """
    if len(prefix_rows) < 2:
        return None

    start_index = 0
    for i, row in enumerate(prefix_rows[:-1]):
        if row.get("z_q") == "1":
            start_index = i + 1
    local_rows = prefix_rows[start_index:]

    required = Counter()
    for row in local_rows:
        terms = [decode_gloss(row.get("e", "")), decode_gloss(row.get("lemma", ""))]
        tokens = next((WORD_RE.findall(term) for term in terms if term and term != "--" and WORD_RE.findall(term)), [])
        required.update(token.casefold() for token in tokens)
    if not required:
        return None

    marked_terms = [decode_gloss(local_rows[-1].get("e", "")), decode_gloss(local_rows[-1].get("lemma", ""))]
    marked_gloss = next((term for term in marked_terms if term and term != "--"), "")
    if not marked_gloss:
        return None

    clause_start = 0
    candidates = []
    for match in re.finditer(r"[,;:.!?](?=\s|$)", text):
        clause = text[clause_start:match.start()]
        tokens = Counter(token.casefold() for token in WORD_RE.findall(clause))
        if all(tokens[token] >= count for token, count in required.items()):
            marked_spans = gloss_spans(clause, marked_gloss)
            clause_words = list(WORD_RE.finditer(clause))
            if len(marked_spans) == 1 and clause_words:
                last_word = clause_words[-1]
                if marked_spans[0][1] < last_word.end() and last_word.group().casefold() in required:
                    candidates.append((last_word.group(), match.group()))
        clause_start = match.end()

    return candidates[0] if len(candidates) == 1 else None


def misplaced_post_atnah_gloss(
    text: str, rows: list[dict[str, str]], atnah_index: int
) -> list[str]:
    """Find later Hebrew glosses placed after the atnah gloss but before newline."""
    text, _ = normalize_delimited_notes(text)
    first_line = text.split("\n", 1)[0]
    atnah_gloss = decode_gloss(rows[atnah_index].get("e", ""))
    atnah_spans = gloss_spans(first_line, atnah_gloss)
    if len(atnah_spans) != 1:
        return []

    # Count matching gloss slots in the Hebrew prefix through the atnah,
    # whether or not their English occurrence can be located. Also count
    # untranslated/unresolved prefix records as unassigned slots. This avoids
    # treating a repeated word in the second Hebrew half as new evidence when
    # the first-half English occurrence is already needed by the prefix
    # (e.g. "dispossess" in Gen 15:4 or "there" in Gen 18:30).
    prefix_gloss_counts = Counter()
    unresolved_prefix_slots = 0

    # English verse starts sometimes supply a conjunction that is encoded by
    # the first Hebrew word's prefixed waw but omitted from that row's gloss
    # (e.g. Hebrew ``ויתחתן`` glossed as "made an alliance", with English
    # "And" at the start). Reserve that word for the prefix so later Hebrew
    # rows glossed as "and" cannot claim it as misplaced pre-atnah evidence.
    first_row = rows[0] if rows else {}
    first_hebrew = html.unescape(first_row.get("h", "")).lstrip()
    if first_hebrew.startswith("ו") and re.match(r"\s*and\b", first_line, re.I):
        prefix_gloss_counts["and"] += 1

    def add_aliases(term: str, aliases: Counter[str]) -> None:
        tokens = [token.casefold() for token in WORD_RE.findall(term)]
        if not tokens:
            return
        # A gloss phrase can be a component of a multiword prefix gloss.
        term_alias_counts = Counter()
        for size in range(1, len(tokens)):
            for start in range(len(tokens) - size + 1):
                term_alias_counts[" ".join(tokens[start:start + size])] += 1
        term_alias_counts[" ".join(tokens)] += 1
        # Keep the greatest count from any single gloss field. Counting both
        # e and lemma additively would double-count the same Hebrew record.
        for alias, count in term_alias_counts.items():
            aliases[alias] = max(aliases[alias], count)

    for row in rows[:atnah_index + 1]:
        terms = list(dict.fromkeys((decode_gloss(row.get("e", "")), decode_gloss(row.get("lemma", "")))))
        located = False
        row_aliases: Counter[str] = Counter()
        prefix_spans = []
        for term in terms:
            if not term or term == "--":
                continue
            add_aliases(term, row_aliases)
            matches = gloss_spans(first_line, term)
            if matches or record_word_positions(first_line, row):
                located = True
            if len(matches) == 1:
                prefix_spans.append(matches[0])
        # Parenthetical/bracketed glosses immediately attached to a prefix
        # word belong to that English occurrence (e.g. `Eshkol [cluster]`),
        # rather than proving that a later Hebrew gloss crossed the line break.
        for _, end in prefix_spans:
            annotation = re.match(r"\s*[\[(]([^\])]+)[\])]", first_line[end:])
            if annotation:
                add_aliases(annotation.group(1), row_aliases)
        for alias, count in row_aliases.items():
            prefix_gloss_counts[alias] += count
        if not located:
            unresolved_prefix_slots += 1

    # Collect excess later-gloss occurrences independently of English order.
    # A short reversal (Hebrew "and heard / Israel", English "Israel heard")
    # places the later Hebrew gloss before the earlier one in English.
    later_matches: dict[int, tuple[str, tuple[int, int]]] = {}
    for row_index in range(atnah_index + 1, len(rows)):
        row = rows[row_index]
        terms = [decode_gloss(row.get("e", "")), decode_gloss(row.get("lemma", ""))]
        for term in dict.fromkeys(term for term in terms if term and term != "--"):
            # Count a prefix component as representing a later multiword
            # gloss too (e.g. prefix "central" within later "the central").
            # This uses the same punctuation-insensitive aliases as the
            # prefix count, including hyphenated glosses such as "cover-price".
            tokens = [token.casefold() for token in WORD_RE.findall(term)]
            aliases = [
                " ".join(tokens[start:start + size])
                for size in range(1, len(tokens) + 1)
                for start in range(len(tokens) - size + 1)
            ]
            prefix_count = max(
                (prefix_gloss_counts[alias] for alias in aliases), default=0
            )
            spans = gloss_spans(first_line, term)
            extra_spans = spans[prefix_count:]
            if extra_spans:
                later_matches[row_index] = (term, extra_spans[0])
                break

    reversed_rows = set()
    for row_index in range(atnah_index + 1, len(rows) - 1):
        first = later_matches.get(row_index)
        second = later_matches.get(row_index + 1)
        if not first or not second:
            continue
        # The adjacent Hebrew glosses are uniquely accounted for in reverse
        # English order and form one compact phrase (e.g. "Israel heard").
        first_span, second_span = first[1], second[1]
        if second_span[1] <= first_span[0]:
            gap = len(WORD_RE.findall(first_line[second_span[1]:first_span[0]]))
            if gap <= 2:
                reversed_rows.update((row_index, row_index + 1))
    matched = [
        value[0]
        for row_index, value in sorted(later_matches.items())
        if row_index not in reversed_rows
    ]
    # Require a sequence of two later glosses, or one distinctive gloss, to
    # avoid treating a common short word as evidence on its own.
    evidence = matched[unresolved_prefix_slots:]
    if len(evidence) >= 2:
        return evidence
    if evidence and len(WORD_RE.findall(evidence[0])) == 1 and len(evidence[0]) >= 5:
        return evidence
    return []


def gloss_ending_at_boundary(
    text: str,
    boundary: tuple[int, int],
    prefix_rows: list[dict[str, str]],
) -> str:
    """Return the full aligned gloss when it uniquely ends at this boundary."""
    for row in reversed(prefix_rows[:-1]):
        gloss = decode_gloss(row.get("e", ""))
        if not gloss or gloss == "--":
            continue
        positions = record_word_positions(text, row)
        if boundary not in positions:
            continue
        matches = gloss_spans(text, gloss)
        if len(matches) == 1 and matches[0][1] == boundary[1]:
            return gloss
    return ""


def reordered_preceding_glosses_span(
    text: str, prefix_rows: list[dict[str, str]]
) -> tuple[int, int] | None:
    """Find preceding Hebrew glosses that all follow the marked gloss in English.

    English may place the marked word before a suffix of its preceding Hebrew
    glosses (for example, Hebrew ``fear / name / glorious / fearful / this``
    versus English ``fear this glorious and fearful name``). Return the last
    English word aligned to that reordered suffix, but only when its glosses
    are uniquely alignable and all occur after the marked gloss.
    """
    if len(prefix_rows) < 2:
        return None

    marked_positions = record_word_positions(text, prefix_rows[-1])
    if not marked_positions:
        return None
    marked_end = max(span[1] for span in marked_positions)

    reordered_positions: list[tuple[int, int]] = []
    marked_start = min(span[0] for span in marked_positions)
    for row in reversed(prefix_rows[:-1]):
        positions = record_word_positions(text, row)
        if not positions:
            break
        if min(start for start, _ in positions) >= marked_end:
            reordered_positions.extend(positions)
            continue
        if max(end for _, end in positions) <= marked_start:
            break
        # A gloss that straddles the marked word does not give a clear order.
        return None

    return max(reordered_positions, key=lambda span: span[1]) if reordered_positions else None


def reordered_adjacent_gloss_boundary(
    text: str, item: dict[str, str], previous_item: dict[str, str] | None
) -> tuple[tuple[int, int], str] | None:
    """Resolve a repeated marked gloss followed by the previous Hebrew gloss.

    This handles concise reversals such as Hebrew ``said / God`` versus
    English ``God said,``. It is accepted only when exactly one occurrence
    of the marked gloss is followed by the previous gloss's final word and
    punctuation.
    """
    if not previous_item:
        return None
    previous_words = WORD_RE.findall(decode_gloss(previous_item.get("e", "")))
    if not previous_words:
        previous_words = WORD_RE.findall(decode_gloss(previous_item.get("lemma", "")))
    if not previous_words:
        return None
    previous_word = previous_words[-1]
    marked_gloss = decode_gloss(item.get("e", ""))
    target_spans = gloss_spans(text, marked_gloss)
    pairs: list[tuple[tuple[int, int], str]] = []
    for target_start, target_end in target_spans:
        following = re.search(
            r"(?<!\w)" + re.escape(previous_word) + r"(?!\w)",
            text[target_end:],
            re.I,
        )
        if not following:
            continue
        previous_span = (target_end + following.start(), target_end + following.end())
        gap_words = len(WORD_RE.findall(text[target_end:previous_span[0]]))
        if gap_words > 3:
            continue
        punctuation = punctuation_after(text, previous_span[1])
        if punctuation:
            pairs.append((previous_span, punctuation))
    return pairs[0] if len(pairs) == 1 else None


def punctuation_after(text: str, end: int) -> str:
    tail = text[end:]
    match = re.match(r"\s*([,;:.!?—–])", tail)
    return match.group(1) if match else ""


def punctuation_before(text: str, start: int) -> str:
    head = text[:start]
    match = re.search(r"([,;:.!?—–])\s*$", head)
    return match.group(1) if match else ""


def inferred_negated_span(
    text: str, item: dict[str, str], previous_item: dict[str, str] | None
) -> tuple[int, int] | None:
    """Recover a reordered gloss's final word after an adjacent `not` gloss."""
    if not previous_item or decode_gloss(previous_item.get("e", "")).casefold() != "not":
        return None
    words = decode_gloss(item.get("e", "")).split()
    if not words:
        return None
    final_word = re.sub(r"^[^\w]+|[^\w]+$", "", words[-1])
    if not final_word:
        return None
    candidates = list(re.finditer(r"(?<!\w)" + re.escape(final_word) + r"(?!\w)", text, re.I))
    plausible = []
    for match in candidates:
        prefix = text[max(0, match.start() - 40):match.start()]
        if re.search(r"\bnot\b(?:\W+\w+){0,3}\W*$", prefix, re.I):
            plausible.append(match)
    if len(plausible) == 1:
        return plausible[0].span()
    return None


def final_gloss_word_before_newline(text: str, gloss: str) -> bool:
    """Whether the gloss's final word ends an English line (before punctuation)."""
    words = decode_gloss(gloss).split()
    if not words:
        return False
    final_word = re.sub(r"^[^\w]+|[^\w]+$", "", words[-1])
    if not final_word:
        return False
    matches = 0
    lines = text.splitlines()
    if not text.endswith(("\n", "\r")):
        lines = lines[:-1]
    for line in lines:
        content = re.sub(r"[,;:.!?—–\s]+$", "", line)
        if re.search(r"(?<!\w)" + re.escape(final_word) + r"$", content, re.I):
            matches += 1
    return matches == 1


def prior_initial_gloss_comma(
    text: str, previous_item: dict[str, str] | None
) -> str:
    """Find a comma after the previous gloss's last word in an initial clause.

    The previous gloss's first word must begin a verse line (verse start or
    immediately after a linefeed); its final word must then be followed by a
    comma on that same line.
    """
    if not previous_item:
        return ""
    prior_words = decode_gloss(previous_item.get("e", "")).split()
    if not prior_words:
        return ""
    first = re.sub(r"^[^\w]+|[^\w]+$", "", prior_words[0])
    last = re.sub(r"^[^\w]+|[^\w]+$", "", prior_words[-1])
    if not first or not last:
        return ""
    for line in text.splitlines():
        if not re.match(r"^\s*" + re.escape(first) + r"(?=\W|$)", line, re.I):
            continue
        first_match = re.search(r"(?<!\w)" + re.escape(first) + r"(?!\w)", line, re.I)
        if not first_match:
            continue
        last_match = re.search(
            r"(?<!\w)" + re.escape(last) + r"(?!\w)", line[first_match.end():], re.I
        )
        if not last_match:
            continue
        end = first_match.end() + last_match.end()
        if re.match(r"\s*,", line[end:]):
            return ","
    return ""


def analyze_boundary(
    text: str,
    item: dict[str, str],
    prefix_rows: list[dict[str, str]],
    previous_item: dict[str, str] | None,
    next_item: dict[str, str] | None,
    kind: str,
) -> str:
    gloss = decode_gloss(item.get("e", ""))
    if gloss == "--" and kind == "ATNAH":
        # An untranslated atnah gloss has no separate English span to locate.
        # The verse's single line break marks its cadence even when English
        # word order places the related translated gloss earlier.
        previous_gloss = decode_gloss(previous_item.get("e", "")) if previous_item else ""
        if "\n" in text:
            suffix = f" ({previous_gloss})" if previous_gloss else ""
            return f"PASS: untranslated atnah gloss; verse line break is present{suffix}"
        return "CHECK LINE BREAK: untranslated atnah gloss and no verse line break"
    if gloss == "--" and previous_item:
        # An untranslated marked word may be represented by the preceding
        # English gloss, with the boundary punctuation attached there.
        previous_positions = record_word_positions(text, previous_item)
        if previous_positions:
            previous_end = max(end for _, end in previous_positions)
            previous_gloss = decode_gloss(previous_item.get("e", ""))
            mark = punctuation_after(text, previous_end)
            if mark:
                return (
                    "PASS: untranslated zaqef-qatan gloss is represented at the "
                    f"preceding gloss; punctuation follows ({mark}; {previous_gloss})"
                )
            return (
                "CHECK punctuation after preceding gloss for untranslated "
                f"zaqef-qatan word ({previous_gloss})"
            )
    if kind == "ZAQEF-QATAN":
        # If the marked gloss itself occurs uniquely with punctuation, that
        # boundary is direct evidence. Reordered-prefix alignment can otherwise
        # be pulled toward a later repeated preceding gloss (for example,
        # ``will consent`` later in the same verse).
        direct_matches = gloss_spans(text, gloss)
        if len(direct_matches) == 1:
            direct_mark = punctuation_after(text, direct_matches[0][1])
            if direct_mark:
                return (
                    f"PASS: punctuation follows the uniquely located marked gloss "
                    f"({direct_mark}; {gloss})"
                )
        demonstrative_span = noun_this_boundary_span(text, item, previous_item)
        if demonstrative_span:
            noun = text[demonstrative_span[0]:demonstrative_span[1]]
            demonstrative = gloss.casefold()
            demonstrative_mark = punctuation_after(text, demonstrative_span[1])
            if demonstrative_mark:
                return (
                    "PASS: Hebrew noun + demonstrative aligns through English "
                    f"'{demonstrative} {noun}' and punctuation follows ({demonstrative_mark})"
                )
            reordered = reordered_prefix_boundary(text, prefix_rows, kind)
            if reordered and reordered[1]:
                boundary, _ = reordered
                aligned_word = gloss_ending_at_boundary(text, boundary, prefix_rows)
                if not aligned_word:
                    aligned_word = text[boundary[0]:boundary[1]]
                return (
                    "PASS: reordered Hebrew prefix aligns through "
                    f"'{aligned_word}' and punctuation follows"
                )
            return (
                "CHECK punctuation after English noun following Hebrew "
                f"'{demonstrative}' ({noun})"
            )
        # Resolve repeated marked glosses from unique boundary evidence before
        # trying prefix reordering. Otherwise an earlier occurrence can be
        # mistaken for the marked one when later Hebrew glosses follow it in
        # English (for example, the repeated ``the expanse`` in Genesis 1:7).
        repeated_boundary = repeated_gloss_boundary_span(
            text, gloss,
            decode_gloss(next_item.get("e", "")) if next_item else "",
            kind,
        )
        if repeated_boundary:
            repeated_mark = punctuation_after(text, repeated_boundary[1])
            if repeated_mark:
                return (
                    "PASS: punctuation follows the uniquely aligned repeated "
                    f"gloss ({repeated_mark}; {gloss})"
                )
        repeated_reorder = repeated_gloss_reordered_prefix_boundary(text, prefix_rows)
        if repeated_reorder:
            boundary, represented = repeated_reorder
            boundary_word = text[boundary[0]:boundary[1]]
            if represented:
                return (
                    "PASS: reordered preceding Hebrew glosses align through "
                    f"'{boundary_word}' and punctuation follows"
                )

        previous_anchor = repeated_gloss_after_previous_record(
            text, gloss, previous_item
        )
        if previous_anchor:
            previous_mark = punctuation_after(text, previous_anchor[1])
            if previous_mark:
                return (
                    "PASS: punctuation follows the repeated gloss aligned after "
                    f"the preceding Hebrew gloss ({previous_mark}; {gloss})"
                )
            reordered_prior = reordered_prior_gloss_after_marked(
                text, previous_anchor, prefix_rows
            )
            if reordered_prior:
                aligned_word, mark = reordered_prior
                return (
                    "PASS: reordered preceding Hebrew gloss aligns through "
                    f"'{aligned_word}' and punctuation follows ({mark}; {gloss})"
                )
            reordered_clause = reordered_clause_boundary(text, prefix_rows)
            if reordered_clause:
                aligned_word, mark = reordered_clause
                return (
                    "PASS: reordered Hebrew phrase aligns through "
                    f"'{aligned_word}' and punctuation follows ({mark}; after '{gloss}')"
                )
            return (
                "CHECK punctuation after the repeated gloss aligned after "
                f"the preceding Hebrew gloss ({gloss})"
            )
        if repeated_reorder:
            reordered_clause = reordered_clause_boundary(text, prefix_rows)
            if reordered_clause:
                aligned_word, mark = reordered_clause
                return (
                    "PASS: reordered Hebrew phrase aligns through "
                    f"'{aligned_word}' and punctuation follows ({mark}; after '{gloss}')"
                )
            return f"CHECK punctuation at reordered Hebrew-prefix end ('{boundary_word}')"
        adjacent_reversal = reordered_adjacent_gloss_boundary(
            text, item, previous_item
        )
        if adjacent_reversal:
            boundary_span, mark = adjacent_reversal
            boundary_word = text[boundary_span[0]:boundary_span[1]]
            return (
                "PASS: reordered adjacent Hebrew glosses align through "
                f"'{boundary_word}' and punctuation follows ({mark})"
            )
        reordered_span = reordered_preceding_glosses_span(text, prefix_rows)
        if reordered_span:
            boundary_word = text[reordered_span[0]:reordered_span[1]]
            mark = punctuation_after(text, reordered_span[1])
            if mark:
                return (
                    "PASS: preceding Hebrew glosses all follow the marked gloss in "
                    f"English order; punctuation follows '{boundary_word}' ({mark})"
                )
    if kind == "ATNAH" and previous_item:
        # Resolve an adjacent reversal at the atnah itself, as in Hebrew
        # "and heard / Israel" versus English "Israel heard". The English
        # line break belongs after the prior Hebrew gloss in this reversal.
        previous_terms = [
            decode_gloss(previous_item.get("e", "")),
            decode_gloss(previous_item.get("lemma", "")),
        ]
        previous_words = next(
            (WORD_RE.findall(term) for term in previous_terms
             if term and term != "--" and WORD_RE.findall(term)),
            [],
        )
        if previous_words:
            preceding_gloss = previous_words[-1]
            reversed_boundaries = []
            for _, atnah_end in gloss_spans(text, gloss):
                following = re.search(
                    r"(?<!\w)" + re.escape(preceding_gloss) + r"(?!\w)",
                    text[atnah_end:],
                    re.I,
                )
                if not following:
                    continue
                preceding_span = (
                    atnah_end + following.start(),
                    atnah_end + following.end(),
                )
                if len(WORD_RE.findall(text[atnah_end:preceding_span[0]])) <= 2:
                    reversed_boundaries.append(preceding_span)
            if len(reversed_boundaries) == 1 and line_break_after(
                text, reversed_boundaries[0][1]
            ):
                return (
                    "PASS: adjacent Hebrew glosses are reversed in English; "
                    f"line break follows '{preceding_gloss}'"
                )
    reordered = reordered_prefix_boundary(text, prefix_rows, kind)
    if reordered:
        boundary, represented = reordered
        aligned_word = gloss_ending_at_boundary(text, boundary, prefix_rows)
        if not aligned_word:
            aligned_word = text[boundary[0]:boundary[1]]
        if represented:
            return (
                f"PASS: reordered Hebrew prefix aligns through '{aligned_word}' and "
                f"the punctuation boundary is present"
            )
        if kind == "ATNAH":
            inferred = inferred_negated_span(text, item, previous_item)
            if inferred and line_break_after(text, inferred[1]):
                return (
                    "PASS: final gloss word inferred after preceding 'not'; "
                    f"line break and punctuation present ({gloss})"
                )
            return f"CHECK LINE BREAK at reordered Hebrew-prefix end ('{aligned_word}')"
        reordered_clause = reordered_clause_boundary(text, prefix_rows)
        if reordered_clause:
            aligned_word, mark = reordered_clause
            return (
                "PASS: reordered Hebrew phrase aligns through "
                f"'{aligned_word}' and punctuation follows ({mark}; after '{gloss}')"
            )
        return f"CHECK punctuation at reordered Hebrew-prefix end ('{aligned_word}')"

    noun_this_span = noun_this_boundary_span(text, item, previous_item)
    if noun_this_span:
        noun = text[noun_this_span[0]:noun_this_span[1]]
        demonstrative = gloss.casefold()
        if kind == "ATNAH":
            if line_break_after(text, noun_this_span[1]):
                return f"PASS: Hebrew noun + '{demonstrative}' aligns to English '{demonstrative} {noun}' before the atnah line break"
            return f"CHECK LINE BREAK after English noun following Hebrew '{demonstrative}' ({noun})"
        if punctuation_after(text, noun_this_span[1]):
            return f"PASS: Hebrew noun + '{demonstrative}' aligns through English noun '{noun}' and punctuation follows"
        return f"CHECK punctuation after English noun following Hebrew '{demonstrative}' ({noun})"
    next_gloss = decode_gloss(next_item.get("e", "")) if next_item else ""
    span = repeated_gloss_boundary_span(text, gloss, next_gloss, kind)
    if not span and kind == "ZAQEF-QATAN":
        span = repeated_gloss_after_previous_record(text, gloss, previous_item)
    if not span:
        span = aligned_gloss_span(text, gloss, prefix_rows)
    ambiguous_gloss = len(gloss_spans(text, gloss)) > 1 and span is None
    trimmed_of = False
    inferred = False
    if not span:
        span = construct_trimmed_span(text, gloss)
        trimmed_of = span is not None
    if not span:
        if kind == "ATNAH" and final_gloss_word_before_newline(text, gloss):
            return f"PASS: final gloss word occurs immediately before the English line break ({gloss})"
        span = inferred_negated_span(text, item, previous_item)
        inferred = span is not None
    if not span:
        if ambiguous_gloss:
            return f"REVIEW: repeated gloss has no unique occurrence after prior Hebrew alignment ({gloss})"
        return f"REVIEW: gloss not located ({gloss or 'empty gloss'})"
    mark = punctuation_after(text, span[1])
    # English may reorder words inside the Hebrew-to-English alignment span.
    # Punctuation just before the next record's gloss can therefore represent
    # the boundary even when it does not follow this record's gloss.
    next_span = gloss_span(text, next_gloss, span[1]) if next_gloss else None
    before_next = punctuation_before(text, next_span[0]) if next_span else ""
    prior_comma = prior_initial_gloss_comma(text, previous_item)
    if prior_comma:
        prior_gloss = decode_gloss(previous_item.get("e", ""))
        return f"PASS: prior gloss begins the verse/line and its final word has a comma ({prior_gloss})"
    if kind == "ZAQEF-QATAN" and before_next:
        return (
            f"PASS: punctuation before next record's English gloss ({before_next}; "
            f"{gloss} → {next_gloss})"
        )
    if kind == "ATNAH":
        tail = text[span[1]:]
        # The line break must follow the aligned atnah phrase itself. Reordered
        # prefix glosses are handled earlier by reordered_prefix_boundary(); a
        # character-distance allowance can mistake later words for the boundary.
        if not line_break_after(text, span[1]):
            if final_gloss_word_before_newline(text, gloss):
                return f"PASS: final gloss word occurs immediately before the English line break ({gloss})"
            if "\n" in text:
                return f"CHECK LINE BREAK LOCATION: newline does not follow the aligned atnah phrase ({gloss})"
            return f"CHECK LINE BREAK: no newline ({gloss})"
        if mark:
            if inferred:
                return f"PASS: final gloss word inferred after preceding 'not'; line break and punctuation present ({gloss})"
            return f"PASS: aligned gloss has nearby line break and punctuation ({mark}; {gloss})"
        if inferred:
            return f"PASS: final gloss word inferred after preceding 'not'; line break present, punctuation optional ({gloss})"
        return f"PASS: aligned gloss has nearby line break; punctuation is optional here ({gloss})"
    if mark:
        if trimmed_of:
            return f"PASS: gloss matched after trimming terminal 'of'; punctuation follows the matched phrase ({mark}; {gloss})"
        if inferred:
            return f"PASS: final gloss word inferred after preceding 'not'; punctuation present ({mark}; {gloss})"
        return f"PASS: aligned gloss has punctuation nearby ({mark}; {gloss})"
    if inferred:
        return f"CHECK punctuation at inferred final gloss word after preceding 'not' ({gloss})"
    if trimmed_of:
        return f"CHECK punctuation: matched after trimming terminal 'of', none follows ({gloss})"
    return f"CHECK punctuation: gloss located, none immediately after ({gloss})"


def build_report(items: list[dict[str, str]], checks_only: bool = False) -> str:
    groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    for item in items:
        groups[verse_key(item)].append(item)

    lines = [
        "PUNCTUATION REVIEW CANDIDATES",
        "Generated from Hebrew accent flags; this is a review aid, not an automatic correction.",
        "Exact gloss matching can miss English/Hebrew reorderings, inflections, or split phrases.",
        "",
    ]
    if checks_only:
        lines[0] = "PUNCTUATION REVIEW — CHECKS ONLY"
    for key in sorted(groups):
        rows = groups[key]
        text = next((r.get("e_t", "") for r in rows if r.get("e_t")), "")
        if not text:
            continue
        text = text.replace("\\n", "\n").strip()
        analysis_source_text, delimiter_issue = normalize_delimited_notes(text)
        boundaries = []
        for index, item in enumerate(rows):
            if (
                index == len(rows) - 1
                and item.get("atnah") == "1"
                and item.get("z_q") == "1"
            ):
                # In the Decalogue, a final word carrying both accents is an
                # accepted coincident boundary and does not need review.
                continue
            previous_item = rows[index - 1] if index else None
            next_item = rows[index + 1] if index + 1 < len(rows) else None
            if item.get("atnah") == "1":
                boundaries.append((index, item, previous_item, next_item, "ATNAH"))
            if item.get("z_q") == "1":
                boundaries.append((index, item, previous_item, next_item, "ZAQEF-QATAN"))
        if not boundaries:
            continue
        entries = []
        for index, item, previous_item, next_item, kind in boundaries:
            atnah_index = next(
                (i for i, row in enumerate(rows) if row.get("atnah") == "1"), None
            )
            prefix_rows = rows[: index + 1]
            analysis_text = analysis_source_text
            if "\n" in analysis_source_text and atnah_index is not None:
                first_half, second_half = analysis_source_text.split("\n", 1)
                if kind == "ATNAH":
                    analysis_text = first_half + "\n"
                elif index <= atnah_index:
                    analysis_text = first_half
                else:
                    analysis_text = second_half
                    prefix_rows = rows[atnah_index + 1:index + 1]
            result = analyze_boundary(
                analysis_text, item, prefix_rows,
                previous_item, next_item, kind
            )
            if kind == "ATNAH" and "\n" in analysis_source_text:
                misplaced = misplaced_post_atnah_gloss(analysis_source_text, rows, index)
                if misplaced:
                    result = (
                        "CHECK LINE BREAK LOCATION: post-atnah Hebrew glosses "
                        f"occur before the newline ({'; '.join(misplaced)})"
                    )
                elif result.startswith(
                    "CHECK LINE BREAK LOCATION: newline does not follow the aligned atnah phrase"
                ):
                    result = (
                        "PASS: atnah gloss is reordered within the first English "
                        "segment; no excess post-atnah glosses occur before the "
                        "newline by the prefix count"
                    )
            if kind == "ATNAH" and result.startswith("REVIEW: gloss not located ("):
                # An atnah gloss found only in the second English half is
                # evidence that the existing line break may be too early.
                if "\n" in analysis_source_text:
                    first_half, second_half = analysis_source_text.split("\n", 1)
                    before_break = record_word_positions(first_half, item)
                    after_break = record_word_positions(second_half, item)
                    repeated_alignment = repeated_gloss_followed_by_next_record(
                        second_half, item, next_item
                    )
                    if (after_break or repeated_alignment) and not before_break:
                        gloss = decode_gloss(item.get("e", ""))
                        result = (
                            "CHECK LINE BREAK LOCATION: atnah gloss appears after "
                            f"the current newline ({gloss})"
                        )
            if delimiter_issue:
                result += f" | REVIEW NOTE: {delimiter_issue}; analyzed literally"
            if not checks_only or result.startswith(("CHECK", "REVIEW")) or delimiter_issue:
                hebrew_word = html.unescape(item.get("h", "")).strip()
                accent_name = "zaqef-qatan" if kind == "ZAQEF-QATAN" else "atnah"
                entries.append(
                    f"  {hebrew_word} ({accent_name}, word {item['k'].split('_')[-1]}) "
                    f"[{decode_gloss(item.get('e', ''))}]: {result}"
                )
        if checks_only and not entries:
            continue
        # Show the same normalized text used by boundary analysis, making it
        # clear that square-bracket notes were excluded and parenthetical
        # wording was retained while its delimiters were ignored.
        lines.append(
            f"{key.replace('_', ':')}  {analysis_source_text.replace(chr(10), ' / ')}"
        )
        lines.extend(entries)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _boundary_analysis(
    rows: list[dict[str, str]], text: str, index: int, item: dict[str, str], kind: str
) -> tuple[str, str, list[dict[str, str]]]:
    """Return the same scoped English text, prefix rows, and result as the report."""
    previous_item = rows[index - 1] if index else None
    next_item = rows[index + 1] if index + 1 < len(rows) else None
    atnah_index = next(
        (i for i, row in enumerate(rows) if row.get("atnah") == "1"), None
    )
    prefix_rows = rows[: index + 1]
    analysis_text = text
    if "\n" in text and atnah_index is not None:
        first_half, second_half = text.split("\n", 1)
        if kind == "ATNAH":
            analysis_text = first_half + "\n"
        elif index <= atnah_index:
            analysis_text = first_half
        else:
            analysis_text = second_half
            prefix_rows = rows[atnah_index + 1:index + 1]
    result = analyze_boundary(
        analysis_text, item, prefix_rows, previous_item, next_item, kind
    )
    return analysis_text, prefix_rows, result


def _word_sequence_count(text: str, phrase: str) -> int:
    """Count a phrase in text while ignoring punctuation and capitalization."""
    target = [word.casefold() for word in WORD_RE.findall(phrase)]
    words = [word.casefold() for word in WORD_RE.findall(text)]
    if not target:
        return 0
    return sum(
        words[index:index + len(target)] == target
        for index in range(len(words) - len(target) + 1)
    )


def build_candidate_updates(items: list[dict[str, str]]) -> str:
    """Build conservative UPDATE candidates for unique, unresolved z-q commas."""
    groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    for item in items:
        groups[verse_key(item)].append(item)

    book_texts: dict[str, list[str]] = defaultdict(list)
    for key, rows in groups.items():
        text = next((row.get("e_t", "") for row in rows if row.get("e_t")), "")
        if text:
            book_texts[key.split("_")[0]].append(text.replace("\\n", "\n").strip())

    candidates: dict[tuple[str, str, str, str], str] = {}
    skipped: dict[str, int] = defaultdict(int)
    for key, rows in groups.items():
        text = next((row.get("e_t", "") for row in rows if row.get("e_t")), "")
        if not text:
            continue
        text = text.replace("\\n", "\n").strip()
        text, _ = normalize_delimited_notes(text)
        book_no, chapter_no, verse_no = key.split("_")
        for index, item in enumerate(rows):
            if item.get("z_q") != "1":
                continue
            analysis_text, prefix_rows, result = _boundary_analysis(
                rows, text, index, item, "ZAQEF-QATAN"
            )
            # Only these two report outcomes point to a directly usable phrase:
            # a uniquely located gloss, or the full gloss at a reordered boundary.
            if result.startswith("CHECK punctuation at reordered Hebrew-prefix end"):
                reordered = reordered_prefix_boundary(
                    analysis_text, prefix_rows, "ZAQEF-QATAN"
                )
                phrase = (
                    gloss_ending_at_boundary(analysis_text, reordered[0], prefix_rows)
                    if reordered and not reordered[1]
                    else ""
                )
                spans = gloss_spans(analysis_text, phrase) if phrase else []
                if not reordered or reordered[1] or len(spans) != 1 or spans[0][1] != reordered[0][1]:
                    skipped[book_no] += 1
                    continue
                span = spans[0]
            elif result.startswith("CHECK punctuation: gloss located, none immediately after"):
                phrase = decode_gloss(item.get("e", ""))
                spans = gloss_spans(analysis_text, phrase)
                if len(spans) != 1 or punctuation_after(analysis_text, spans[0][1]):
                    skipped[book_no] += 1
                    continue
                span = spans[0]
            else:
                continue

            exact_phrase = analysis_text[span[0]:span[1]]
            tail = analysis_text[span[1]:]
            # REPLACE uses the exact phrase plus one literal space. Skip cases
            # with punctuation, line breaks, or another separator at the target.
            if not exact_phrase or not tail.startswith(" "):
                skipped[book_no] += 1
                continue
            if _word_sequence_count(text, exact_phrase) != 1:
                skipped[book_no] += 1
                continue
            candidates[(book_no, chapter_no, verse_no, exact_phrase)] = exact_phrase

    lines = [
        "-- Candidate punctuation updates generated by punctuation_audit_v2.py",
        "-- Review each statement before running it. Only unique verse-level gloss phrases are included.",
        "-- Uniqueness ignores punctuation and capitalization; ambiguous or inferred boundaries are omitted.",
        "",
    ]
    if not candidates:
        lines.append("-- No safe candidate updates found.")
    for book_no, chapter_no, verse_no, phrase in sorted(candidates):
        escaped = phrase.replace("'", "''")
        book_expr = (
            "(SELECT book_cd FROM bs_books "
            f"WHERE tnk_seq_no = {int(book_no)})"
        )
        lines.extend([
            "UPDATE dgmtext",
            f"SET eng_text = REPLACE(eng_text, '{escaped} ', '{escaped}, ')",
            f"WHERE book_cd = {book_expr}",
            f"  AND chapter_cd = '{chapter_no}'",
            f"  AND verse_cd = '{verse_no}';",
            "",
        ])
    return "\n".join(lines).rstrip() + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSON export with items list")
    parser.add_argument("output", type=Path, help="Plain-text report path")
    parser.add_argument(
        "--checks-only",
        action="store_true",
        help="include only CHECK/REVIEW boundary rows, retaining their verse text",
    )
    parser.add_argument(
        "--sql-output",
        type=Path,
        help="candidate UPDATE sidecar path (default: CANDIDATE_UPDATES.SQL beside the text report)",
    )
    args = parser.parse_args()
    items = read_items(args.input)
    report = build_report(items, checks_only=args.checks_only)
    args.output.write_text(report, encoding="utf-8")
    sql_output = args.sql_output or args.output.parent / "CANDIDATE_UPDATES.SQL"
    sql = build_candidate_updates(items)
    sql_output.write_text(sql, encoding="utf-8")
    print(f"Reviewed {len(items):,} word records; wrote {args.output} and {sql_output}.")


if __name__ == "__main__":
    main()
