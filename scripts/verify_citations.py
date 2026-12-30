#!/usr/bin/env python3
"""
verify_citations.py — Parse \\cite commands from chapters and verify against downloaded texts.

Extracts all \\cite[passage]{key} commands from chapter*.tex files,
checks whether the referenced source text has been downloaded,
and attempts to locate the cited passage within the downloaded text.

Usage:
    uv run python scripts/verify_citations.py                    # All chapters
    uv run python scripts/verify_citations.py --chapter 4        # Chapter 4 only
    uv run python scripts/verify_citations.py --key josephus:war # Single source
    uv run python scripts/verify_citations.py --summary          # Summary only
    uv run python scripts/verify_citations.py --review           # Human review report
"""

import argparse
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from source_registry import SOURCES, MODERN

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCES_DIR = PROJECT_ROOT / "sources"
REPORT_PATH = SOURCES_DIR / "verification_report.md"

SNIPPET_LENGTH = 300
DEEP_SNIPPET_LENGTH = 2000

# The location-only status vocabulary of docs/DD_0001, pinned by test_verify_citations.py.
STATUSES = (
    "LOCATED",
    "NO_PASSAGE",
    "MODERN",
    "NOT_FOUND",
    "NO_SOURCE",
    "UNKNOWN_KEY",
)

# Regex to match \cite[optional]{key} and \cite{key1,key2}
CITE_PATTERN = re.compile(
    r"\\cite"
    r"(?:\[([^\]]*)\])?"  # optional passage in brackets
    r"\{([^}]+)\}"        # one or more keys in braces
)


@dataclass
class Citation:
    """A single citation found in a .tex file."""
    file: str
    line_num: int
    key: str
    passage: str  # "" if no passage specified
    context: str  # surrounding text from the .tex file
    status: str = "PENDING"  # one of STATUSES once verify_citation() has run
    snippet: str = ""  # extracted text snippet if found
    claim_text: str = ""  # cleaned claim from .tex


def extract_citations(tex_path):
    """Extract all citations from a single .tex file."""
    citations = []
    text = tex_path.read_text(encoding="utf-8")

    for line_num, line in enumerate(text.split("\n"), 1):
        # Skip comments
        stripped = line.lstrip()
        if stripped.startswith("%"):
            continue

        for match in CITE_PATTERN.finditer(line):
            passage = match.group(1) or ""
            keys_str = match.group(2)

            # Handle multiple keys: \cite{key1,key2,key3}
            keys = [k.strip() for k in keys_str.split(",")]

            # Get context: the line of text this citation appears in
            context_line = line.strip()
            # Trim to reasonable length
            if len(context_line) > 200:
                # Find the cite command position and extract around it
                start = max(0, match.start() - 80)
                end = min(len(line), match.end() + 80)
                context_line = "..." + line[start:end].strip() + "..."

            for key in keys:
                citations.append(Citation(
                    file=tex_path.name,
                    line_num=line_num,
                    key=key,
                    passage=passage,
                    context=context_line,
                ))

    return citations


def extract_claim(tex_path, line_num):
    """Extract the manuscript's claim around a citation line.

    Reads 5 lines before and 10 lines after the citation to capture
    the full claim context including any quote blocks. Then strips
    LaTeX commands.
    """
    text = tex_path.read_text(encoding="utf-8")
    lines = text.split("\n")
    # line_num is 1-indexed
    idx = line_num - 1
    start = max(0, idx - 5)
    end = min(len(lines), idx + 11)

    # If there's a \begin{quote} after the cite, extend to \end{quote}
    for i in range(idx, min(len(lines), idx + 15)):
        if "\\begin{quote}" in lines[i]:
            # Find the matching \end{quote}
            for j in range(i + 1, min(len(lines), i + 20)):
                if "\\end{quote}" in lines[j]:
                    end = max(end, j + 2)
                    break
            break

    claim_lines = lines[start:end]
    claim_text = "\n".join(claim_lines)
    # Strip LaTeX commands but preserve text content
    claim_text = re.sub(r"\\begin\{quote\}", "", claim_text)
    claim_text = re.sub(r"\\end\{quote\}", "", claim_text)
    claim_text = re.sub(r"\\(?:emph|textit|textbf|textsc)\{([^}]*)\}", r"\1", claim_text)
    claim_text = re.sub(r"\\cite\[[^\]]*\]\{[^}]*\}", "", claim_text)
    claim_text = re.sub(r"\\cite\{[^}]*\}", "", claim_text)
    claim_text = re.sub(r"\\footnote\{[^}]*\}", "", claim_text)
    claim_text = re.sub(r"\\[a-zA-Z]+\*?\{([^}]*)\}", r"\1", claim_text)
    claim_text = re.sub(r"\\[a-zA-Z]+\*?", "", claim_text)
    claim_text = re.sub(r"[{}]", "", claim_text)
    # Collapse whitespace but preserve paragraph breaks
    claim_text = re.sub(r"[ \t]+", " ", claim_text)
    claim_text = re.sub(r"\n\s*\n", "\n", claim_text)
    return claim_text.strip()


def part_page(keyword):
    """The pattern of the registry page names that hold the part of a work a
    reference names: "nero" for Nero 16, alexander_1 to alexander_5 for
    Alexander 1.2, and, with the spaces removed, "syrianwars_12" for Syrian
    Wars 56."""
    name = re.sub(r"\s+", "", keyword.lower())
    return re.compile(rf"{re.escape(name)}(?:_\d+)?")


_PARAGRAPH_RANGE_KEYWORDS = frozenset({"chapter", "ch", "paragraph", "para", "section", "sec"})
_SINGLE_UNIT_KEYWORDS = {
    "chapter": frozenset({"chapter", "ch"}),
    "letter": frozenset({"letter", "epistle", "ep"}),
    "ep": frozenset({"ep", "epistle", "letter"}),
    "oration": frozenset({"oration", "or"}),
    "homily": frozenset({"homily", "hom"}),
}


def _ref_unit_range(ref, allowed_keywords=None):
    """Return the (start, end) top-level unit range named by ref, or None.

    A dotted or colon reference ("61.2", "49:3") targets its leading unit; a
    bare numeric reference ("100", "100--107") targets section..section_end;
    and a keyword reference ("Chapter 12", "Epistle 67") targets number when
    allowed_keywords is None or contains keyword.lower().
    """
    if not ref:
        return None
    if ref.get("book") is not None:
        return ref["book"], ref["book"]
    if ref.get("chapter") is not None:
        return ref["chapter"], ref["chapter"]
    if ref.get("section") is not None:
        start = ref["section"]
        return start, ref.get("section_end", start)
    keyword = ref.get("keyword")
    number = ref.get("number")
    if keyword and number is not None:
        if allowed_keywords is None or keyword.lower() in allowed_keywords:
            return number, number
    return None


def _single_unit_prefix(source_info, files):
    """Return the single-unit filename prefix ('chapter', 'letter', 'ep',
    'oration', or 'homily') used by a source's registered URLs or files, or None."""
    names = list(source_info.get("urls", {})) + [f.stem for f in files]
    for prefix in _SINGLE_UNIT_KEYWORDS:
        pattern = re.compile(rf"{prefix}\d+(?![\d_])")
        if any(pattern.match(name) for name in names):
            return prefix
    return None


def find_source_files(key, ref=None):
    """Find all downloaded text files for a given bib key.

    When ref names a registered part of the work (keyword "Nero" and the
    registry's "nero" page), only that part's files and general files are
    returned. Sources with first_and_last_paragraph_by_page restrict lookup to
    pages overlapping the cited unit range. Single-unit-keyed sources
    (chapterN, letterN, epN, orationN, homilyN) and book-keyed sources (bookN
    and bookNchC, via numeric refs or "Book N" keywords) restrict lookup to
    matching files plus general files to avoid wrong-file matches.
    """
    source_info = SOURCES.get(key)
    if not source_info:
        return []

    category = source_info["category"]
    safe_key = key.replace(":", "_")
    source_dir = SOURCES_DIR / category / safe_key

    if not source_dir.exists():
        return []

    files = sorted(source_dir.glob("*.txt"))

    # Restrict a reference that names a registered part of the work ("Nero 16"
    # and the "nero" page, "Alexander 1.2" and alexander_1 to alexander_5) to
    # that part's files plus general files. Another part's file can only
    # present the wrong passage: the chapter 16 marker of the Life of Augustus
    # in augustus.txt, which sorts first, located a suetonius:caesars Nero 16
    # citation although nero.txt was downloaded. A named part that was not
    # downloaded leaves only the general files to search.
    keyword = ref.get("keyword") if ref else None
    if keyword:
        part = part_page(keyword)
        parts = source_info.get("urls", {})
        if any(part.fullmatch(name.lower()) for name in parts):
            named = [f for f in files if part.fullmatch(f.stem.lower())]
            general = [f for f in files if f.stem not in parts]
            return named + general

    page_ranges = source_info.get("first_and_last_paragraph_by_page")
    if ref and page_ranges:
        unit_range = _ref_unit_range(ref, allowed_keywords=_PARAGRAPH_RANGE_KEYWORDS)
        if unit_range is not None:
            start, end = unit_range
            matching_pages = {
                page
                for page, (low, high) in page_ranges.items()
                if low <= end and start <= high
            }
            matching = [f for f in files if f.stem in matching_pages]
            general = [f for f in files if f.stem not in page_ranges]
            return matching + general

    unit_prefix = _single_unit_prefix(source_info, files) if ref else None
    if unit_prefix:
        unit_re = re.compile(rf"{unit_prefix}(\d+)(?![\d_])")
        unit_range = _ref_unit_range(ref, allowed_keywords=_SINGLE_UNIT_KEYWORDS[unit_prefix])
        general = [f for f in files if not unit_re.match(f.stem)]
        if unit_range is not None:
            start, end = unit_range
            matching = [
                f
                for f in files
                if (m := unit_re.match(f.stem)) and start <= int(m.group(1)) <= end
            ]
            return matching + general
        unit_files = [f for f in files if f not in general]
        return general + unit_files

    # Restrict to the book file matching the reference, plus general files.
    # A file for a different book can only present the wrong passage: a
    # [497] marker in book3.txt located a josephus:war 2.497--507 citation.
    book_num = None
    if ref:
        if ref.get("book") is not None:
            book_num = ref["book"]
        elif keyword and keyword.lower() == "book" and ref.get("number") is not None:
            book_num = ref["number"]
    if book_num is not None:
        book_chapter = ref.get("chapter")
        names = list(source_info.get("urls", {})) + [f.stem for f in files]
        has_book_chapters = bool(
            book_chapter is not None
            and any(re.match(rf"book{book_num}ch\d+", name) for name in names)
        )
        if has_book_chapters:
            matching = [
                f
                for f in files
                if re.match(rf"book{book_num}ch{book_chapter}(?!\d)", f.stem)
                or re.match(rf"book{book_num}(?!\d|ch\d)", f.stem)
            ]
        else:
            matching = [f for f in files if re.match(rf"book{book_num}(?!\d)", f.name)]
        general = [f for f in files if not re.match(r"book\d+", f.name)]
        return matching + general

    # A reference without a book number targets the work as a whole, so
    # general files (full.txt, english.txt, ...) are searched before
    # book-specific volumes; otherwise a bookN volume that sorts first can
    # shadow the general file with a wrong-file section-number match.
    if ref:
        general = [f for f in files if not re.match(r"book\d+", f.name)]
        books = [f for f in files if f not in general]
        return general + books

    return files


_NUMERIC_PASSAGE_RE = re.compile(
    r"^(?:§\s*)?\d+(?:[.:]\d+)*[a-z]?(?:--?\d+(?:[.:]\d+)*[a-z]?|--?[a-z])?$"
)
_NAMED_PASSAGE_RE = re.compile(
    r"^(?:Life\s+of\s+)?([A-Z][A-Za-z]+)\s+\d+(?:[.:]\d+)*(?:--?\d+(?:[.:]\d+)*)?$"
)
_THOUSANDS_GROUP_RE = re.compile(r"(?<![\d.:])\d{1,3}(?:,\d{3})+(?![\d.:])")
_CONTAINER_KEYWORDS = frozenset({"book", "part", "tome", "volume"})
_SUB_LOCATOR_KEYWORDS = frozenset({
    "appendix",
    "chapter",
    "epilogue",
    "intro",
    "introduction",
    "line",
    "note",
    "paragraph",
    "preface",
    "prologue",
    "section",
    "verse",
})


def _strip_thousands_commas(text):
    """Remove thousands-grouping commas from numerals such as '1,234'."""
    return _THOUSANDS_GROUP_RE.sub(lambda m: m.group(0).replace(",", ""), text)


def _split_on_list_commas(chunk):
    """Split chunk on commas outside thousands-grouped numerals."""
    protected = [m.span() for m in _THOUSANDS_GROUP_RE.finditer(chunk)]
    parts = []
    start = 0
    for idx, ch in enumerate(chunk):
        if ch == "," and not any(lo < idx < hi for lo, hi in protected):
            parts.append(chunk[start:idx].strip())
            start = idx + 1
    parts.append(chunk[start:].strip())
    return parts


def _expand_numeric_shorthand(parts):
    """Carry leading book/chapter prefixes forward onto shorter trailing parts
    ('7.20, 22' -> ['7.20', '7.22'], '5.30.1, 31.2, 4' -> ['5.30.1', '5.31.2', '5.31.4'])."""
    expanded = []
    active_tokens = None
    for part in parts:
        match = re.match(r"^(§\s*)?([^-]+)(--?.*)?$", part)
        sec_sign, lhs, suffix = match.group(1) or "", match.group(2), match.group(3) or ""
        tokens = re.split(r"([.:])", lhs)
        depth = (len(tokens) + 1) // 2
        active_depth = (len(active_tokens) + 1) // 2 if active_tokens else 0
        prefixed = False
        if active_tokens is not None and depth < active_depth:
            if sec_sign:
                return None
            lhs = _strip_thousands_commas(lhs)
            suffix = _strip_thousands_commas(suffix)
            tokens = re.split(r"([.:])", lhs)
            prefix_tokens = active_tokens[: 2 * (active_depth - depth)]
            lhs = f"{''.join(prefix_tokens)}{lhs}"
            tokens = prefix_tokens + tokens
            prefixed = True
        full_depth = (len(tokens) + 1) // 2
        next_tokens = tokens
        if suffix and re.search(r"[.:]", suffix):
            dash_match = re.match(r"^(--?)(.*)$", suffix)
            rhs = dash_match.group(2)
            rhs_tokens = re.split(r"([.:])", rhs)
            rhs_depth = (len(rhs_tokens) + 1) // 2
            if rhs_depth < full_depth:
                rhs_prefix_tokens = tokens[: 2 * (full_depth - rhs_depth)]
                if prefixed:
                    suffix = f"{dash_match.group(1)}{''.join(rhs_prefix_tokens)}{rhs}"
                rhs_tokens = rhs_prefix_tokens + rhs_tokens
            next_tokens = rhs_tokens
        expanded.append(f"{sec_sign}{lhs}{suffix}" if prefixed else part)
        active_tokens = next_tokens
    return expanded


def _split_comma_passages(chunk):
    """Split a comma-separated list of standalone passages while keeping
    qualified references ('Matt.~6:13, note', 'Book 1, on Timaeus 21e',
    'Book 5, Introduction 1', 'Book 1, Homily 3') and thousands-grouped
    numerals intact."""
    if "," not in chunk:
        return [chunk]
    parts = _split_on_list_commas(chunk)
    if len(parts) < 2 or any(not part for part in parts):
        return [chunk]
    if all(_NUMERIC_PASSAGE_RE.match(_strip_thousands_commas(part)) for part in parts):
        expanded = _expand_numeric_shorthand(parts)
        return expanded if expanded is not None else [chunk]
    named_matches = [_NAMED_PASSAGE_RE.match(_strip_thousands_commas(part)) for part in parts]
    if all(named_matches):
        first_kw = named_matches[0].group(1).lower()
        later_kws = [m.group(1).lower() for m in named_matches[1:]]
        if first_kw in _CONTAINER_KEYWORDS and any(kw != first_kw for kw in later_kws):
            return [chunk]
        if any(kw in _SUB_LOCATOR_KEYWORDS and kw != first_kw for kw in later_kws):
            return [chunk]
        return parts
    return [chunk]


def _ties_as_spaces(passage):
    """Read each LaTeX tie (~) as the space it prints, so "Syrian~Wars~56"
    names the same part as "Syrian Wars 56"."""
    return passage.replace("~", " ")


def split_passages(passage):
    """Split a semicolon- or comma-separated multi-passage reference into individual passages."""
    if not passage:
        return []
    result = []
    for chunk in passage.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        result.extend(_split_comma_passages(chunk))
    return result


def manuscript_sort_key(name):
    """Sort manuscript files in book order: preface, chapter1..N, epilogue."""
    if name == "preface.tex":
        return (0, 0, name)
    chapter_match = re.fullmatch(r"chapter(\d+)\.tex", name)
    if chapter_match:
        return (1, int(chapter_match.group(1)), name)
    if name == "epilogue.tex":
        return (2, 0, name)
    return (3, 0, name)


def collect_manuscript_files(project_root=None):
    """Return manuscript .tex files in book order: preface, chapters, epilogue."""
    root = Path(project_root) if project_root is not None else PROJECT_ROOT
    candidates = []
    preface = root / "preface.tex"
    if preface.is_file():
        candidates.append(preface)
    chapters = sorted(
        root.glob("chapter*.tex"), key=lambda p: manuscript_sort_key(p.name)
    )
    candidates.extend(chapters)
    epilogue = root / "epilogue.tex"
    if epilogue.is_file():
        candidates.append(epilogue)
    return candidates


def normalize_ref(passage):
    """Parse a passage reference into searchable components.

    Examples:
        "4.618"       -> book=4, section=618
        "18.1--10"    -> book=18, section=1
        "2.117--118"  -> book=2, section=117
        "5.19.4"      -> book=5, chapter=19, section=4
        "25:1--5"     -> chapter=25, section=1, section_end=5
        "3.39"        -> book=3, section=39
        "§14"         -> section=14
        "83--84"      -> section=83
        "Vision 1--4" -> keyword="Vision", number=1
        "Book 1"      -> keyword="Book", number=1
        "Life of Sertorius 26" -> keyword="Sertorius", number=26
        "Syrian Wars 56" -> keyword="Syrian Wars", number=56
        "13.27"       -> book=13, section=27
    """
    passage = _ties_as_spaces(passage).strip()
    if not passage:
        return {}

    # Isolate the first sub-reference before range parsing so a later passage's
    # range end ("18.159; 19.276--277" or "4.10, 8.30--31") cannot leak into
    # the first reference.
    sub_passages = split_passages(passage)
    if not sub_passages:
        return {}
    passage = _strip_thousands_commas(sub_passages[0])

    result = {}

    # Handle "Life of Sertorius 26" style
    life_match = re.match(r"Life\s+of\s+(\w+)\s+(\d+)", passage)
    if life_match:
        result["keyword"] = life_match.group(1)
        result["number"] = int(life_match.group(2))
        return result

    # Handle qualified comma refs: "Book 5, Introduction 1", "Matt.~6:13, note"
    if "," in passage:
        parts = [p.strip() for p in passage.split(",")]
        # Parse first part as primary, store all parts for search
        result = normalize_ref(parts[0])
        result["extra_keywords"] = []
        for part in parts[1:]:
            sub = normalize_ref(part)
            if sub.get("keyword") and sub.get("number"):
                result["extra_keywords"].append(sub)
        return result

    # The numeric reading below skips the name and takes the bare section 56,
    # which located Appian's Syrian Wars 56 at Civil Wars 1.56.
    part_in_words_match = re.match(r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\s+(\d+)(?:--?\d+)?$", passage)
    if part_in_words_match:
        result["keyword"] = part_in_words_match.group(1)
        result["number"] = int(part_in_words_match.group(2))
        return result

    # Handle "Vision 1--4", "Book 1", "Similitude 9" style
    keyword_match = re.match(r"([A-Za-z]+)\s+(\d+)", passage)
    if keyword_match and not re.match(r"\d", passage):
        result["keyword"] = keyword_match.group(1)
        result["number"] = int(keyword_match.group(2))
        return result

    # Handle §14 style
    section_match = re.match(r"§\s*(\d+)", passage)
    if section_match:
        result["section"] = int(section_match.group(1))
        return result

    # Handle numeric references: "5.19.4", "18.1--10", "4.618", "83--84"
    # Keep the range end: a chunked text may mark a later section of the
    # range when the start falls mid-chunk (josephus:war 2.497--507 carries
    # a [507] marker but no [497]).
    range_match = re.search(r"(\d+)--?(\d+)\s*$", passage)
    if range_match and int(range_match.group(2)) > int(range_match.group(1)):
        result["section_end"] = int(range_match.group(2))
    # Remove range suffixes: "1--10" -> "1"
    clean = re.sub(r"--?\d+", "", passage)

    parts = re.findall(r"\d+", clean)
    if len(parts) >= 3:
        result["book"] = int(parts[0])
        result["chapter"] = int(parts[1])
        result["section"] = int(parts[2])
    elif len(parts) == 2:
        if re.search(r"\d+:\d+", clean):
            result["chapter"] = int(parts[0])
            result["section"] = int(parts[1])
        else:
            result["book"] = int(parts[0])
            result["section"] = int(parts[1])
    elif len(parts) == 1:
        result["section"] = int(parts[0])

    return result


def search_passage_in_text(text, passage, key, deep=False, hints_only=False):
    """Search for a passage reference within downloaded text. Returns snippet or empty string."""
    ref = normalize_ref(passage)
    if not ref:
        return ""

    max_snippet = DEEP_SNIPPET_LENGTH if deep else SNIPPET_LENGTH
    lines = text.split("\n")
    total_text = text

    section = ref.get("section")
    chapter = ref.get("chapter")
    book = ref.get("book")
    keyword = ref.get("keyword")
    number = ref.get("number")

    # Strategy 1: Translation-specific hints from the source registry. These
    # avoid false matches in front matter when downloaded texts omit the
    # pagination used by the citation.
    source_info = SOURCES.get(key, {})
    passage_hints = source_info.get("passage_hints", {})
    hint_patterns = passage_hints.get(_ties_as_spaces(passage).strip()) or (
        passage_hints.get(section, []) if section else []
    )
    hint_line = _find_pattern_line(lines, hint_patterns)
    if hint_line is not None:
        return _extract_snippet(lines, hint_line, max_snippet, deep)
    if hints_only:
        return ""

    # Strategy 2: Narrow multi-book files to the cited book and three-part
    # Book.Chapter.Section citations to the cited chapter before searching for
    # section numbers, so 2.73 in a full.txt does not land on Book 1 section 73
    # and 5.30.3 does not land on Chapter 1 section 3.
    search_start, search_end = _narrow_to_book(lines, book) if book else (0, len(lines))
    scoped_lines = lines[search_start:search_end]

    if chapter:
        ch_span = _narrow_to_chapter(lines, search_start, search_end, chapter)
        if ch_span is None and not book:
            ch_span = _narrow_to_bare_chapter(lines, search_start, search_end, chapter)
        if ch_span is not None:
            ch_start, ch_end = ch_span
            body_lines = lines[ch_start + 1 : ch_end]
            if section:
                sec_end = ref.get("section_end", section)
                sec_patterns = [
                    rf"^\s*{chapter}:{candidate}\b"
                    for candidate in range(section, min(sec_end, section + 50) + 1)
                ]
                sec_patterns.extend(_section_patterns(section, sec_end))
                rel = _find_pattern_line(body_lines, sec_patterns)
                if rel is not None:
                    return _extract_snippet(lines, ch_start + 1 + rel, max_snippet, deep)
            return _extract_snippet(lines, ch_start, max_snippet, deep)
        if _has_chapter_headings(lines, search_start, search_end) or (
            not book and chapter > 1 and _has_bare_chapter_headings(lines, search_start, search_end)
        ):
            return ""
    elif book and section and (search_start, search_end) == (0, len(lines)):
        # Single-book texts like suetonius:claudius (full.txt) use bare chapter
        # headings ("25" followed by "1"); when citing "25.4" (parsed as book=25,
        # section=4), narrow to chapter 25 if section 4 appears inside it.
        bare_span = _narrow_to_bare_chapter(lines, search_start, search_end, book)
        if bare_span is not None:
            bare_start, bare_end = bare_span
            body_lines = lines[bare_start + 1 : bare_end]
            sec_patterns = _section_patterns(section, ref.get("section_end", section))
            rel = _find_pattern_line(body_lines, sec_patterns)
            if rel is not None:
                return _extract_snippet(lines, bare_start + 1 + rel, max_snippet, deep)

    search_patterns = []

    if keyword and number:
        # "Vision 1", "Similitude 9", "Chapter 14"
        search_patterns.append(rf"{keyword}\s+{number}\b")
        search_patterns.append(rf"{keyword}\s+{_roman(number)}\b")
        # Ordinal words: "Third Vision", "Ninth Similitude"
        ord_word = _ordinal(number)
        if ord_word:
            search_patterns.append(rf"{ord_word}\s+{keyword}")
            # Also try "Fourth Chapter" (ordinal before Chapter, common in older translations)
            search_patterns.append(rf"{ord_word}\s+Chapter")
        # Standalone number on its own line (e.g., Plutarch chapter "26")
        search_patterns.append(rf"^\s*{number}\s*$")
        search_patterns.append(rf"Chapter\s+{number}\b")

    # Also search for extra_keywords from qualified comma refs
    for extra in ref.get("extra_keywords", []):
        ek, en = extra.get("keyword"), extra.get("number")
        if ek and en:
            search_patterns.append(rf"{ek}\s+{en}\b")
            search_patterns.append(rf"{ek}\s+{_roman(en)}\b")
            ord_word = _ordinal(en)
            if ord_word:
                search_patterns.append(rf"{ord_word}\s+{ek}")

    major = book if (book and not chapter) else (chapter if (chapter and not book) else None)
    if major and section and (search_start, search_end) == (0, len(lines)):
        registered_pattern = source_info.get("section_pattern", "")
        has_colon_section = r"(\d+:\d+)" in registered_pattern
        for candidate in range(section, min(ref.get("section_end", section), section + 50) + 1):
            if has_colon_section:
                search_patterns.append(
                    rf"^\s*{registered_pattern.replace(r'(\d+:\d+)', rf'{major}:{candidate}\b')}"
                )
            search_patterns.append(rf"^\s*{major}:{candidate}\b")
            search_patterns.append(rf"^\s*{major}\.{candidate}\b")

    if section:
        search_patterns.extend(_section_patterns(section, ref.get("section_end", section)))

    # A bare "Book X" heading match is deliberately not in the pattern list:
    # it says nothing about the cited section, and a truncated or wrong file
    # would still report LOCATED on its heading alone (found on josephus:war
    # 2.497--507 against a book2.txt that ended at section 65).

    if chapter and section:
        search_patterns.append(rf"Chapter\s+(?:{chapter}|{_roman(chapter)})\b")

    match_line = _find_pattern_line(scoped_lines, search_patterns)
    if match_line is not None:
        return _extract_snippet(lines, search_start + match_line, max_snippet, deep)

    # Strategy 3: Broad keyword search for distinctive terms
    # e.g., for Josephus war 4.618, search for "Vespasian" near "618"
    if section and section > 100:
        # For large section numbers, just search for the number
        pattern = rf"\b{section}\b"
        match_line = _find_pattern_line(scoped_lines, [pattern], flags=0)
        if match_line is not None:
            before, after = (3, 20) if deep else (1, 3)
            return _extract_snippet(
                lines,
                search_start + match_line,
                max_snippet,
                deep,
                before=before,
                after=after,
            )

    # Strategy 4: nearest preceding chunk marker. Perseus renders one
    # marker per chunk, so a cited section usually sits inside a chunk
    # whose start marker precedes it (War book 4 carries 77 markers for
    # its ~650 sections; 4.317 falls in the chunk marked [314]). Anchor
    # at the closest marker at or before the cited section and name the
    # anchor, so the review reads from a stated nearby point rather than
    # taking the snippet as the section itself.
    if section:
        anchor = _nearest_preceding_marker(scoped_lines, section)
        if anchor is not None:
            marker, index = anchor
            snippet = _extract_snippet(
                lines, search_start + index, max_snippet, deep, after=40 if deep else 12
            )
            return f"(from the chunk marked [{marker}]) {snippet}"

    return ""


def _section_patterns(section, section_end):
    """Common section numbering patterns for a section or short range.

    Line-anchored headings, standalone numbers, and explicit markers run before
    inline punctuation fallbacks so a mid-line reference cannot beat a heading
    or standalone page number elsewhere in the file.
    """
    candidates = range(section, min(section_end, section + 50) + 1)
    primary = []
    inline = []
    for number in candidates:
        primary.extend([
            rf"^\s*Chapter\s+{number}\b",
            rf"^\s*Section\s+{number}\b",
            rf"^\s*{number}\.\s",
            rf"^\s*{number}\.$",
            rf"^\s*{number}\s*$",
            rf"\[{number}\]",
            rf"§\s*{number}\b",
            rf"Chapter\s+{number}\b",
            rf"Section\s+{number}\b",
        ])
        inline.extend([
            rf"\b{number}\.\s",
            rf"\b{number}\.$",
            rf"\b{number}\)",
        ])
    return primary + inline


def _narrow_to_book(lines, book):
    """Return (start, end) line bounds for the cited book in a multi-book text.

    Takes the last matching BOOK heading so a table of contents at the top of
    the file does not capture the slice. Returns (0, len(lines)) when the file
    carries no matching book heading.
    """
    target = re.compile(rf"^\s*BOOK\s+(?:{book}|{_roman(book)})\b", re.IGNORECASE)
    any_book = re.compile(r"^\s*BOOK\s+(?:\d+|[IVXLCDM]+)\b", re.IGNORECASE)
    matches = [i for i, line in enumerate(lines) if target.match(line)]
    if not matches:
        return 0, len(lines)
    start = matches[-1]
    for i in range(start + 1, len(lines)):
        if any_book.match(lines[i]):
            return start, i
    return start, len(lines)


_ANY_CHAPTER_HEADING_RE = re.compile(r"^\s*Chapter\s+(?:\d+|[IVXLCDM]+)\b", re.IGNORECASE)


def _has_chapter_headings(lines, start, end):
    """Return True when lines[start:end] contains any Chapter N heading."""
    return any(_ANY_CHAPTER_HEADING_RE.match(lines[i]) for i in range(start, end))


def _narrow_to_chapter(lines, start, end, chapter):
    """Return (ch_start, ch_end) for Chapter N / Roman N inside lines[start:end],
    or None if no chapter heading matches."""
    target = re.compile(rf"^\s*Chapter\s+(?:{chapter}|{_roman(chapter)})\b", re.IGNORECASE)
    matches = [i for i in range(start, end) if target.match(lines[i])]
    if not matches:
        return None
    ch_start = matches[-1]
    for i in range(ch_start + 1, end):
        if _ANY_CHAPTER_HEADING_RE.match(lines[i]):
            return ch_start, i
    return ch_start, end


def _is_lacuscurtius_footnote_line(lines, index):
    """Return True when lines[index] is a bare LacusCurtius footnote number.

    Bill Thayer's LacusCurtius pages place U+2060 (word joiner) before inline
    footnote superscripts and a floral heart bullet (U+2766, or its UTF-8/Latin-1
    mojibake) before endnote numbers, so clean_html_to_text() puts each footnote
    number on its own line immediately after one of those markers.
    """
    if index <= 0 or not lines[index].strip().isdigit():
        return False
    prev = lines[index - 1]
    return prev.endswith("\u2060") or prev.strip() in ("\u2766", "â\x9d¦")


def _is_bare_chapter_start(lines, index, end):
    """Return True when lines[index] is a bare chapter number followed by
    section 1 ('<ch>\\n1' or '<ch>\\n[\\n1\\n]')."""
    if index >= end - 1 or not lines[index].strip().isdigit():
        return False
    if _is_lacuscurtius_footnote_line(lines, index):
        return False
    if lines[index + 1].strip() == "1":
        return True
    return (
        index + 3 < end
        and lines[index + 1].strip() == "["
        and lines[index + 2].strip() == "1"
        and lines[index + 3].strip().startswith("]")
    )


def _has_bare_chapter_headings(lines, start, end):
    """Return True when lines[start:end] contains any bare chapter heading."""
    return any(_is_bare_chapter_start(lines, i, end) for i in range(start, end - 1))


def _narrow_to_bare_chapter(lines, start, end, chapter):
    """Return (ch_start, ch_end) for a bare chapter heading ('<chapter>'
    followed by section or bracketed verse 1) inside lines[start:end], or None."""
    target = str(chapter)
    ch_start = None
    for i in range(start, end - 1):
        if lines[i].strip() == target and _is_bare_chapter_start(lines, i, end):
            ch_start = i
            break
    if ch_start is None:
        return None
    for i in range(ch_start + 2, end - 1):
        if _is_bare_chapter_start(lines, i, end) and int(lines[i].strip()) > chapter:
            return ch_start, i
    return ch_start, end


# A chunk marker more than this far before the cited section is treated as
# unrelated numbering rather than the containing chunk (the largest gap
# between consecutive markers in the rebuilt Josephus caches is 34).
MAX_MARKER_DISTANCE = 40


def _nearest_preceding_marker(lines, section):
    """Return (marker, line_index) for the closest section marker at or
    before the cited section, or None. Chunk markers increase through the
    file, so only markers larger than every earlier marker count: numbers
    that reset (per-chapter subsection numbering, page numbers) never form
    such a record and must not anchor a citation. Fewer than three record
    markers means the file has no chunk structure to anchor against."""
    records = []
    highest = 0
    for index, line in enumerate(lines):
        numbers = [int(m.group(1)) for m in re.finditer(r"\[\s*(\d+)\s*\]", line)]
        m = re.match(r"^\s*(\d+)\s*$", line)
        if m:
            numbers.append(int(m.group(1)))
        for number in numbers:
            if number > highest:
                highest = number
                records.append((number, index))
    if len(records) < 3:
        return None
    candidates = [
        (marker, index)
        for marker, index in records
        if marker <= section and section - marker <= MAX_MARKER_DISTANCE
    ]
    if not candidates:
        return None
    return max(candidates)


def _find_pattern_line(lines, patterns, flags=re.IGNORECASE):
    """Return the first line index matching the first applicable pattern."""
    for pattern in patterns:
        is_bare_number = bool(re.fullmatch(r"\^\\s\*\d+\\s\*\$", pattern))
        for index, line in enumerate(lines):
            if is_bare_number and _is_lacuscurtius_footnote_line(lines, index):
                continue
            if re.search(pattern, line, flags):
                return index
    return None


def _extract_snippet(lines, index, max_snippet, deep, before=None, after=None):
    """Extract a bounded block around a matched source line."""
    if before is None:
        before = 5 if deep else 2
    if after is None:
        after = 40 if deep else 5
    start = max(0, index - before)
    end = min(len(lines), index + after)
    snippet = "\n".join(lines[start:end])
    if len(snippet) > max_snippet:
        return snippet[:max_snippet] + "..."
    return snippet


def _roman(n):
    """Convert integer to Roman numeral string."""
    vals = [
        (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
        (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
        (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
    ]
    result = ""
    for value, numeral in vals:
        while n >= value:
            result += numeral
            n -= value
    return result


_ORDINALS = {
    1: "First", 2: "Second", 3: "Third", 4: "Fourth", 5: "Fifth",
    6: "Sixth", 7: "Seventh", 8: "Eighth", 9: "Ninth", 10: "Tenth",
    11: "Eleventh", 12: "Twelfth", 13: "Thirteenth", 14: "Fourteenth",
    15: "Fifteenth", 16: "Sixteenth", 17: "Seventeenth", 18: "Eighteenth",
    19: "Nineteenth", 20: "Twentieth", 21: "Twenty-First", 22: "Twenty-Second",
}


def _ordinal(n):
    """Convert integer to ordinal word (e.g., 3 -> 'Third')."""
    return _ORDINALS.get(n, "")


def locate_passage(key, passage, source_files, deep=False):
    """Return the first file holding passage and its snippet, or (None, "").

    Registered hints pin the exact passage, so they are tried across every
    file of the source before section numbers are tried in source_files: a
    bare number matching in an earlier file must not win over the hinted
    passage in a later one, as footnote marker 44 in book15.txt would win
    over Annals 15.44 in book15b.txt. A hinted passage may also sit in a file
    outside the cited book's number when the source's page split does not
    follow the citation's edition numbering (cassiusdio 66.15 sits on the
    "65" page).
    """
    for hints_only, files in ((True, find_source_files(key)), (False, source_files)):
        for fpath in files:
            text = fpath.read_text(encoding="utf-8", errors="replace")
            snippet = search_passage_in_text(
                text, passage, key, deep=deep, hints_only=hints_only
            )
            if snippet:
                return fpath, snippet
    return None, ""


def verify_citation(citation, deep=False):
    """Verify a single citation against downloaded sources."""
    key = citation.key

    # Check if source exists in registry
    if key not in SOURCES:
        citation.status = "UNKNOWN_KEY"
        return

    source_info = SOURCES[key]
    sub_passages = split_passages(citation.passage)

    # Multi-passage citations ("\cite[18.159; 19.276--277]{josephus:ant}",
    # "\cite[7.20, 7.22]{hippolytus:refutatio}") locate each sub-passage
    # independently so later passages are never dropped and range ends never
    # leak across separators.
    if len(sub_passages) > 1:
        all_files = find_source_files(key)
        if not all_files:
            if source_info["category"] == MODERN:
                citation.status = "MODERN"
                citation.snippet = f"See sources/modern/README.md — {source_info.get('obtain', '')}"
            else:
                citation.status = "NO_SOURCE"
            return

        located_snippets = []
        missing_passages = []
        for sub in sub_passages:
            sub_ref = normalize_ref(sub)
            sub_files = find_source_files(key, ref=sub_ref)
            fpath, snippet = locate_passage(key, sub, sub_files, deep=deep)
            if fpath:
                located_snippets.append(f"[{sub} — {fpath.name}] {snippet}")
            else:
                missing_passages.append(sub)

        if not missing_passages:
            citation.status = "LOCATED"
            citation.snippet = "\n\n".join(located_snippets)
            return

        citation.status = "NOT_FOUND"
        missing_str = ", ".join(missing_passages)
        header = f"Passage(s) not located: {missing_str}."
        if located_snippets:
            citation.snippet = f"{header}\n\n" + "\n\n".join(located_snippets)
        else:
            citation.snippet = f"Searched {len(all_files)} file(s). {header}"
        return

    single_passage = sub_passages[0] if sub_passages else ""

    # Modern works: check if downloaded text exists, otherwise mark as MODERN
    if source_info["category"] == MODERN:
        ref = normalize_ref(single_passage) if single_passage else None
        source_files = find_source_files(key, ref=ref)
        if not source_files:
            citation.status = "MODERN"
            citation.snippet = f"See sources/modern/README.md — {source_info.get('obtain', '')}"
            return
        # Has downloaded text — fall through to normal verification

    # Find downloaded files (prioritize matching book file)
    ref = normalize_ref(single_passage) if single_passage else None
    source_files = find_source_files(key, ref=ref)
    if not source_files:
        citation.status = "NO_SOURCE"
        return

    # If no passage specified, just confirm source exists
    if not single_passage:
        citation.status = "NO_PASSAGE"
        citation.snippet = f"Source downloaded ({len(source_files)} files). No specific passage to verify."
        return

    fpath, snippet = locate_passage(key, single_passage, source_files, deep=deep)
    if fpath:
        citation.status = "LOCATED"
        citation.snippet = f"[{fpath.name}] {snippet}"
        return

    citation.status = "NOT_FOUND"
    citation.snippet = f"Searched {len(source_files)} file(s). Passage '{citation.passage}' not located."


def generate_report(citations, output_path):
    """Generate a Markdown verification report."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Group by status
    by_status = {}
    for c in citations:
        by_status.setdefault(c.status, []).append(c)

    # Group by chapter
    by_chapter = {}
    for c in citations:
        by_chapter.setdefault(c.file, []).append(c)

    lines = [
        "# Citation Verification Report",
        "",
        f"Generated by `verify_citations.py`",
        "",
        "## Summary",
        "",
        f"| Status | Count |",
        f"|--------|-------|",
    ]

    for status in STATUSES:
        count = len(by_status.get(status, []))
        if count > 0:
            lines.append(f"| {status} | {count} |")

    lines.append(f"| **TOTAL** | **{len(citations)}** |")
    lines.append("")

    # Status legend
    lines.extend([
        "### Status Legend",
        "",
        "- **LOCATED**: Passage located in downloaded text (human review required)",
        "- **NO_PASSAGE**: Source downloaded but no specific passage cited (general reference)",
        "- **MODERN**: Copyrighted modern work (see sources/modern/README.md)",
        "- **NOT_FOUND**: Source downloaded but passage not located (may need manual check)",
        "- **NO_SOURCE**: Source not yet downloaded",
        "- **UNKNOWN_KEY**: Bibliography key not in source_registry.py",
        "",
    ])

    # Detailed results by chapter (in book order: preface, chapters, epilogue)
    for chapter_file in sorted(by_chapter.keys(), key=manuscript_sort_key):
        chapter_cites = by_chapter[chapter_file]
        lines.append(f"## {chapter_file}")
        lines.append("")

        for c in sorted(chapter_cites, key=lambda x: x.line_num):
            status_icon = {
                "LOCATED": "OK",
                "NO_PASSAGE": "~~",
                "MODERN": "$$",
                "NOT_FOUND": "??",
                "NO_SOURCE": "!!",
                "UNKNOWN_KEY": "XX",
            }.get(c.status, "??")

            passage_str = f"[{c.passage}]" if c.passage else ""
            lines.append(f"### [{status_icon}] `\\cite{passage_str}{{{c.key}}}` (line {c.line_num})")
            lines.append("")
            lines.append(f"**Status:** {c.status}")
            lines.append("")

            if c.snippet:
                snippet_cap = 500 * max(1, len(split_passages(c.passage)))
                lines.append(f"**Detail:**")
                lines.append(f"```")
                lines.append(c.snippet[:snippet_cap])
                lines.append(f"```")
                lines.append("")

            # Show context from the .tex file
            lines.append(f"**TeX context:** `{c.context[:150]}`")
            lines.append("")

    report = "\n".join(lines)
    output_path.write_text(report, encoding="utf-8")
    return report


REVIEW_REPORT_PATH = SOURCES_DIR / "citation_review.html"


def _html_escape(text):
    """Escape HTML special characters."""
    return (text
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;"))


def _source_description(citation):
    """Build the right-column content for a citation.

    LOCATED: show the source passage text.
    NO_PASSAGE: general reference — show source title/author.
    MODERN: copyrighted — show obtain instructions.
    NOT_FOUND: passage not located — note for reviewer.
    NO_SOURCE / UNKNOWN_KEY: source not downloaded or unknown.
    """
    source_info = SOURCES.get(citation.key, {})
    title = source_info.get("title", citation.key)
    author = source_info.get("author", "")

    if citation.status == "LOCATED":
        return _html_escape(citation.snippet)

    if citation.status == "NO_PASSAGE":
        desc = f"General reference to: {author}, {title}" if author else f"General reference to: {title}"
        if citation.snippet:
            desc += f"\n\n{citation.snippet}"
        return _html_escape(desc)

    if citation.status == "MODERN":
        obtain = source_info.get("obtain", "See sources/modern/README.md")
        return _html_escape(f"Modern copyrighted work: {author}, {title}\n\n{obtain}")

    if citation.status == "NOT_FOUND":
        return _html_escape(f"Source downloaded but passage not located.\n\n{citation.snippet}")

    if citation.status == "NO_SOURCE":
        return _html_escape(f"Source not yet downloaded.\nRun: uv run python scripts/download_sources.py")

    return _html_escape(f"Unknown key: {citation.key}")


def generate_review_report(citations, output_path):
    """Generate an HTML side-by-side review report.

    Left column: what the manuscript claims (cleaned LaTeX context).
    Right column: what the source says (passage text, or description
    for general references / modern works).

    Semantic verification — whether the right column supports the left
    column — is NOT done by this script. That requires a skilled LLM or
    a human scholar reviewing each pair with full context.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Group by chapter file
    by_chapter = {}
    for c in citations:
        by_chapter.setdefault(c.file, []).append(c)

    # Count by status
    status_counts = {}
    for c in citations:
        status_counts[c.status] = status_counts.get(c.status, 0) + 1

    html_parts = [HTML_REPORT_HEAD]

    # Summary table
    html_parts.append('<div class="summary">')
    html_parts.append("<h2>Summary</h2>")
    html_parts.append("<table><tr><th>Status</th><th>Count</th><th>Meaning</th></tr>")
    status_meanings = {
        "LOCATED": "Passage found in downloaded text — needs semantic review",
        "NO_PASSAGE": "General reference, no specific passage cited",
        "MODERN": "Copyrighted modern work — not downloadable",
        "NOT_FOUND": "Source downloaded but passage not located",
        "NO_SOURCE": "Source not yet downloaded",
        "UNKNOWN_KEY": "Bibliography key not in source_registry.py",
    }
    for status in STATUSES:
        count = status_counts.get(status, 0)
        if count > 0:
            html_parts.append(
                f"<tr><td><code>{status}</code></td>"
                f"<td>{count}</td>"
                f"<td>{status_meanings.get(status, '')}</td></tr>"
            )
    html_parts.append(f"<tr><td><strong>TOTAL</strong></td><td><strong>{len(citations)}</strong></td><td></td></tr>")
    html_parts.append("</table></div>")

    # Citations by chapter (in book order: preface, chapters, epilogue)
    entry_num = 0
    for chapter_file in sorted(by_chapter.keys(), key=manuscript_sort_key):
        chapter_cites = by_chapter[chapter_file]
        html_parts.append(f'<h2 class="chapter-heading">{_html_escape(chapter_file)}</h2>')

        for c in sorted(chapter_cites, key=lambda x: x.line_num):
            entry_num += 1
            passage_str = f"[{_html_escape(c.passage)}]" if c.passage else ""
            cite_cmd = f"\\cite{passage_str}{{{_html_escape(c.key)}}}"

            status_class = c.status.lower().replace("_", "-")

            # Left: manuscript claim
            claim = _html_escape(c.claim_text) if c.claim_text else _html_escape(c.context)

            # Right: source text or description
            source = _source_description(c)

            html_parts.append(f'<div class="entry {status_class}">')
            html_parts.append(
                f'<div class="entry-header">'
                f'<span class="entry-num">#{entry_num}</span> '
                f'<code>{cite_cmd}</code> '
                f'<span class="meta">line {c.line_num}</span> '
                f'<span class="status-badge {status_class}">{c.status}</span>'
                f'</div>'
            )
            html_parts.append('<div class="columns">')
            html_parts.append(f'<div class="col manuscript"><h3>Manuscript</h3><pre>{claim}</pre></div>')
            html_parts.append(f'<div class="col source"><h3>Source</h3><pre>{source}</pre></div>')
            html_parts.append('</div></div>')

    html_parts.append("</body></html>")

    report = "\n".join(html_parts)
    output_path.write_text(report, encoding="utf-8")
    print(f"\nReview report written to: {output_path}")
    print(f"  {entry_num} citations ready for review")
    return report


HTML_REPORT_HEAD = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Citation Review Report</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: 'Georgia', serif; background: #f5f5f0; color: #222; padding: 24px; max-width: 1600px; margin: 0 auto; }
  h1 { font-size: 1.6em; margin-bottom: 8px; }
  h2 { font-size: 1.3em; margin: 32px 0 12px; border-bottom: 2px solid #333; padding-bottom: 4px; }
  .process { background: #fff; border: 1px solid #ccc; border-radius: 6px; padding: 16px 20px; margin: 16px 0 32px; line-height: 1.6; }
  .process h2 { border: none; margin: 0 0 8px; font-size: 1.1em; }
  .process ol { margin-left: 20px; }
  .process li { margin-bottom: 6px; }
  .process .note { background: #fff3cd; border-left: 4px solid #856404; padding: 8px 12px; margin-top: 12px; font-size: 0.92em; }
  .summary table { border-collapse: collapse; margin: 8px 0; }
  .summary th, .summary td { border: 1px solid #aaa; padding: 4px 12px; text-align: left; }
  .summary th { background: #e8e8e0; }
  .chapter-heading { margin-top: 40px; }
  .entry { background: #fff; border: 1px solid #ddd; border-radius: 6px; margin: 16px 0; padding: 0; overflow: hidden; }
  .entry-header { background: #e8e8e0; padding: 8px 14px; font-size: 0.95em; border-bottom: 1px solid #ddd; }
  .entry-num { font-weight: bold; }
  .meta { color: #666; font-size: 0.9em; }
  .status-badge { display: inline-block; padding: 1px 8px; border-radius: 3px; font-size: 0.85em; font-weight: bold; margin-left: 8px; }
  .status-badge.located { background: #d4edda; color: #155724; }
  .status-badge.no-passage { background: #fff3cd; color: #856404; }
  .status-badge.modern { background: #d1ecf1; color: #0c5460; }
  .status-badge.not-found { background: #f8d7da; color: #721c24; }
  .status-badge.no-source { background: #f8d7da; color: #721c24; }
  .status-badge.unknown-key { background: #e2e3e5; color: #383d41; }
  .columns { display: flex; gap: 0; min-height: 120px; }
  .col { flex: 1; padding: 12px 16px; overflow-x: auto; }
  .col.manuscript { border-right: 2px solid #ccc; background: #fafaf5; }
  .col.source { background: #f5f8fa; }
  .col h3 { font-size: 0.9em; text-transform: uppercase; color: #555; letter-spacing: 0.5px; margin-bottom: 8px; }
  .col pre { white-space: pre-wrap; word-wrap: break-word; font-family: 'Georgia', serif; font-size: 0.93em; line-height: 1.5; }
</style>
</head>
<body>
<h1>Citation Review Report</h1>

<div class="process">
<h2>Three-Step Verification Process</h2>
<ol>
<li><strong>Download</strong> (automated) &mdash; <code>uv run python scripts/download_sources.py</code> fetches
    all public-domain source texts to <code>sources/</code>. Anyone can reproduce this step.</li>
<li><strong>Extract &amp; Present</strong> (automated) &mdash; <code>uv run python scripts/verify_citations.py --review</code>
    extracts every <code>\\cite</code> command, locates the referenced passage in the downloaded text, and
    generates this side-by-side report. Left column = what the manuscript claims. Right column = what the
    source says (the actual passage for specific citations, or source metadata for general references).</li>
<li><strong>Semantic Verification</strong> (human or expert LLM) &mdash; A skilled reviewer reads each pair and
    judges whether the manuscript&rsquo;s claim accurately represents the source. This step is <em>never</em>
    automated by pattern matching, keyword extraction, or similarity scoring. It requires understanding
    the full context of both the argument and the source.</li>
</ol>
<div class="note">
<strong>Why not automate step 3?</strong> Keyword overlap and string similarity give false confidence.
A passage can share every keyword with a claim and still misrepresent it, or share no keywords and
accurately convey the meaning. Semantic accuracy requires judgment, not string matching.
</div>
</div>
"""


def main():
    parser = argparse.ArgumentParser(
        description="Verify citations in chapter files against downloaded source texts."
    )
    parser.add_argument(
        "--chapter",
        type=int,
        help="Verify only a specific chapter number (e.g., 4)",
    )
    parser.add_argument(
        "--key",
        type=str,
        help="Verify only citations of a specific bib key",
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        help="Print summary only, skip detailed report",
    )
    parser.add_argument(
        "--review",
        action="store_true",
        help="Generate side-by-side review report for human verification",
    )
    args = parser.parse_args()

    # Find manuscript files (preface, chapters, epilogue in book order)
    if args.chapter:
        tex_files = list(PROJECT_ROOT.glob(f"chapter{args.chapter}.tex"))
        if not tex_files:
            print(f"ERROR: chapter{args.chapter}.tex not found")
            sys.exit(1)
    else:
        tex_files = collect_manuscript_files()

    if not tex_files:
        print("ERROR: No manuscript .tex files found")
        sys.exit(1)

    print("=" * 70)
    print("Citation Verification")
    print("=" * 70)

    # Extract all citations
    all_citations = []
    for tex_file in tex_files:
        cites = extract_citations(tex_file)
        all_citations.extend(cites)
        print(f"  {tex_file.name}: {len(cites)} citations found")

    # Filter by key if requested
    if args.key:
        all_citations = [c for c in all_citations if c.key == args.key]
        print(f"\nFiltered to key '{args.key}': {len(all_citations)} citations")

    print(f"\nTotal citations: {len(all_citations)}")
    print(f"\nVerifying...\n")

    # Verify each citation
    for i, citation in enumerate(all_citations, 1):
        verify_citation(citation, deep=args.review)
        status_char = {
            "LOCATED": "+",
            "NO_PASSAGE": "~",
            "MODERN": "$",
            "NOT_FOUND": "?",
            "NO_SOURCE": "!",
            "UNKNOWN_KEY": "X",
        }.get(citation.status, "?")
        passage_str = f"[{citation.passage}]" if citation.passage else ""
        print(f"  [{status_char}] {citation.file}:{citation.line_num} "
              f"\\cite{passage_str}{{{citation.key}}} -> {citation.status}")

    # Print summary
    print(f"\n{'=' * 70}")
    print("Summary:")
    by_status = {}
    for c in all_citations:
        by_status.setdefault(c.status, []).append(c)

    for status in STATUSES:
        count = len(by_status.get(status, []))
        if count > 0:
            print(f"  {status:15s}: {count}")

    print(f"  {'TOTAL':15s}: {len(all_citations)}")

    # Generate report
    if not args.summary:
        report = generate_report(all_citations, REPORT_PATH)
        print(f"\nReport written to: {REPORT_PATH}")

    # Generate human review report (HTML, all citation types)
    if args.review:
        for citation in all_citations:
            tex_path = PROJECT_ROOT / citation.file
            citation.claim_text = extract_claim(tex_path, citation.line_num)
        generate_review_report(all_citations, REVIEW_REPORT_PATH)

    # Return exit code based on results
    not_found = len(by_status.get("NOT_FOUND", []))
    no_source = len(by_status.get("NO_SOURCE", []))
    unknown = len(by_status.get("UNKNOWN_KEY", []))
    if unknown > 0:
        print(f"\nWARNING: {unknown} citation(s) have unknown bibliography keys!")
    if no_source > 0:
        print(f"\nINFO: {no_source} source(s) not yet downloaded. "
              f"Run: uv run python scripts/download_sources.py")

    return 0


if __name__ == "__main__":
    sys.exit(main())
