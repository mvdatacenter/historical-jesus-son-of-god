#!/usr/bin/env python3
"""Regression tests for source registry metadata."""

import re
from pathlib import Path

import subprocess

from source_registry import SOURCES
from translate_book import get_all_chapters
from verify_citations import normalize_ref, part_page, search_passage_in_text, split_passages

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEX_FILES = sorted(PROJECT_ROOT.glob("preface.tex")) + \
    sorted(PROJECT_ROOT.glob("chapter*.tex")) + \
    sorted(PROJECT_ROOT.glob("epilogue.tex"))
TRANSLATION_TEX_FILES = sorted(PROJECT_ROOT.glob("translations/*/*.tex"))
TRANSLATION_MASTERS = sorted(PROJECT_ROOT.glob("translations/*/manuscript_*.tex"))
ALL_TEX_FILES = TEX_FILES + TRANSLATION_TEX_FILES
CITE_KEY_PATTERN = re.compile(r"\\cite(?:\[[^\]]*\])?\{([^}]+)\}")
BIB_KEY_PATTERN = re.compile(r"^@\w+\{([^,]+),", re.MULTILINE)


def cited_keys():
    keys = set()
    for tex_path in ALL_TEX_FILES:
        for line in tex_path.read_text(encoding="utf-8").split("\n"):
            if line.lstrip().startswith("%"):
                continue
            for match in CITE_KEY_PATTERN.finditer(line):
                keys.update(k.strip() for k in match.group(1).split(","))
    return keys


def test_every_cited_key_has_a_bibliography_entry():
    bib_text = (PROJECT_ROOT / "references.bib").read_text(encoding="utf-8")
    bib_keys = set(BIB_KEY_PATTERN.findall(bib_text))

    missing = sorted(cited_keys() - bib_keys)
    assert missing == [], f"Cited keys missing from references.bib: {missing}"


def test_every_cited_key_has_a_registry_entry():
    missing = sorted(cited_keys() - set(SOURCES))
    assert missing == [], f"Cited keys missing from source_registry.py: {missing}"


CITE_PASSAGE_PATTERN = re.compile(r"\\cite\[([^\]]+)\]\{([^}]+)\}")
BOOK_PREFIX_PATTERN = re.compile(r"^(\d+)\.")
PARAGRAPH_PATTERN = re.compile(r"^(\d+)(?:\s*-{1,2}\s*(\d+))?$")
DOTTED_UNIT_RANGE_PATTERN = re.compile(r"^(\d+)\.[^\s-]+\s*-{1,2}\s*(\d+)\.")
UNIT_LABEL_PATTERN = re.compile(
    r"^(?:Chapter|Ch\.?|Epistle|Ep\.?|Oration|Or\.?|Letter|Homily)\s+"
    r"(\d+)(?:\s*-{1,2}\s*(\d+))?(?:\.\S*|\b)",
    re.IGNORECASE,
)


def cite_passages(tex_files=None):
    """Each (key, passage, file:line) of a \\cite[passage]{key} outside a
    commented-out line, one per key and per passage of a multi-passage cite."""
    for tex_path in ALL_TEX_FILES if tex_files is None else tex_files:
        lines = tex_path.read_text(encoding="utf-8").split("\n")
        for number, line in enumerate(lines, 1):
            if line.lstrip().startswith("%"):
                continue
            for match in CITE_PASSAGE_PATTERN.finditer(line):
                keys = [key.strip() for key in match.group(2).split(",")]
                for passage in split_passages(match.group(1)):
                    for key in keys:
                        yield key, passage, f"{tex_path.name}:{number}"


def book_numbered_cites(tex_files=None):
    cites = set()
    for key, passage, _ in cite_passages(tex_files):
        book_match = BOOK_PREFIX_PATTERN.match(passage)
        if book_match:
            cites.add((key, int(book_match.group(1))))
    return cites


def _expand_unit_range(first, last):
    if last is None or last == first:
        return [first]
    if first < last:
        return list(range(first, last + 1))
    return [first, last]


def _unit_numbers_in_passage(passage):
    """Extract unit numbers from a passage citing a chapter-, epistle-,
    oration-, letter-, or homily-keyed source (e.g. '36', '36.2', '10--12',
    '67.4--5', 'Chapter 12', 'Epistle 67')."""
    text = passage.replace("~", " ").strip()
    dotted_range = DOTTED_UNIT_RANGE_PATTERN.match(text)
    if dotted_range:
        return _expand_unit_range(int(dotted_range.group(1)), int(dotted_range.group(2)))
    book_match = BOOK_PREFIX_PATTERN.match(text)
    if book_match:
        return [int(book_match.group(1))]
    bare_match = PARAGRAPH_PATTERN.match(text)
    if bare_match:
        first = int(bare_match.group(1))
        last = int(bare_match.group(2)) if bare_match.group(2) else None
        return _expand_unit_range(first, last)
    label_match = UNIT_LABEL_PATTERN.match(text)
    if label_match:
        first = int(label_match.group(1))
        last = int(label_match.group(2)) if label_match.group(2) else None
        return _expand_unit_range(first, last)
    return []


def _single_unit_url_prefix(urls):
    """Return the shared prefix when every URL key names a single numbered
    chapter, epistle, oration, letter, or homily with no full-text fallback."""
    if not urls or "full" in urls:
        return None
    matched = set()
    for url_key in urls:
        match = re.match(r"^(chapter|ep|oration|letter|homily)\d", url_key)
        if not match:
            return None
        matched.add(match.group(1))
    return next(iter(matched)) if len(matched) == 1 else None


def uncovered_numbered_url_cites(tex_files=None, sources=SOURCES):
    """Return sorted (key, num) pairs where a book-numbered cite lacks a bookN
    URL, or a cite into a chapter/epistle/oration/letter/homily-keyed entry
    (dotted, bare, range, or labelled) lacks its covering numbered URL."""
    uncovered = set()
    for key, num in book_numbered_cites(tex_files):
        source = sources.get(key)
        if not source:
            continue
        urls = source.get("urls", {})
        book_keys = [k for k in urls if re.match(r"book\d", k)]
        if book_keys and not any(re.match(rf"book{num}(\D|$)", k) for k in book_keys):
            uncovered.add((key, num))

    for key, passage, _ in cite_passages(tex_files):
        source = sources.get(key)
        if not source:
            continue
        urls = source.get("urls", {})
        prefix = _single_unit_url_prefix(urls)
        if not prefix:
            continue
        for num in _unit_numbers_in_passage(passage):
            if not any(re.match(rf"{prefix}{num}(\D|$)", k) for k in urls):
                uncovered.add((key, num))
    return sorted(uncovered)


def test_every_book_numbered_cite_has_a_covering_book_url():
    """A cite into a source whose URLs are keyed by book, chapter, epistle,
    oration, letter, or homily (book37, book16ch2, chapter36, ep67, oration18)
    needs a URL covering that unit. Without one the locator falls back to other
    files and can present a same-numbered section from the wrong unit as LOCATED."""
    uncovered = uncovered_numbered_url_cites()
    assert uncovered == [], (
        f"Numbered cites without a covering registry URL: {uncovered}"
    )


def test_book_numbered_cites_extracts_every_book_from_multipassage_citations(tmp_path):
    """Both semicolon- and comma-separated multi-passage citations carry book
    numbers past the first entry ('2.231; 31.16', '4.12, 6.6'); every book must
    reach the URL coverage check rather than only the first book."""
    sample = tmp_path / "sample.tex"
    sample.write_text(
        "\n".join([
            r"% \cite[99.1; 100.2]{pliny:nh}",
            r"Water springs \cite[2.231; 31.16]{pliny:nh}.",
            r"Flavian signs \cite[4.616--618; 5.45--46; 6.237]{josephus:war}.",
            r"Clement \cite[4.12, 6.6]{clement:stromata}.",
            r"Apollonius \cite[4.10, 6.43, 8.30--31]{philostratus:apollonius}.",
            r"Mixed \cite[1.81; 4.123--125, 5.10]{philo:specleg}.",
            r"Shorthand \cite[7.20, 22]{hippolytus:refutatio} and \cite[5.30.1, 31.2]{irenaeus:advhaer}.",
            r"Qualified \cite[Book 1, on Timaeus 21e]{proclus:intimaeum} and \cite[Matt.~6:13, note]{nrsv:ue}.",
        ]) + "\n",
        encoding="utf-8",
    )

    assert book_numbered_cites([sample]) == {
        ("pliny:nh", 2),
        ("pliny:nh", 31),
        ("josephus:war", 4),
        ("josephus:war", 5),
        ("josephus:war", 6),
        ("clement:stromata", 4),
        ("clement:stromata", 6),
        ("philostratus:apollonius", 4),
        ("philostratus:apollonius", 6),
        ("philostratus:apollonius", 8),
        ("philo:specleg", 1),
        ("philo:specleg", 4),
        ("philo:specleg", 5),
        ("hippolytus:refutatio", 7),
        ("irenaeus:advhaer", 5),
    }


def unpaged_part_cites(tex_files=None, sources=SOURCES):
    """Each (key, passage, file:line) whose passage names a part of a work with
    no registry page of its own, while another cited part of that work has one,
    as Nero 16 has the nero page. The verifier searches every page of the work
    for such a passage and can present the same-numbered chapter of another
    part."""
    cites = {}
    for key, passage, where in cite_passages(tex_files):
        keyword = normalize_ref(passage).get("keyword")
        if keyword and key in sources:
            pages = sources[key].get("urls", {})
            paged = any(part_page(keyword).fullmatch(name.lower()) for name in pages)
            cites.setdefault(key, []).append((paged, passage, where))
    return sorted(
        (key, passage, where)
        for key, named in cites.items() if any(paged for paged, _, _ in named)
        for paged, passage, where in named if not paged
    )


def test_every_cited_part_of_a_work_kept_by_part_has_its_page():
    assert unpaged_part_cites() == []


def test_a_cited_part_without_its_page_is_reported(tmp_path):
    """Galba 5 is reported because it has no page while Nero 16 has one. Sulla
    22 and Syrian Wars 56 have their pages, and Chapter 14 is not reported
    because no cited part of its work has a page."""
    sources = {
        "suetonius:caesars": {"urls": {"augustus": "", "nero": ""}},
        "plutarch:lives": {"urls": {"lysander": "", "sulla": ""}},
        "appian:romanhistory": {"urls": {"civilwars1": "", "syrianwars_12": ""}},
        "eusebius:he": {"urls": {"book2": "", "full": ""}},
    }
    sample = tmp_path / "sample.tex"
    sample.write_text(
        r"Nero \cite[Nero 16]{suetonius:caesars}, Galba \cite[Galba 5]{suetonius:caesars}, "
        r"Sulla \cite[Sulla 22]{plutarch:lives}, Seleucus \cite[Syrian~Wars 56]{appian:romanhistory} "
        r"and \cite[Chapter 14]{eusebius:he}." + "\n",
        encoding="utf-8",
    )

    assert unpaged_part_cites([sample], sources) == [("suetonius:caesars", "Galba 5", "sample.tex:1")]


def paragraph_cites(tex_files=None, sources=SOURCES):
    """Each (key, passage, file:line) citing a source whose registry entry
    lists the paragraphs printed on each downloaded page."""
    return [
        cite for cite in cite_passages(tex_files)
        if "first_and_last_paragraph_by_page" in sources.get(cite[0], {})
    ]


def uncovered_paragraph_cites(cites, sources=SOURCES):
    """The cites naming a paragraph that no listed page prints, and those
    whose passage is not a paragraph number or a range running upward."""
    uncovered = []
    for key, passage, where in cites:
        pages = sources[key]["first_and_last_paragraph_by_page"].values()
        match = PARAGRAPH_PATTERN.match(passage.strip())
        if match:
            first = int(match.group(1))
            last = int(match.group(2) or first)
            if first <= last and all(any(low <= n <= high for low, high in pages)
                                     for n in range(first, last + 1)):
                continue
        uncovered.append((key, passage, where))
    return uncovered


def test_every_paragraph_cite_lies_on_a_downloaded_page():
    """A cite like [679] into a source split into pages of a few paragraphs
    each, such as the Catechism, needs the page printing that paragraph in
    the entry's urls. Without it verify_citations reports the citation
    NOT_FOUND, and the passage never reaches review against its text."""
    uncovered = uncovered_paragraph_cites(paragraph_cites())
    assert uncovered == [], (
        "Paragraph cites on no downloaded page, or not a paragraph number or "
        f"upward range: {uncovered}"
    )


def mismatched_paragraph_pages(sources=SOURCES):
    """The pages listed in only one of an entry's urls and its paragraph
    ranges, labelled "unlisted", and the pages whose first paragraph comes
    after their last, labelled "reversed"."""
    mismatched = []
    for key, source in sources.items():
        paragraphs = source.get("first_and_last_paragraph_by_page")
        if paragraphs is None:
            continue
        unlisted = sorted(set(paragraphs) ^ set(source.get("urls", {})))
        if unlisted:
            mismatched.append((key, "unlisted", unlisted))
        mismatched.extend(
            (key, "reversed", page)
            for page, (low, high) in paragraphs.items() if low > high
        )
    return mismatched


def test_every_paragraph_listed_page_is_downloaded_and_every_page_listed():
    mismatched = mismatched_paragraph_pages()
    assert mismatched == [], (
        f"Paragraph ranges not matching the downloaded pages: {mismatched}"
    )


def test_mismatched_paragraph_pages_reports_unlisted_and_reversed_pages():
    sources = {
        "ccc": {
            "urls": {"sonofgod": "", "judgment": ""},
            "first_and_last_paragraph_by_page": {"judgment": (679, 678), "creed": (185, 197)},
        },
        "unpaged": {"urls": {"text": ""}},
    }
    assert mismatched_paragraph_pages(sources) == [
        ("ccc", "unlisted", ["creed", "sonofgod"]),
        ("ccc", "reversed", "judgment"),
    ]


def test_uncovered_paragraph_cites_reports_what_no_page_prints(tmp_path):
    """With only the Lord's Prayer page listed, the cites of 441 and 679 lie
    on no page; with the three Catechism pages listed, they do. A range is
    covered only when each of its paragraphs lies on a listed page, so a
    range running downward, such as "700--679", which names none, never is,
    and neither is a passage that is not a paragraph number, such as "679,
    note"."""
    sample = tmp_path / "chapter9.tex"
    sample.write_text(
        "\n".join([
            r"Kings were called God's son \cite[441]{ccc}.",
            r"% \cite[9999]{ccc} in a comment is no citation.",
            r"The doxology \cite[2760]{ccc} and judgment \cite[679]{ccc}.",
            r"Across pages \cite[445--446; 2759-2760]{ccc} and \cite[443, 680]{ccc}.",
            r"Not a paragraph \cite[679, note]{ccc} or another key \cite[441]{nrsv:ue}.",
            r"Downward \cite[700--679]{ccc} and \cite[679--679]{ccc}.",
        ]) + "\n",
        encoding="utf-8",
    )

    def ccc(pages):
        return {"ccc": {"urls": dict.fromkeys(pages, ""), "first_and_last_paragraph_by_page": pages}}

    before = ccc({"lordsprayer": (2759, 2760)})
    assert uncovered_paragraph_cites(paragraph_cites([sample], before), before) == [
        ("ccc", "441", "chapter9.tex:1"),
        ("ccc", "679", "chapter9.tex:3"),
        ("ccc", "445--446", "chapter9.tex:4"),
        ("ccc", "443", "chapter9.tex:4"),
        ("ccc", "680", "chapter9.tex:4"),
        ("ccc", "679, note", "chapter9.tex:5"),
        ("ccc", "700--679", "chapter9.tex:6"),
        ("ccc", "679--679", "chapter9.tex:6"),
    ]

    after = ccc({"sonofgod": (441, 445), "judgment": (678, 679), "lordsprayer": (2759, 2760)})
    assert uncovered_paragraph_cites(paragraph_cites([sample], after), after) == [
        ("ccc", "445--446", "chapter9.tex:4"),
        ("ccc", "680", "chapter9.tex:4"),
        ("ccc", "679, note", "chapter9.tex:5"),
        ("ccc", "700--679", "chapter9.tex:6"),
    ]

    across = ccc({"sonofgod": (441, 445), "next": (446, 450)})
    assert ("ccc", "445--446", "chapter9.tex:4") not in uncovered_paragraph_cites(
        paragraph_cites([sample], across), across)


def test_justinmartyr_trypho_covers_opening_schooling_and_mary_eve_pages(tmp_path):
    """Dialogue with Trypho is split across New Advent pages: chapters 1-9
    (01281.htm, Justin's philosophical education) and chapters 89-108
    (01287.htm, chapter 100 Mary-Eve typology)."""
    sample = tmp_path / "chapter6.tex"
    sample.write_text(
        "\n".join([
            r"Justin studied under Greek teachers \cite[2--8]{justinmartyr:trypho}.",
            r"Mary and Eve are contrasted \cite[100]{justinmartyr:trypho}.",
            r"Uncovered chapter \cite[40]{justinmartyr:trypho}.",
        ]) + "\n",
        encoding="utf-8",
    )
    assert uncovered_paragraph_cites(paragraph_cites([sample])) == [
        ("justinmartyr:trypho", "40", "chapter6.tex:3"),
    ]


def test_van_kooten_ekklesia_uses_correct_cambridge_doi():
    source = SOURCES["vankooten:ekklesia"]

    assert source["doi"] == "10.1017/S002868851200015X"
    assert source["obtain"] == "Cambridge Core."
    assert "S0028688512000148" not in repr(source)


ADDBIBRESOURCE_PATTERN = re.compile(r"\\addbibresource\{([^}]+)\}")


def test_every_translated_edition_loads_the_bibliography():
    """A translation with no bibliography cannot carry a citation at all. The
    Polish master loaded no biblatex and printed no reference list, so its
    readers got the claims without the sources and any ported cite would have
    failed to resolve (#175)."""
    assert TRANSLATION_MASTERS, "No translated edition found under translations/"

    problems = []
    for master in TRANSLATION_MASTERS:
        name = master.relative_to(PROJECT_ROOT).as_posix()
        text = master.read_text(encoding="utf-8")
        resources = ADDBIBRESOURCE_PATTERN.findall(text)
        if not resources:
            problems.append(f"{name}: no \\addbibresource")
        for resource in resources:
            if not (master.parent / resource).exists():
                problems.append(f"{name}: \\addbibresource{{{resource}}} does not resolve")
        if "\\printbibliography" not in text:
            problems.append(f"{name}: no \\printbibliography")
    assert problems == [], (
        "Translated editions without a bibliography:\n" + "\n".join(problems)
    )


CITE_COMMAND_PATTERN = re.compile(r"\\(?:no)?cite[a-zA-Z]*(?:\[[^\]]*\])*\{[^}]*\}")

OPTIONAL_POLISH_CASE_ENDING = r"(?:owie|ami|ach|iem|ego|emu|owi|owa|ów|ie|em|im|ym|y|i|e|u|a)?"

MOUNTAIN_BEFORE_TABOR = re.compile(r"(?:Mount|Mt\.|G[oó]r(?:a|y|ę|ą|ze|e))\s+$")

RANK_BEFORE_RAGLAN = re.compile(r"Rank-{1,2}$")

NAME_IS_A_PLACE_OR_STANDARD = (MOUNTAIN_BEFORE_TABOR, RANK_BEFORE_RAGLAN)


def names_a_place_or_standard(before):
    """Whether the prose right before a surname match makes it a place or an
    eponymous standard (Mount Tabor, the Rank--Raglan scale) rather than the
    scholar: only the immediately preceding token exempts the match."""
    return any(rule.search(before) for rule in NAME_IS_A_PLACE_OR_STANDARD)


def test_only_the_named_place_or_standard_exempts_a_surname():
    exempt = ["Mount ", "Mt. ", "Góra ", "Rank-", "Rank--", "the Rank--"]
    for before in exempt:
        assert names_a_place_or_standard(before), before
    caught = ["", "the folklorist ", "Rank ", "Rank--Raglan and ", "Mount Tabor and ", "Lord "]
    for before in caught:
        assert not names_a_place_or_standard(before), before

def modern_scholar_surnames():
    """Surnames of the modern scholars the bibliography carries, read from the
    keywords={modern} entries of references.bib. Ancient authors and eponymous
    standards fall outside that partition, as they fall outside the rule."""
    bib_text = (PROJECT_ROOT / "references.bib").read_text(encoding="utf-8")
    surnames = set()
    for entry in re.split(r"(?m)^@", bib_text)[1:]:
        if not re.search(r"keywords\s*=\s*\{[^}]*modern[^}]*\}", entry, re.I):
            continue
        field = re.search(r"(?m)^\s*(?:author|editor)\s*=\s*\{(.+?)\},?\s*$", entry)
        if not field or field.group(1).startswith("{"):
            continue  # corporate author, e.g. {The Royal Household}
        for person in field.group(1).split(" and "):
            person = person.strip()
            family = person.split(",")[0] if "," in person else person.rsplit(" ", 1)[-1]
            token = family.split()[-1].split("-")[-1]
            if len(token) >= 4 and token[0].isupper():
                surnames.add(token)
    return surnames


def scholars_named_in_prose():
    patterns = {
        surname: re.compile(r"(?<![\w\\])" + surname + OPTIONAL_POLISH_CASE_ENDING + r"(?![\w])")
        for surname in modern_scholar_surnames()
    }
    named = []
    for tex_path in ALL_TEX_FILES:
        name = tex_path.relative_to(PROJECT_ROOT).as_posix()
        for number, line in enumerate(tex_path.read_text(encoding="utf-8").split("\n"), 1):
            if line.lstrip().startswith("%"):
                continue
            prose = CITE_COMMAND_PATTERN.sub(" ", line)
            for surname, pattern in patterns.items():
                for match in pattern.finditer(prose):
                    before = prose[:match.start()]
                    if names_a_place_or_standard(before):
                        continue
                    named.append(f"{name}:{number}: {surname}")
    return sorted(named)


def test_no_modern_scholar_is_named_in_prose():
    """docs/REVIEW.md holds a modern scholar's name to the inside of a cite, so
    the reader is handed the work rather than the reputation. Both editions are in
    scope, and Polish inflects: "Harnack" is written "Harnacka" after "od", so a
    word boundary straight after the nominative form is the wrong end of the
    match, and one case ending is allowed for."""
    named = scholars_named_in_prose()
    assert named == [], (
        "Modern scholars named outside a citation:\n" + "\n".join(named)
    )


GIT_VALUES_MEANING_NOT_GENERATED = {"unspecified", "unset", "false"}


def declared_generated(paths):
    """What .gitattributes says linguist-generated is for each path, read
    through git so the pattern semantics are git's own."""
    result = subprocess.run(
        ["git", "check-attr", "linguist-generated", "--", *paths],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    declared = {}
    for line in result.stdout.splitlines():
        path, _, value = line.rsplit(": ", 2)
        declared[path] = value
    return declared


def test_generated_marks_exactly_what_the_translation_pipeline_writes():
    """translate_book.py writes one <stem>_<language>.tex per English source it
    translates, and the translated master is not among them. Marking the whole
    of translations/ generated therefore marked the one file that can give a
    translated edition its bibliography as output a rerun would replace, when no
    rerun writes it at all (#175)."""
    pipeline_stems = [Path(path).stem for path in get_all_chapters(str(PROJECT_ROOT))]
    assert pipeline_stems, "translate_book.py reports no source chapters"

    wrong = []
    directories = sorted(
        path for path in (PROJECT_ROOT / "translations").iterdir() if path.is_dir()
    )
    for directory in directories:
        paths = [
            tex.relative_to(PROJECT_ROOT).as_posix()
            for tex in sorted(directory.glob("*.tex"))
        ]
        declared = declared_generated(paths)
        for path in paths:
            stem = Path(path).stem
            written = any(stem.startswith(f"{source}_") for source in pipeline_stems)
            if written and declared[path] in GIT_VALUES_MEANING_NOT_GENERATED:
                wrong.append(f"{path}: translate_book.py writes it, not marked generated")
            if not written and declared[path] not in GIT_VALUES_MEANING_NOT_GENERATED:
                wrong.append(f"{path}: marked generated, but no pipeline run writes it")
    assert wrong == [], "Generated marking does not match the pipeline:\n" + "\n".join(wrong)


def test_eusebius_pe_is_registered_and_locates_chapter_18_over_endnotes():
    """eusebius:pe is in references.bib and cited at 11.18; its registry entry
    must cover book11 and locate Chapter XVIII's Numenius text rather than a
    numeric endnote line starting with '18.'."""
    entry = SOURCES.get("eusebius:pe")
    assert entry is not None, "eusebius:pe missing from SOURCES"
    assert "book11" in entry.get("urls", {})

    sample = "\n".join([
        "17. a 4 394 E",
        "18. a 6 395 B",
        "19. a 8 395 C",
        "CHAPTER XVIII",
        "[NUMENIUS] 88 'Before capturing our argument, that the First God is free "
        "from all kinds of work and reigns as king, but the Creative God governs.'",
    ])
    snippet = search_passage_in_text(sample, "11.18", "eusebius:pe")
    assert "free from all kinds of work and reigns as king" in snippet
    assert "395 B" not in snippet


def _parse_chapter5_location_table(ch5_text: str) -> dict[str, tuple[str, str]]:
    """Extract {location: (mentioned_in, references)} from the 3-column chapter5 table."""
    match = re.search(
        r"\\begin\{longtable\}\[\]\{@\{\}p\{0\.15\\linewidth\} p\{0\.15\\linewidth\} p\{0\.7\\linewidth\}@\{\}\}"
        r"(.*?)\\end\{longtable\}",
        ch5_text,
        re.DOTALL,
    )
    assert match is not None, "3-column Acts/Epistles location table not found in chapter5.tex"
    rows: dict[str, tuple[str, str]] = {}
    in_body = False
    for raw in match.group(1).splitlines():
        line = raw.strip()
        if line == r"\endlastfoot":
            in_body = True
            continue
        if not in_body or "&" not in line:
            continue
        cleaned = re.sub(r"\s*\\\\\s*$", "", line)
        parts = [cell.strip() for cell in cleaned.split("&")]
        assert len(parts) == 3, f"Expected 3 columns in chapter5 location row: {line!r}"
        loc, mentioned_in, refs = parts
        assert loc not in rows, f"Duplicate location row {loc!r} in chapter5 table"
        rows[loc] = (mentioned_in, refs)
    return rows


def test_repaired_suetonius_hebrew_and_chapter5_location_table_citations():
    """Verify chapter3 Suetonius 94/100.4 locator, chapter4 mayim hayyim Hebrew,
    and repaired Scripture references across all 21 rows of chapter5's table."""
    ch3 = (PROJECT_ROOT / "chapter3.tex").read_text(encoding="utf-8")
    assert "(Divus Augustus 94)" not in ch3
    assert r"\cite[Augustus 94; Augustus 100.4]{suetonius:caesars}" in ch3

    ch4 = (PROJECT_ROOT / "chapter4.tex").read_text(encoding="utf-8")
    assert r"\texthebrew{יִם חַיִּים}" not in ch4
    assert r"\emph{mayim ḥayyim} (\texthebrew{מַיִם חַיִּים})" in ch4

    ch5 = (PROJECT_ROOT / "chapter5.tex").read_text(encoding="utf-8")
    assert "Regions and Cities in Acts and the Epistles:" in ch5
    rows = _parse_chapter5_location_table(ch5)
    assert len(rows) == 21

    expected_repaired = {
        "Rome": (
            "Acts, Romans, 2 Timothy",
            "Acts 28:14, 16, Romans 1:7, 1:15, 2 Timothy 1:17",
        ),
        "Cyprus": ("Acts", "Acts 4:36, 11:19, 13:4, 15:39, 21:3"),
        "Antioch": ("Acts, Galatians", "Acts 11:19, Galatians 2:11"),
        "Tarsus": ("Acts", "Acts 9:11, 9:30, 11:25, 21:39, 22:3"),
        "Syria": ("Acts, Galatians", "Acts 15:23, 15:41, 18:18, 21:3, Galatians 1:21"),
        "Asia": (
            "1 Corinthians, 2 Corinthians, Revelation",
            "1 Corinthians 16:19, 2 Corinthians 1:8, Revelation 1:4",
        ),
        "Berea": ("Acts", "Acts 17:10, 17:13, 20:4"),
        "Paphos": ("Acts", "Acts 13:6, 13:13"),
        "Puteoli": ("Acts", "Acts 28:13"),
    }
    for loc, expected in expected_repaired.items():
        assert rows.get(loc) == expected, f"Row {loc!r} mismatch: got {rows.get(loc)!r}"

    ref_book_re = re.compile(
        r"\b(?:[12]\s+(?:Corinthians|Thessalonians|Timothy|Peter)|"
        r"Acts|Romans|Galatians|Ephesians|Philippians|Colossians|Titus|Revelation)\b"
    )
    for loc, (mentioned_in, refs) in rows.items():
        books_in_col2 = {b.strip() for b in mentioned_in.split(",")}
        books_in_refs = set(ref_book_re.findall(refs))
        assert books_in_refs.issubset(books_in_col2), (
            f"Row {loc!r} cites {books_in_refs - books_in_col2} not listed in Mentioned In"
        )


def _parse_chapter5_acts_table(ch5_text: str) -> dict[str, tuple[str, str, str]]:
    """Extract {city: (region, references, notes)} from the 4-column Acts table."""
    match = re.search(
        r"\\begin\{longtable\}\[\]\{@\{\}p\{0\.22\\linewidth\} p\{0\.15\\linewidth\} "
        r"p\{0\.15\\linewidth\} p\{0\.43\\linewidth\}@\{\}\}"
        r"(.*?)\\end\{longtable\}",
        ch5_text,
        re.DOTALL,
    )
    assert match is not None, "4-column Acts location table not found in chapter5.tex"
    rows: dict[str, tuple[str, str, str]] = {}
    in_body = False
    current_region = ""
    for raw in match.group(1).splitlines():
        line = raw.strip()
        if line == r"\endhead":
            in_body = True
            continue
        if not in_body or "&" not in line:
            continue
        cleaned = re.sub(r"\s*\\\\\s*$", "", line)
        parts = [cell.strip() for cell in cleaned.split("&")]
        assert len(parts) == 4, f"Expected 4 columns in chapter5 Acts row: {line!r}"
        region, city, refs, notes = parts
        if region:
            current_region = region
        assert city not in rows, f"Duplicate city row {city!r} in chapter5 Acts table"
        rows[city] = (current_region, refs, notes)
    return rows


def test_repaired_plato_josephus_lxx_psalm_and_acts_table_citations():
    """Verify chapter3 Plato Republic, Josephus Ant. 19.274, and LXX Ps 144:13
    repairs plus the four repaired rows across all 28 rows of chapter5's Acts table."""
    ch3 = (PROJECT_ROOT / "chapter3.tex").read_text(encoding="utf-8")
    assert r"\cite[275b--c]{plato:statesman}" not in ch3
    assert r"\cite[342e--345d; 473c--d]{plato:republic}" in ch3
    assert r"\cite[19.343]{josephus:ant}" not in ch3
    assert r"\cite[19.274]{josephus:ant}" in ch3
    assert "(Ps 145:13 LXX)" not in ch3
    assert "(Ps 145:13; LXX Ps 144:13)" in ch3

    ch5 = (PROJECT_ROOT / "chapter5.tex").read_text(encoding="utf-8")
    rows = _parse_chapter5_acts_table(ch5)
    assert len(rows) == 28

    expected_repaired = {
        "Bethany": (
            "Judea and Surrounding Regions",
            "Luke 24:50 (Mount of Olives: Acts 1:12)",
            "Near Jerusalem, where Jesus ascended to heaven.",
        ),
        "Antioch": (
            "Judea and Surrounding Regions",
            "Acts 11:19, 26",
            "A key city for early Christian missions and where followers of Jesus were first called Christians.",
        ),
        "Lystra": (
            "Asia Minor (Modern-day Turkey)",
            "Acts 14:6, 8--19",
            "Where Paul healed a crippled man and was stoned and left for dead (cf. 2 Cor 11:25).",
        ),
        "Corinth": (
            "Greece",
            "Acts 18:1",
            "Where Paul stayed and established a Christian community, and to which he later wrote 1 and 2 Corinthians.",
        ),
    }
    for city, expected in expected_repaired.items():
        assert rows.get(city) == expected, f"Row {city!r} mismatch: got {rows.get(city)!r}"


def test_philo_addresses_name_the_page_that_holds_each_work():
    """The page numbers are those of the titles the site's own pages print. Page 21 holds both books of On Dreams.
    One page off, Special Laws 3.100 is looked up in Book IV and 4.164 in On the Virtues. Each file also names its
    heading line, by which the downloader tells the page from its neighbours."""
    pages = {
        "philo:heres": {"full": 17},
        "philo:somniis": {"book1": 21, "book2": 21},
        "philo:vimoysis": {"book1": 24, "book2": 25},
        "philo:specleg": {"book1": 27, "book2": 28, "book3": 29, "book4": 30},
    }
    for key, held in pages.items():
        assert SOURCES[key]["urls"] == {
            name: f"https://www.earlyjewishwritings.com/text/philo/book{page}.html" for name, page in held.items()
        }, key
        assert SOURCES[key]["headings"].keys() == held.keys(), key


def test_eleven_new_primary_works_exist_in_bibliography_and_registry():
    """Verify the eleven ancient and patristic primary works added in #374 exist
    in both references.bib (as ancient/patristic, never modern) and SOURCES."""
    expected_categories = {
        "arrian:anabasis": "ancient",
        "justin:epitome": "ancient",
        "ovid:metamorphoses": "ancient",
        "philo:agricultura": "ancient",
        "plutarch:adprincipem": "ancient",
        "seneca:apocolocyntosis": "ancient",
        "cyprian:epistles": "patristic",
        "gospelthomas": "patristic",
        "gregorynazianzus:orations": "patristic",
        "nicaea325:canons": "patristic",
        "tertullian:baptismo": "patristic",
    }
    bib_text = (PROJECT_ROOT / "references.bib").read_text(encoding="utf-8")
    bib_keywords = {}
    for block in re.split(r"(?m)^@", bib_text)[1:]:
        key_match = re.match(r"\w+\{([^,\s]+)", block)
        kw_match = re.search(r"keywords\s*=\s*\{([^}]+)\}", block, re.I)
        if key_match and kw_match:
            bib_keywords[key_match.group(1)] = kw_match.group(1).strip().lower()

    for key, category in expected_categories.items():
        assert bib_keywords.get(key) == category, (
            f"{key} expected references.bib keywords={{{category}}}, got {bib_keywords.get(key)!r}"
        )
        entry = SOURCES.get(key)
        assert entry is not None, f"{key} missing from SOURCES"
        assert entry["category"] == category
        assert entry.get("urls"), f"{key} has no download URLs"
        assert entry.get("passage_hints"), f"{key} has no passage_hints"


def test_expanded_registry_covers_added_books_lives_and_trypho_chapters(tmp_path):
    """Verify the nine URL-expanded entries and four new unit-keyed entries
    (justin:epitome, ovid:metamorphoses, cyprian:epistles,
    gregorynazianzus:orations) satisfy numbered-URL, named-part, and Trypho
    48--88 page checks, while still reporting uncovered dotted, bare, range,
    epistle, oration, and unpaged-life citations."""
    sample = tmp_path / "sample.tex"
    sample.write_text(
        "\n".join([
            r"Pyrrhus healed with his toe \cite[7.20]{pliny:nh}.",
            r"Plutarch on Pyrrhus \cite[Pyrrhus 3.4--5]{plutarch:lives}, Cleomenes \cite[Cleomenes 39]{plutarch:lives}, and Artaxerxes \cite[Artaxerxes 3]{plutarch:lives}.",
            r"Antony executed Antigonus \cite[36.2]{plutarch:antony}, \cite[36]{plutarch:antony}, and \cite[49.22.6]{cassiusdio:romanhistory}.",
            r"Augustus \cite[53.16]{cassiusdio:romanhistory}, Attalus \cite[16.25]{polybius:histories}, and Demetrius \cite[6.253d--f]{athenaeus:deipnosophistae}.",
            r"Hecataeus \cite[40.3]{diodorus:library} and Parthian Magi \cite[11.9.3]{strabo:geography}.",
            r"Justin on Elijah \cite[49]{justinmartyr:trypho}, theophanies \cite[60]{justinmartyr:trypho}, and the Septuagint \cite[71--73]{justinmartyr:trypho}.",
            r"Mithridates comet \cite[37.2]{justin:epitome} and Philemon \cite[8.616--724]{ovid:metamorphoses}.",
            r"Cyprian \cite[67]{cyprian:epistles}, \cite[67.4--5]{cyprian:epistles}, \cite[Epistle 67]{cyprian:epistles}, and Gregory \cite[18.5]{gregorynazianzus:orations}, \cite[Oration 18]{gregorynazianzus:orations}.",
        ]) + "\n",
        encoding="utf-8",
    )

    assert uncovered_numbered_url_cites([sample]) == []
    assert unpaged_part_cites([sample]) == []
    assert uncovered_paragraph_cites(paragraph_cites([sample])) == []

    missing = tmp_path / "missing.tex"
    missing.write_text(
        "\n".join([
            r"Covered life \cite[Pyrrhus 3.4--5]{plutarch:lives} beside unpaged \cite[Galba 5]{plutarch:lives}.",
            r"Boundary before Trypho 48--54 \cite[47]{justinmartyr:trypho}.",
            r"Uncovered Antony chapters \cite[10.1--11.2]{plutarch:antony}, \cite[12--13]{plutarch:antony}, \cite[14]{plutarch:antony}, and \cite[Chapter 15]{plutarch:antony}.",
            r"Uncovered epistle \cite[68]{cyprian:epistles} and oration \cite[19.2]{gregorynazianzus:orations}.",
        ]) + "\n",
        encoding="utf-8",
    )
    assert uncovered_numbered_url_cites([missing]) == [
        ("cyprian:epistles", 68),
        ("gregorynazianzus:orations", 19),
        ("plutarch:antony", 10),
        ("plutarch:antony", 11),
        ("plutarch:antony", 12),
        ("plutarch:antony", 13),
        ("plutarch:antony", 14),
        ("plutarch:antony", 15),
    ]
    assert unpaged_part_cites([missing]) == [("plutarch:lives", "Galba 5", "missing.tex:1")]
    assert uncovered_paragraph_cites(paragraph_cites([missing])) == [
        ("justinmartyr:trypho", "47", "missing.tex:2"),
    ]


def test_added_and_expanded_passage_hints_locate_target_excerpts():
    """Verify the new and expanded passage_hints keys match their downloaded
    line shapes, preempt TOC, header, or 253a decoys with hints_only=False, and
    keep Seneca's Chapter 1 hint from hijacking later N.1 citations."""
    cases = [
        ("arrian:anabasis", "4.10.5--4.12.5", "X. Dispute between Callisthenes 223\nCALLISTHENES OPPOSES THE PROPOSAL TO HONOUR ALEXANDER BY PROSTRATION.", "CALLISTHENES"),
        ("arrian:anabasis", "4.10--12", "X. Dispute between Callisthenes 223\nCALLISTHENES OPPOSES THE PROPOSAL TO HONOUR ALEXANDER BY PROSTRATION.", "CALLISTHENES"),
        ("justin:epitome", "37.2", "a comet blazed forth with such splendour, for seventy successive days", "comet"),
        ("justin:epitome", "37.2.1--4", "a comet blazed forth with such splendour, for seventy successive days", "comet"),
        ("ovid:metamorphoses", "8.616--724", "Philemon et Baucis.\nBAUCIS AND PHILEMON", "BAUCIS"),
        ("philo:agricultura", "50--52", "intro summary\nhis own right reason, his first-born son, who is to receive the charge of the flock", "first-born son"),
        ("philo:agricultura", "51", "intro summary\nhis own right reason, his first-born son, who is to receive the charge of the flock", "first-born son"),
        ("plutarch:adprincipem", "780c--f", "ἄρχων δʼ εἰκὼν θεοῦ τοῦ πάντα κοσμοῦντος", "εἰκὼν θεοῦ"),
        ("plutarch:adprincipem", "780e", "ἄρχων δʼ εἰκὼν θεοῦ τοῦ πάντα κοσμοῦντος", "εἰκὼν θεοῦ"),
        ("plutarch:adprincipem", "780", "ἄρχων δʼ εἰκὼν θεοῦ τοῦ πάντα κοσμοῦντος", "εἰκὼν θεοῦ"),
        ("seneca:apocolocyntosis", "1.1--3", "He is the custodian of the Appian Way; by that route Augustus went.", "Appian Way"),
        ("seneca:apocolocyntosis", "1", "He is the custodian of the Appian Way; by that route Augustus went.", "Appian Way"),
        ("cyprian:epistles", "67.4--5", "4. chosen in the presence of the people", "presence of the people"),
        ("cyprian:epistles", "67", "To the Clergy and People Abiding in Spain, Concerning Basilides and Martial.\nArgument.—\nBasilides\nand Martial, Bishops", "Basilides"),
        ("gospelthomas", "12", 'Jesus said to them, "Wherever you are, you are to go to James the righteous, for', "James the righteous"),
        ("gregorynazianzus:orations", "18.5", "These lowly men call themselves Hypsistarii, and the Almighty is", "Hypsistarii"),
        ("nicaea325:canons", "4", "Canon 4\nIt is by all means proper that a\nbishop", "proper that a"),
        ("nicaea325:canons", "6", "Canon 6\nLet the ancient customs in\nEgypt", "ancient customs"),
        ("tertullian:baptismo", "17", "claim Thecla's example as a licence for women's teaching", "Thecla"),
        ("pliny:nh", "7.20", "Pyrrhus\nin the great toe of his right foot, to touch which was a cure for inflammation of the spleen", "spleen"),
        ("plutarch:lives", "Pyrrhus 3.4--5", "People of a splenetic habit believed that he cured their ailment; he would sacrifice a white cock", "splenetic"),
        ("plutarch:lives", "Pyrrhus 3", "People of a splenetic habit believed that he cured their ailment; he would sacrifice a white cock", "splenetic"),
        ("plutarch:lives", "Cleomenes 39", "saw a serpent of great size coiling itself about the head", "serpent"),
        ("plutarch:lives", "Artaxerxes 3", "made an expedition to Pasargadae, that he might receive the royal initiation", "Pasargadae"),
        ("plutarch:antony", "36.2", "Antigonus the Jew, whom he brought forth and beheaded", "Antigonus"),
        ("plutarch:antony", "36", "Antigonus the Jew, whom he brought forth and beheaded", "Antigonus"),
        ("diodorus:library", "40.3", 'This is what Moses has heard from God and proclaims to the Jews.', "Moses"),
        ("cassiusdio:romanhistory", "49.22.6", "Ἀντίγονον\nἐμαστίγωσε\nσταυρῷ", "σταυρῷ"),
        ("cassiusdio:romanhistory", "53.16", "ἀλλὰ\nΑὔγουστος\nὡς\nκαὶ\nπλεῖόν\nτι", "Αὔγουστος"),
        ("polybius:histories", "16.25", "The Athenian people sent envoys to king Attalus", "Attalus"),
        ("strabo:geography", "11.9.3", "Poseidonius affirms that the council of the Parthians is composed of two classes", "Parthians"),
        ("plato:republic", "1.345c--e", "shepherd is concerned only with the good of his subjects", "shepherd"),
        ("plato:republic", "345", "shepherd is concerned only with the good of his subjects", "shepherd"),
        ("plato:republic", "2.361e--362a", "the just man will be scourged, racked, bound, and at last be crucified", "scourged"),
        ("plato:republic", "361", "the just man will be scourged, racked, bound, and at last be crucified", "scourged"),
        ("dittenberger:ogis", "55", "55] Ptolemaeus III Euergetes\nἐκκλησίας κυρίας γενομένης ἔδοξε Τελμησσέων τῆι πόλει", "Τελμησσέων"),
        ("dittenberger:ogis", "90", "90] Ptolemaei V monumentum Rosettanum. 141\nΒασιλεύοντος τοῦ νέου: καὶ παραλαβόντος τὴν βασιλείαν παρὰ", "βασιλείαν"),
        ("dittenberger:ogis", "233", "233] Antiochia Persidis. 381\nΝιχάτορος καὶ Ἀντιόχου | Σωτῆρος xal ᾿Αντιόχου Θεοῦ", "Νιχάτορος"),
        ("dittenberger:ogis", "332", "[εἰς] τὸν ἅπαντα αἰῶνα\nἀπαντῆσαι ὃς [αἸὐτ[ῶι τ]ού[ς] τε προγεγραμμένους ἱερεῖς xoi", "ἀπαντῆσαι"),
        ("dittenberger:ogis", "339", "339 Tabula marmorea, inventa Sesti", "Sesti"),
        ("dittenberger:ogis", "472", "472 Magna basis marmoris candidi", "Magna basis"),
        ("dittenberger:ogis", "556", "556] Legatio Lyciorum Romam de libertate. 235\n------oy! διὰ προγόνων ὑπάρχοντα, | λυχιαρχήσαντα 32 τοῦ ἔϑ-", "λυχιαρχήσαντα"),
        ("dittenberger:ogis", "771", "711] Pharnaces I rex Ponti et Nysa regina. 529\nἐπειδὴ τῶν προγόνων τίοῦ | βασιλέως Φαρνάχουδ φίλων] ὑπαρ-", "Φαρνάχου"),
        (
            "athenaeus:deipnosophistae",
            "6.253d--f",
            "[253]\nThey consecrated temples to Leaena Aphrodite\n"
            + "filler line\n" * 10
            + ", in the twenty-second book of his Histories, has given the very ithyphallic hymn which they addressed to him -\n"
            "Behold the greatest of the gods and dearest",
            "ithyphallic hymn",
        ),
        ("athenaeus:deipnosophistae", "253", "Demetrius\nPoliorcetes,\n[253]", "[253]"),
        ("duchesne:early-history2", "68--69", "had placed there twelve representative tombs, deemed", "representative tombs"),
        ("duchesne:early-history2", "119--120", "1 Ep. 119\nto be confirmed by the bishop of the principal city, the", "principal city"),
        ("duchesne:early-history2", "159", "GREGORY THE CAPPADOCIAN 159\nshould have been elected by the clergy and the faithful of", "the faithful"),
    ]
    assert len(cases) == 48
    for key, passage, sample_text, expected in cases:
        snippet = search_passage_in_text(sample_text, passage, key, hints_only=True)
        assert expected in snippet, f"{key} [{passage}] failed hint lookup: {snippet!r}"

    assert search_passage_in_text(
        "X. Dispute between Callisthenes 223", "4.10.5--4.12.5", "arrian:anabasis", hints_only=True
    ) == ""
    assert search_passage_in_text(
        "771 unrelated line", "771", "dittenberger:ogis", hints_only=True
    ) == ""
    assert search_passage_in_text(
        "He is the custodian of the Appian Way; by that route Augustus went.",
        "8.1",
        "seneca:apocolocyntosis",
        hints_only=True,
    ) == ""

    arrian_body = search_passage_in_text(
        "CHAPTER X. Dispute between Callisthenes 223\n"
        "5. TOC decoy entry\n"
        + "table of contents filler\n" * 15
        + "CALLISTHENES OPPOSES THE PROPOSAL TO HONOUR ALEXANDER BY PROSTRATION.",
        "4.10.5--4.12.5",
        "arrian:anabasis",
        hints_only=False,
    )
    assert "CALLISTHENES" in arrian_body
    assert "TOC decoy entry" not in arrian_body

    ogis_771 = search_passage_in_text(
        "771 unrelated decoy line\n"
        + "commentary filler line\n" * 15
        + "711] Pharnaces I rex Ponti et Nysa regina. 529\n"
        + "page header filler line\n" * 15
        + "ἐπειδὴ τῶν προγόνων τίοῦ | βασιλέως Φαρνάχουδ φίλων] ὑπαρ-",
        "771",
        "dittenberger:ogis",
        hints_only=False,
    )
    assert "Φαρνάχου" in ogis_771
    assert "unrelated decoy line" not in ogis_771
    assert "Pharnaces I rex Ponti" not in ogis_771
    athenaeus_hymn = search_passage_in_text(
        "[253]\nThey consecrated temples to Leaena Aphrodite\n"
        + "flattery filler line\n" * 15
        + ", in the twenty-second book of his Histories, has given the very ithyphallic hymn which they addressed to him -\n"
        "Behold the greatest of the gods and dearest",
        "6.253d--f",
        "athenaeus:deipnosophistae",
        hints_only=False,
    )
    assert "ithyphallic hymn" in athenaeus_hymn
    assert "Leaena Aphrodite" not in athenaeus_hymn
    seneca_ch8 = search_passage_in_text(
        "He is the custodian of the Appian Way; by that route Augustus went."
        + "\nchapter body" * 15
        + "\n8.1 Another chapter opening in the satire.",
        "8.1",
        "seneca:apocolocyntosis",
        hints_only=False,
    )
    assert "Another chapter opening" in seneca_ch8
    assert "Appian Way" not in seneca_ch8


def test_royal_release_cites_have_their_pages_and_land_on_the_release(tmp_path):
    """The registry has the pages for Polybius 25.3 and Diodorus 1.53--54, and each
    cite below lands on the words it rests on, not on an earlier line that carries
    the same number."""
    sample = tmp_path / "sample.tex"
    sample.write_text(
        r"Perseus \cite[25.3.1--3]{polybius:histories} and Sesoosis \cite[1.53.7--1.54.2]{diodorus:library}." + "\n",
        encoding="utf-8",
    )
    assert uncovered_numbered_url_cites([sample]) == []
    assert "book1C" in SOURCES["diodorus:library"]["urls"]

    cases = [
        ("polybius:histories", "25.3.1--3", "3. An unrelated opening",
         "Such also as still remained in Macedonia he released from their debts to the Royal exchequer,",
         "Royal exchequer"),
        ("diodorus:library", "1.53.7--1.54.2", "7 An unrelated opening",
         "he set free unharmed everyone who was held for some crime against the king",
         "crime against the king"),
        ("rosetta:decree", "lines 12--14", "{12 An unrelated opening",
         "of the revenues and taxes levied in Egypt some he has wholly remitted and others he has lightened,",
         "wholly remitted"),
        ("rosetta:decree", "lines 4--8", "{4 An unrelated opening",
         "for the feast of the assumption by Ptolemy of the kingship in which he succeeded his father,",
         "succeeded his father"),
        ("ptebt:1.5", "lines 1--5", "1 An unrelated opening",
         "proclaim an amnesty to all their subjects for errors, crimes, accusations,",
         "proclaim an amnesty"),
        ("bevan:ptolemaic", "253", "253 An unrelated opening",
         "the diadem bound round the head of the six-year-old child, the little heir to the great Ptolemaic",
         "six-year-old child"),
        ("bevan:ptolemaic", "261", "261 An unrelated opening",
         "of the king's enthronement as a Pharaoh on Phaophi 17",
         "enthronement as a Pharaoh"),
        ("bevan:ptolemaic", "262", "262 An unrelated opening",
         "young king's accession to perform a number of acts of grace.",
         "acts of grace"),
        ("bevan:ptolemaic", "315", "315 An unrelated opening",
         "1. An amnesty for all offences committed in the kingdom",
         "amnesty for all offences"),
    ]
    for key, passage, decoy, release, expected in cases:
        # The report looks up each page of a cite such as [253, 261] by itself.
        assert split_passages(passage) == [passage]
        text = decoy + "\nfiller line" * 15 + "\n" + release
        snippet = search_passage_in_text(text, passage, key)
        assert expected in snippet, f"{key} [{passage}] landed on {snippet!r}"
        assert "unrelated opening" not in snippet


def test_schurer_and_deissmann_pages_are_found_by_their_words_not_by_a_stray_number():
    """Both scans print page numbers only in running heads. Without a hint the look-up stops at a footnote of Schürer
    that cites pages 171-185 of another book, and at the number 379 in Deissmann's index."""
    cases = [
        (
            "schurer:jewishpeople2",
            "185",
            "The  same,  Handchgcschichte  der  Juden  (1879),  pp.  171-185.  Wiuer,  JIWB.",
            "for  example,  to  issue  warrants  to  the  congregations  (syna-\n"
            "gogues) in  Damascus  for  the  apprehension  of  the  Christians  in",
        ),
        (
            "deissmann:light",
            "379",
            "379.\nIII. No. 1086",
            "stantive πρεσβευτής, “ambassador,” were the proper\nterms in the Greek East for the Emperor’s Legate.’",
        ),
    ]
    for key, page, stray, target in cases:
        scan = stray + "\nfiller line" * 40 + "\n" + target
        found = search_passage_in_text(scan, page, key)
        assert target.splitlines()[-1] in found, f"{key} [{page}] found {found!r}"
        assert stray.splitlines()[0] not in found, f"{key} [{page}] stopped at the stray number: {found!r}"
        assert search_passage_in_text(stray, page, key, hints_only=True) == ""


def test_twelve_additional_works_exist_in_bibliography_and_registry():
    """Verify the twelve ancient, epigraphic, rabbinic, numismatic, and
    archaeological works added in #379 exist in both references.bib (with the
    matching ancient/modern keyword) and SOURCES with URLs and passage_hints."""
    expected_categories = {
        "aelian:varia": "ancient",
        "cirb:bosporus": "ancient",
        "dss:1qs": "ancient",
        "ieph": "ancient",
        "ikpriene": "ancient",
        "meiggslewis:ghi": "ancient",
        "mishnah": "ancient",
        "potter:oracle": "ancient",
        "tosefta": "ancient",
        "ameling:ijo2": "modern",
        "matheson:akeldama2009": "modern",
        "rpc:1": "modern",
    }
    bib_text = (PROJECT_ROOT / "references.bib").read_text(encoding="utf-8")
    bib_keywords = {}
    for block in re.split(r"(?m)^@", bib_text)[1:]:
        key_match = re.match(r"\w+\{([^,\s]+)", block)
        kw_match = re.search(r"keywords\s*=\s*\{([^}]+)\}", block, re.I)
        if key_match and kw_match:
            bib_keywords[key_match.group(1)] = kw_match.group(1).strip().lower()

    for key, category in expected_categories.items():
        assert bib_keywords.get(key) == category, (
            f"{key} expected references.bib keywords={{{category}}}, got {bib_keywords.get(key)!r}"
        )
        entry = SOURCES.get(key)
        assert entry is not None, f"{key} missing from SOURCES"
        assert entry["category"] == category
        assert entry.get("urls"), f"{key} has no download URLs"
        assert entry.get("passage_hints"), f"{key} has no passage_hints"


def test_expanded_books_and_tractate_pages_cover_added_citations(tmp_path):
    """Verify the three book-expanded entries (athenaeus:deipnosophistae books 9
    and 12, eusebius:pe book 1, tacitus:annals book 4) and three part-keyed
    entries (mishnah, tosefta, rpc:1) satisfy numbered-URL and named-part checks
    while still flagging uncovered books, tractates, and mints."""
    sample = tmp_path / "sample.tex"
    sample.write_text(
        "\n".join([
            r"Tyrian Heracles \cite[9.392d]{athenaeus:deipnosophistae} and Cacergetes \cite[12.549d]{athenaeus:deipnosophistae}.",
            r"Philo of Byblos \cite[1.10.44]{eusebius:pe} and Agrippina's memoirs \cite[4.53]{tacitus:annals}.",
            r"Mishnah \cite[Bekhorot 8:7]{mishnah} and \cite[Sanhedrin 6:5]{mishnah}.",
            r"Tosefta \cite[Ketubot 12]{tosefta} and \cite[Sanhedrin 9:8]{tosefta}.",
            r"Tyrian silver shekel \cite[Tyre 4619]{rpc:1}.",
        ]) + "\n",
        encoding="utf-8",
    )

    assert uncovered_numbered_url_cites([sample]) == []
    assert unpaged_part_cites([sample]) == []

    missing = tmp_path / "missing.tex"
    missing.write_text(
        "\n".join([
            r"Uncovered books \cite[10.415a]{athenaeus:deipnosophistae}, \cite[2.1]{eusebius:pe}, and \cite[2.10]{tacitus:annals}.",
            r"Covered tractate \cite[Bekhorot 8:7]{mishnah} beside uncovered \cite[Yoma 3:9]{mishnah}.",
            r"Covered tractate \cite[Ketubot 12]{tosefta} beside uncovered \cite[Shabbat 1:1]{tosefta}.",
            r"Covered mint \cite[Tyre 4619]{rpc:1} beside uncovered \cite[Antioch 4200]{rpc:1}.",
        ]) + "\n",
        encoding="utf-8",
    )
    assert uncovered_numbered_url_cites([missing]) == [
        ("athenaeus:deipnosophistae", 10),
        ("eusebius:pe", 2),
        ("tacitus:annals", 2),
    ]
    assert unpaged_part_cites([missing]) == [
        ("mishnah", "Yoma 3:9", "missing.tex:2"),
        ("rpc:1", "Antioch 4200", "missing.tex:4"),
        ("tosefta", "Shabbat 1:1", "missing.tex:3"),
    ]


def test_additional_passage_hints_locate_target_excerpts_and_preempt_decoys():
    """Verify every passage_hints entry added in #379 matches its downloaded
    line shape, keeps Aelian's 2.20 hint from hijacking other N.20 citations,
    and preempts TOC, commentary, or unrelated inscription decoys when
    hints_only=False."""
    cases = [
        ("aelian:varia", "2.20", '"Do you not know, Son, said he, that our Reign is but a glorious Servitude ?"', "glorious Servitude"),
        ("cirb:bosporus", "1281", "ἰσποιητοὶ {ἀ}δελφο̣[ὶ σεβόμενοι] | [Θε]ὸ̣ν Ὕψιστον ἀν̣[έστησαν τὸν]", "Ὕψιστον"),
        ("cirb:bosporus", "CIRB 1281", "adopted brothers who revere Theos Hypsistos", "adopted brothers"),
        ("dss:1qs", "3:4--9", "And by the spirit of holiness, which joins him to his truth, he is purified", "spirit of holiness"),
        ("dss:1qs", "4:20--21", "And he will sprinkle on him a spirit of truth like waters of cleansing", "waters of cleansing"),
        ("dss:1qs", "5:13--14", "He shall not enter the water to touch the purity of the men of holiness", "touch the purity"),
        ("ieph", "251", "760. C. Iulius Caesar, a. 48. Ephesi.\nϑεὸν ἐπιφανῇ xal χοινὸν τοῦ ἀνϑρωπίνου βίου σωτῆρα.", "Iulius Caesar"),
        ("ieph", "IEph 251", "760. C. Iulius Caesar, a. 48. Ephesi.\nϑεὸν ἐπιφανῇ xal χοινὸν τοῦ ἀνϑρωπίνου βίου σωτῆρα.", "Iulius Caesar"),
        ("ieph", "760", "760. C. Iulius Caesar, a. 48. Ephesi.\nϑεὸν ἐπιφανῇ xal χοινὸν τοῦ ἀνϑρωπίνου βίου σωτῆρα.", "Iulius Caesar"),
        ("ikpriene", "153", "157.  Inv.  17.  Zwei  Blöcke  eines  Außenarchitravs", "Außenarchitravs"),
        ("ikpriene", "157", "157.  Inv.  17.  Zwei  Blöcke  eines  Außenarchitravs", "Außenarchitravs"),
        ("ikpriene", "IK 69 153", "157.  Inv.  17.  Zwei  Blöcke  eines  Außenarchitravs", "Außenarchitravs"),
        ("ikpriene", "IvPriene 157", "157.  Inv.  17.  Zwei  Blöcke  eines  Außenarchitravs", "Außenarchitravs"),
        ("ikpriene", "155", "158.  luv.  65.  Zwei  Bruchstücke  von  dem  unteren  Kande  des  Zweifascien-Architravs  vom  Athenaaltar", "Athenaaltar"),
        ("ikpriene", "158b", "158.  luv.  65.  Zwei  Bruchstücke  von  dem  unteren  Kande  des  Zweifascien-Architravs  vom  Athenaaltar", "Athenaaltar"),
        ("ikpriene", "158", "158.  luv.  65.  Zwei  Bruchstücke  von  dem  unteren  Kande  des  Zweifascien-Architravs  vom  Athenaaltar", "Athenaaltar"),
        ("ikpriene", "IK 69 155", "158.  luv.  65.  Zwei  Bruchstücke  von  dem  unteren  Kande  des  Zweifascien-Architravs  vom  Athenaaltar", "Athenaaltar"),
        ("ikpriene", "IvPriene 158b", "158.  luv.  65.  Zwei  Bruchstücke  von  dem  unteren  Kande  des  Zweifascien-Architravs  vom  Athenaaltar", "Athenaaltar"),
        ("meiggslewis:ghi", "12", "a) Βασιλεὺς [βα]σιλέ-\nων Δαρεῖος ὁ Ὑσ-\nτάσπεω Γαδάται", "Δαρεῖος"),
        ("meiggslewis:ghi", "ML 12", "a) Βασιλεὺς [βα]σιλέ-\nων Δαρεῖος ὁ Ὑσ-\nτάσπεω Γαδάται", "Δαρεῖος"),
        ("meiggslewis:ghi", "ML 12, lines 1--29", "a) Βασιλεὺς [βα]σιλέ-\nων Δαρεῖος ὁ Ὑσ-\nτάσπεω Γαδάται", "Δαρεῖος"),
        ("meiggslewis:ghi", "12, lines 18--29", "ὑπὲρ θεῶν μου διάθε-\nσιν ἀφανίζεις, δώσω\nφυτουργοὺς γὰρ\nἱεροὺς ᾿Απόλλωνος", "φυτουργοὺς"),
        ("meiggslewis:ghi", "ML 12, lines 18--29", "ὑπὲρ θεῶν μου διάθε-\nσιν ἀφανίζεις, δώσω\nφυτουργοὺς γὰρ\nἱεροὺς ᾿Απόλλωνος", "φυτουργοὺς"),
        ("meiggslewis:ghi", "115a", "a) Βασιλεὺς [βα]σιλέ-\nων Δαρεῖος ὁ Ὑσ-", "Δαρεῖος"),
        ("meiggslewis:ghi", "115", "a) Βασιλεὺς [βα]σιλέ-\nων Δαρεῖος ὁ Ὑσ-", "Δαρεῖος"),
        ("mishnah", "Bekhorot 8:7", "are calculated using a Tyrian maneh.", "Tyrian maneh"),
        ("mishnah", "Sanhedrin 6:5", "Rather, two graveyards were established for the burial of those executed by the court", "two graveyards"),
        ("potter:oracle", "P. Rainer G 19 813", "the king the dispenser of good,\nborn of the Sun\n, established by the great goddess", "dispenser of good"),
        ("potter:oracle", "P. Rainer 19 813", "the king the dispenser of good,\nborn of the Sun\n, established by the great goddess", "dispenser of good"),
        ("potter:oracle", "2.8", "the king the dispenser of good,\nborn of the Sun\n, established by the great goddess", "dispenser of good"),
        ("tosefta", "Ketubot 12", "Money that the Torah speaks about in any place is Tyrian money; Tyrian money is Yerushalmi money.", "Yerushalmi money"),
        ("tosefta", "Ketubot 12:14", "Money that the Torah speaks about in any place is Tyrian money; Tyrian money is Yerushalmi money.", "Yerushalmi money"),
        ("tosefta", "Sanhedrin 9:8", "לא היו קוברין אותו בקברי אבותיו אלא בקברי ב\"ד שני קברות היו מתוקנין לב\"ד", "בקברי אבותיו"),
        ("tosefta", "Sanhedrin 9:3", "לא היו קוברין אותו בקברי אבותיו אלא בקברי ב\"ד שני קברות היו מתוקנין לב\"ד", "בקברי אבותיו"),
        ("ameling:ijo2", "37", "(f) τόπος εἰουδέων τῶν καὶ θεοσεβίον", "θεοσεβίον"),
        ("ameling:ijo2", "IJO II 37", "(f) Place of the Judeans who are also god–fearers", "Judeans who are also god"),
        ("matheson:akeldama2009", "e8319", "the discovery of degraded shroud textile, with a simple weave and a clump of human hair", "degraded shroud textile"),
        ("rpc:1", "4619", "laureate head of Heracles (Melqart) with lion skin knotted about neck, right", "Heracles (Melqart)"),
        ("rpc:1", "Tyre 4619", "Τύρου ἱερᾶς καὶ ἀσύλου πʹ", "Τύρου ἱερᾶς"),
        ("athenaeus:deipnosophistae", "9.392d", "restored  to  life  by  lolaus,  who  brought  a  quail  to  him", "quail"),
        ("athenaeus:deipnosophistae", "392", "restored  to  life  by  lolaus,  who  brought  a  quail  to  him", "quail"),
        ("athenaeus:deipnosophistae", "12.549d", 'the same who caused himself to be styled Euergetes ["Benefactor"], but who was called Cacergetes ["Malefactor"]', "Cacergetes"),
        ("athenaeus:deipnosophistae", "549", 'the same who caused himself to be styled Euergetes ["Benefactor"], but who was called Cacergetes ["Malefactor"]', "Cacergetes"),
        ("eusebius:pe", "1.10.44", "Anobret an only begotten son, whom they on this account called ledud", "only begotten son"),
        ("tacitus:annals", "4.53", "found in the memoirs of the younger Agrippina, the mother of the emperor\nNero", "younger Agrippina"),
    ]
    assert len(cases) == 45
    for key, passage, sample_text, expected in cases:
        snippet = search_passage_in_text(sample_text, passage, key, hints_only=True)
        assert expected in snippet, f"{key} [{passage}] failed hint lookup: {snippet!r}"

    assert search_passage_in_text(
        '"our Reign is but a glorious Servitude"', "1.20", "aelian:varia", hints_only=True
    ) == ""
    assert search_passage_in_text(
        "157. (Fr. G 2a) unrelated topos inscription", "157", "ikpriene", hints_only=True
    ) == ""
    assert search_passage_in_text(
        "760; unrelated journal page reference", "760", "ieph", hints_only=True
    ) == ""

    aelian_body = search_passage_in_text(
        "20. Of the meekness of King Antigonus.\n"
        + "table of contents filler\n" * 15
        + '"Do you not know, Son, said he, that our Reign is but a glorious Servitude ?"',
        "2.20",
        "aelian:varia",
        hints_only=False,
    )
    assert "glorious Servitude" in aelian_body
    assert "20. Of the meekness" not in aelian_body

    for passage in ("760", "IEph 251"):
        ieph_body = search_passage_in_text(
            "251\nPomtow Jahrbb.Phil.1896, 760; commentary citation\n"
            + "apparatus filler\n" * 15
            + "760. C. Iulius Caesar, a. 48. Ephesi.\n"
            "ϑεὸν ἐπιφανῇ xal χοινὸν τοῦ ἀνϑρωπίνου βίου σωτῆρα.",
            passage,
            "ieph",
            hints_only=False,
        )
        assert "Iulius Caesar" in ieph_body
        assert "Pomtow" not in ieph_body

    for passage in ("153", "IK 69 153"):
        ikpriene_body = search_passage_in_text(
            "69\n157. (Fr. G 2a) unrelated topos inscription\n"
            + "filler line\n" * 15
            + "157.  Inv.  17.  Zwei  Blöcke  eines  Außenarchitravs",
            passage,
            "ikpriene",
            hints_only=False,
        )
        assert "Außenarchitravs" in ikpriene_body
        assert "Fr. G 2a" not in ikpriene_body

    for passage in ("12, lines 18--29", "ML 12, lines 18--29"):
        gadatas_rebuke = search_passage_in_text(
            "12. Unrelated introductory inscription\n"
            + "filler line\n" * 15
            + "a) Βασιλεὺς [βα]σιλέ-\nων Δαρεῖος\n"
            + "line filler\n" * 15
            + "ὑπὲρ θεῶν μου διάθε-\nσιν ἀφανίζεις, δώσω\nφυτουργοὺς γὰρ ἱεροὺς ᾿Απόλλωνος",
            passage,
            "meiggslewis:ghi",
            hints_only=False,
        )
        assert "φυτουργοὺς" in gadatas_rebuke
        assert "Unrelated introductory" not in gadatas_rebuke
