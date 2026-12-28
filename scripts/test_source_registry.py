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


def test_every_book_numbered_cite_has_a_covering_book_url():
    """A cite like [37.18] into a source whose URLs are book-keyed needs a URL
    covering that book (book37, or a split key like book2a or book16ch2).
    Without one the locator falls back to the other books' files and can
    present a same-numbered section from the wrong book as LOCATED."""
    uncovered = []
    for key, book in sorted(book_numbered_cites()):
        source = SOURCES.get(key)
        if not source:
            continue
        url_keys = [k for k in source.get("urls", {}) if re.match(r"book\d", k)]
        if not url_keys:
            continue
        if any(re.match(rf"book{book}(\D|$)", k) for k in url_keys):
            continue
        uncovered.append((key, book))
    assert uncovered == [], (
        f"Book-numbered cites without a covering registry URL: {uncovered}"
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


PARAGRAPH_PATTERN = re.compile(r"^(\d+)(?:\s*-{1,2}\s*(\d+))?$")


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
