#!/usr/bin/env python3
"""Tests for verify_citations.py."""

import ast
from pathlib import Path

import pytest

import review_citations
import verify_citations
from verify_citations import find_source_files, normalize_ref, search_passage_in_text


def test_odyssey_book_nine_ignores_gutenberg_license_number():
    text = """1.E.9. License terms
Unrelated front matter.

The Cyclops asked his name.
My name is Noman; this is what my father and mother call me.
"""

    snippet = search_passage_in_text(text, "9", "homer:odyssey")

    assert "Noman" in snippet
    assert "License terms" not in snippet


def test_odyssey_book_ten_finds_circe_passage():
    text = """BOOK X
Circe gave them drink, and when they had drunk she turned them into pigs.
They retained their human senses.
"""

    snippet = search_passage_in_text(text, "10", "homer:odyssey")

    assert "turned them into pigs" in snippet


@pytest.mark.parametrize(
    ("key", "passage", "page", "chapter_text"),
    [
        (
            "plutarch:lives",
            "27--28",
            "27",
            "the prophet gave him salutation from the god as from a father.",
        ),
        (
            "plutarch:deiside",
            "54--55",
            "54",
            "the Word, that is to say Reason, testifies to the order of the world.",
        ),
    ],
)
def test_plutarch_chapter_ignores_the_same_numbered_loeb_page(key, passage, page, chapter_text):
    """Thayer's Plutarch prints Loeb page numbers as bare numbers beside the
    chapter numbers, so a bare-number match lands on the page, not the chapter."""
    text = f"""{page}
Loeb page text from a different chapter.
More of that page.

{chapter_text}
"""

    snippet = search_passage_in_text(text, passage, key)

    assert chapter_text in snippet
    assert "Loeb page text" not in snippet


def test_refutation_greek_section_ignores_the_same_numbered_translation_chapter():
    """The Refutation is cited by its Greek numbering. Greek 7.22, where
    Basilides quotes John 1:9, is chapter 10 of Book VII in the ANF translation,
    whose own chapter 22 is the Ebionites, so a chapter-number match lands there."""
    text = """Chapter 10. Origin of the World; Basilides' Account of the
Sonship.
And this, he says, is that which has been stated in the
Gospels
:
He was the
true
light, which lights every man that comes into the world.
He derives his originating principles from that Seed.
More of chapter 10.
More of chapter 10.
More of chapter 10.
More of chapter 10.
Chapter 22. Doctrine of the Ebionaeans.
"""

    snippet = search_passage_in_text(text, "7.22", "hippolytus:refutatio")

    assert "which lights every man" in snippet
    assert "Ebionaeans" not in snippet


@pytest.mark.parametrize(
    ("passage", "text", "expected"),
    [
        (
            "434",
            "The stranger never flinched, nor thought to flee when the guard arrived.",
            "never flinched",
        ),
        (
            "443",
            "The fetter and manacle fell away, and the bars slid back untouched.",
            "bars slid back untouched",
        ),
        (
            "576",
            "Spirit of the Chained Earthquake, answer the imprisoned god.",
            "Chained Earthquake",
        ),
    ],
)
def test_bacchae_registry_hints_find_unnumbered_passages(passage, text, expected):
    snippet = search_passage_in_text(text, passage, "euripides:bacchae")

    assert expected in snippet


def test_registered_hint_falls_back_to_generic_section_search():
    text = """Earlier material.
443. The numbered fallback passage begins here.
Further context.
"""

    snippet = search_passage_in_text(text, "443", "euripides:bacchae")

    assert "numbered fallback passage" in snippet


def test_generic_section_search_still_handles_numbered_sources():
    text = """Earlier material.
14. The cited section begins here.
Further context.
"""

    snippet = search_passage_in_text(text, "14", "example:source")

    assert "The cited section begins here" in snippet


def test_search_returns_empty_string_when_no_passage_matches():
    snippet = search_passage_in_text(
        "This source contains no matching passage.",
        "443",
        "euripides:bacchae",
    )

    assert snippet == ""


def test_book_heading_alone_does_not_locate_a_missing_section():
    """A truncated book2.txt reported josephus:war 2.497--507 as LOCATED on
    nothing but its "Book II" heading; the heading says nothing about the
    cited section."""
    text = """Book II
1
NOW the necessity which Archelaus was under of taking a journey to
Rome was the occasion of new disturbances.
"""

    snippet = search_passage_in_text(text, "2.497--507", "josephus:war")

    assert snippet == ""


def test_bracketed_section_marker_locates_a_book_section_reference():
    text = """Book II
[
497
]
Now the people of Cesarea had slain the Jews that were among them.
"""

    snippet = search_passage_in_text(text, "2.497--507", "josephus:war")

    assert "Cesarea" in snippet


def test_a_marker_later_in_the_cited_range_locates_the_passage():
    """Chunked texts may only mark a later section of the range: book2.txt
    carries a [507] marker but no [497]."""
    text = """Book II
[
507
]
And thus were the Jews of Cesarea destroyed in one hour.
"""

    snippet = search_passage_in_text(text, "2.497--507", "josephus:war")

    assert "destroyed in one hour" in snippet


def test_a_nearby_preceding_chunk_marker_anchors_the_passage():
    """Perseus renders one marker per chunk, so War 4.317 sits inside the
    chunk marked [314]; the snippet names the anchor it reads from."""
    text = """[
310
]
Text of an earlier chunk.
[
314
]
The chunk containing the cited section. Ananus was slain here.
[
326
]
A later chunk.
"""

    snippet = search_passage_in_text(text, "4.317", "josephus:war")

    assert snippet.startswith("(from the chunk marked [314])")
    assert "Ananus" in snippet


def test_a_far_away_marker_does_not_anchor_the_passage():
    """A marker more than 40 sections before the citation is unrelated
    numbering, not the containing chunk."""
    text = """[
100
]
First chunk.
[
150
]
Second chunk.
[
200
]
Third chunk.
"""

    snippet = search_passage_in_text(text, "4.317", "josephus:war")

    assert snippet == ""


def test_sparse_numbers_do_not_anchor_as_chunk_markers():
    """A stray number (page numbering, a date) is not chunk structure, so
    it does not anchor a nearby citation."""
    text = """Some narrative text.
312
More narrative text without any chunk markers.
"""

    snippet = search_passage_in_text(text, "6.315", "example:source")

    assert snippet == ""


def test_resetting_subsection_numbers_do_not_anchor_as_chunk_markers():
    """LacusCurtius interleaves chapter markers with per-chapter subsection
    numbers (17, then 1-5, then 18, ...). A citation of chapter 15 must not
    anchor on a subsection "9" line: only numbers larger than every earlier
    number in the file read as chunk structure."""
    text = """Epitome of Book LXVI
17
1
Vespasian fell sick.
2
Portents had occurred.
9
A subsection of a much later chapter.
18
At his death Titus succeeded to the rule.
"""

    snippet = search_passage_in_text(text, "66.15", "example:source")

    assert snippet == ""


def test_a_book_reference_never_searches_a_different_book_file(tmp_path, monkeypatch):
    """A [497] marker in book3.txt located a josephus:war 2.497--507
    citation; the file for another book can only present the wrong passage."""
    source_dir = tmp_path / "patristic" / "epiphanius_panarion"
    source_dir.mkdir(parents=True)
    for name in ("book3.txt", "book51.txt", "full.txt"):
        (source_dir / name).write_text("placeholder", encoding="utf-8")
    monkeypatch.setattr(verify_citations, "SOURCES_DIR", tmp_path)

    ref = normalize_ref("51.22")
    names = [f.name for f in find_source_files("epiphanius:panarion", ref=ref)]

    assert names == ["book51.txt", "full.txt"]


def epiphanius_sources_dir(tmp_path):
    source_dir = tmp_path / "patristic" / "epiphanius_panarion"
    source_dir.mkdir(parents=True)
    for name in ("book51.txt", "full.txt"):
        (source_dir / name).write_text("placeholder", encoding="utf-8")
    return tmp_path


def selected_file_names(tmp_path, passage, monkeypatch):
    monkeypatch.setattr(verify_citations, "SOURCES_DIR", epiphanius_sources_dir(tmp_path))
    ref = normalize_ref(passage) if passage is not None else None
    return [f.name for f in find_source_files("epiphanius:panarion", ref=ref)]


def test_reference_without_a_book_number_searches_general_files_first(tmp_path, monkeypatch):
    assert selected_file_names(tmp_path, "42", monkeypatch) == ["full.txt", "book51.txt"]


def test_reference_with_a_book_number_searches_that_book_first(tmp_path, monkeypatch):
    assert selected_file_names(tmp_path, "51.22", monkeypatch) == ["book51.txt", "full.txt"]


def test_citation_without_a_passage_keeps_alphabetical_order(tmp_path, monkeypatch):
    assert selected_file_names(tmp_path, None, monkeypatch) == ["book51.txt", "full.txt"]


def test_registered_hint_reaches_a_file_outside_the_cited_book(tmp_path, monkeypatch):
    """Thayer's Cassius Dio page split does not follow the citation's
    edition numbering: the passage cited as 66.15 sits on the "65" page.
    The hint pass searches every file of the source, not only the files
    the cited book number selects."""
    source_dir = tmp_path / "ancient" / "example_source"
    source_dir.mkdir(parents=True)
    (source_dir / "book65.txt").write_text(
        "Berenice was at the very height of her power.\n",
        encoding="utf-8",
    )
    (source_dir / "book66.txt").write_text(
        "Text of the next book, without the passage.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(verify_citations, "SOURCES_DIR", tmp_path)
    monkeypatch.setitem(
        verify_citations.SOURCES,
        "example:source",
        {
            "category": "ancient",
            "urls": {},
            "passage_hints": {15: [r"height of her power"]},
        },
    )
    citation = verify_citations.Citation(
        file="chapter2.tex",
        line_num=1,
        key="example:source",
        passage="66.15",
        context="",
    )

    verify_citations.verify_citation(citation)

    assert citation.status == "LOCATED"
    assert citation.snippet.startswith("[book65.txt]")


def test_hints_only_search_suppresses_the_section_number_fallback():
    text = "7. A same-numbered section in the wrong file.\n"

    snippet = search_passage_in_text(text, "16.2.7", "example:source", hints_only=True)

    assert snippet == ""


def test_registered_hint_in_a_later_file_beats_an_earlier_section_match(tmp_path, monkeypatch):
    """The hinted passage sits in book16ch2.txt, but book16ch1.txt sorts first
    and contains a bare section-number match. The hint must win."""
    source_dir = tmp_path / "ancient" / "example_source"
    source_dir.mkdir(parents=True)
    (source_dir / "book16ch1.txt").write_text(
        "7. A same-numbered section in the wrong chapter file.\n",
        encoding="utf-8",
    )
    (source_dir / "book16ch2.txt").write_text(
        "The hinted passage about the dragon begins here.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(verify_citations, "SOURCES_DIR", tmp_path)
    monkeypatch.setitem(
        verify_citations.SOURCES,
        "example:source",
        {
            "category": "ancient",
            "urls": {},
            "passage_hints": {7: [r"hinted passage about the dragon"]},
        },
    )
    citation = verify_citations.Citation(
        file="chapter5.tex",
        line_num=1,
        key="example:source",
        passage="16.2.7",
        context="",
    )

    verify_citations.verify_citation(citation)

    assert citation.status == "LOCATED"
    assert citation.snippet.startswith("[book16ch2.txt]")


SNIPPET_GAP = "Other text.\n" * 8


def part_file_names(tmp_path, monkeypatch, passage, registered, downloaded):
    source_dir = tmp_path / "ancient" / "example_lives"
    source_dir.mkdir(parents=True)
    for name in downloaded:
        (source_dir / f"{name}.txt").write_text("placeholder", encoding="utf-8")
    monkeypatch.setattr(verify_citations, "SOURCES_DIR", tmp_path)
    monkeypatch.setitem(
        verify_citations.SOURCES,
        "example:lives",
        {"category": "ancient", "urls": {name: "" for name in registered}},
    )
    return [f.name for f in find_source_files("example:lives", ref=normalize_ref(passage))]


def test_a_reference_naming_a_part_searches_only_that_parts_file(tmp_path, monkeypatch):
    """The chapter 16 marker in augustus.txt, which sorts first, located a
    Nero 16 citation of the Lives of the Caesars although nero.txt was there."""
    names = part_file_names(
        tmp_path, monkeypatch, "Nero 16", ["augustus", "nero"], ["augustus", "nero"]
    )

    assert names == ["nero.txt"]


def test_a_part_split_across_pages_keeps_every_page_and_the_general_files(tmp_path, monkeypatch):
    names = part_file_names(
        tmp_path,
        monkeypatch,
        "Alexander 1.2",
        ["alexander_1", "alexander_2", "sertorius"],
        ["alexander_1", "alexander_2", "full", "sertorius"],
    )

    assert names == ["alexander_1.txt", "alexander_2.txt", "full.txt"]


def test_a_named_part_that_was_not_downloaded_leaves_nothing_to_search(tmp_path, monkeypatch):
    names = part_file_names(
        tmp_path, monkeypatch, "Lysander 28.4", ["alexander_1", "lysander"], ["alexander_1"]
    )

    assert names == []


def test_a_keyword_naming_no_part_keeps_the_general_file_order(tmp_path, monkeypatch):
    names = part_file_names(
        tmp_path, monkeypatch, "Chapter 14", ["book2", "full"], ["book2", "full"]
    )

    assert names == ["full.txt", "book2.txt"]


def test_a_hint_registered_under_the_cited_passage_beats_a_bare_number(monkeypatch):
    """A keyword reference such as Nero 16 has no section number, so a hint
    keyed by section number could never reach it."""
    text = "In the eleventh\n16\nyear of his age.\n" + SNIPPET_GAP + "Punishment was inflicted.\n"
    monkeypatch.setitem(
        verify_citations.SOURCES,
        "example:lives",
        {"category": "ancient", "urls": {}, "passage_hints": {"Nero 16": [r"Punishment was"]}},
    )

    snippet = search_passage_in_text(text, "Nero 16", "example:lives")

    assert "Punishment was" in snippet
    assert "eleventh" not in snippet


REGISTERED_PAGES = [
    (
        "tacitus:annals",
        "15.44",
        {
            "book15.txt": "Book XV Chapters 1-32\n25\nto the tetrarchs\n44\nWhen Paetus returned\n",
            "book15b.txt": "Book XV Chapters 33-47\n44\n1\na class of men, loathed for "
            "their vices, whom the crowd styled Christians.\n",
        },
        "book15b.txt",
    ),
    (
        "suetonius:caesars",
        "Nero 16",
        {
            "augustus.txt": "15\n1\nAfter the capture of Perusia\n16\n1\nThe Sicilian war\n",
            "nero.txt": "In the eleventh\n16\nyear of his age\n" + SNIPPET_GAP + "Punishment was "
            "inflicted on the Christians, a class of men given to a new superstition.\n",
        },
        "nero.txt",
    ),
]


def write_pages(tmp_path, monkeypatch, key, pages):
    source_dir = tmp_path / "ancient" / key.replace(":", "_")
    source_dir.mkdir(parents=True)
    for name, text in pages.items():
        (source_dir / name).write_text(text, encoding="utf-8")
    monkeypatch.setattr(verify_citations, "SOURCES_DIR", tmp_path)


@pytest.mark.parametrize("key, passage, pages, expected", REGISTERED_PAGES)
def test_the_registry_places_annals_15_44_and_nero_16_on_their_pages(
    tmp_path, monkeypatch, key, passage, pages, expected
):
    """Annals Book XV is two pages, and the Lives of the Caesars are one page
    per Life; each citation's text sits on the page named here."""
    write_pages(tmp_path, monkeypatch, key, pages)
    citation = verify_citations.Citation(
        file="chapter6.tex", line_num=1, key=key, passage=passage, context=""
    )

    verify_citations.verify_citation(citation)

    assert citation.status == "LOCATED"
    assert citation.snippet.startswith(f"[{expected}]")
    assert "Christians" in citation.snippet


@pytest.mark.parametrize("key, passage, pages, expected", REGISTERED_PAGES)
def test_the_review_table_shows_annals_15_44_and_nero_16_from_their_pages(
    tmp_path, monkeypatch, key, passage, pages, expected
):
    """The review table pairs each claim with its source snippet, so it must
    reach the same page as verify_citation; searching book15.txt first without
    the hints stopped on footnote marker 44 in chapter 25."""
    write_pages(tmp_path, monkeypatch, key, pages)
    book = tmp_path / "book"
    book.mkdir()
    (book / "chapter6.tex").write_text(
        f"Nero blamed the Christians for the fire.\\cite[{passage}]{{{key}}}\n", encoding="utf-8"
    )
    monkeypatch.setattr(review_citations, "PROJECT_ROOT", book)

    found = review_citations.get_all_found_citations()

    assert [c.snippet.split("]", 1)[0] for c in found] == [f"[{expected}"]
    assert "Christians" in found[0].snippet


def _status_assignments():
    """Every `<name>.status = ...` assignment in verify_citations.py, as
    (line number, value node)."""
    source = Path(verify_citations.__file__).read_text(encoding="utf-8")
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets = [node.target]
        else:
            continue
        for target in targets:
            if isinstance(target, ast.Attribute) and target.attr == "status":
                found.append((node.lineno, node.value))
    return found


def test_the_declared_statuses_are_the_six_location_statuses():
    """The script locates passages and presents them; the reviewer judges.
    A status naming a verdict or a score fails here at the commit that adds it."""
    assert verify_citations.STATUSES == (
        "LOCATED",
        "NO_PASSAGE",
        "MODERN",
        "NOT_FOUND",
        "NO_SOURCE",
        "UNKNOWN_KEY",
    )


def test_every_assigned_status_is_declared_and_every_declared_status_is_assigned():
    assignments = _status_assignments()
    assert assignments, "no `.status =` assignment found in verify_citations.py"

    computed = [
        lineno
        for lineno, value in assignments
        if not (isinstance(value, ast.Constant) and isinstance(value.value, str))
    ]
    assert computed == [], (
        f"status assigned from a non-literal at line(s) {computed}; "
        "a status is one of the STATUSES literals, never computed"
    )

    assigned = {value.value for _, value in assignments}
    assert assigned == set(verify_citations.STATUSES)


def test_normalize_ref_parses_semicolon_sub_references_without_leaking_range_end():
    """Semicolon-separated passages parse independently so a range on a later
    passage never leaks section_end onto the first passage (#255)."""
    philo = normalize_ref("1.81; 4.123--125")
    assert philo == {
        "book": 1,
        "section": 81,
        "sub_refs": [
            {"book": 1, "section": 81},
            {"book": 4, "section": 123, "section_end": 125},
        ],
    }

    josephus_diff_books = normalize_ref("18.159; 19.276--277")
    assert "section_end" not in josephus_diff_books
    assert josephus_diff_books["sub_refs"] == [
        {"book": 18, "section": 159},
        {"book": 19, "section": 276, "section_end": 277},
    ]

    josephus_same_book = normalize_ref("18.26; 18.34--35")
    assert "section_end" not in josephus_same_book
    assert josephus_same_book["sub_refs"] == [
        {"book": 18, "section": 26},
        {"book": 18, "section": 34, "section_end": 35},
    ]

    both_ranges = normalize_ref("18.1--10; 19.276--277")
    assert both_ranges["section_end"] == 10
    assert both_ranges["sub_refs"] == [
        {"book": 18, "section": 1, "section_end": 10},
        {"book": 19, "section": 276, "section_end": 277},
    ]

    keyword_multi = normalize_ref("Vision 3; Similitude 9")
    assert keyword_multi == {
        "keyword": "Vision",
        "number": 3,
        "sub_refs": [
            {"keyword": "Vision", "number": 3},
            {"keyword": "Similitude", "number": 9},
        ],
    }

    assert normalize_ref("1.81; ") == {"book": 1, "section": 81}
    assert normalize_ref(" ; ") == {}


def test_leaked_range_end_from_later_semicolon_passage_does_not_locate_first():
    """Before fixing #255, '18.26; 18.34--35' leaked section_end=35 onto 18.26
    so a file containing only section 34 falsely located 18.26."""
    book18_without_26 = "34. Ananus and Caiaphas held office in Judea.\n"

    snippet = search_passage_in_text(book18_without_26, "18.26; 18.34--35", "josephus:ant")

    assert snippet == ""


def test_extract_citations_and_reports_present_every_semicolon_passage(tmp_path, monkeypatch):
    """Every sub-passage in a semicolon-separated \\cite command is located
    independently and presented in both verification_report.md and
    citation_review.html."""
    write_pages(
        tmp_path,
        monkeypatch,
        "philo:specleg",
        {
            "book1.txt": "81. The high priest is consecrated as cosmic mediator.\n",
            "book4.txt": "123. The law guards justice across the commonwealth.\n",
        },
    )
    write_pages(
        tmp_path,
        monkeypatch,
        "pliny:nh",
        {
            "book2.txt": "In the island of Andros, a spring runs with wine on the feast.\n",
            "book31.txt": "Andros, consecrated to Father Liber, from which wine flows.\n",
        },
    )
    tex_path = tmp_path / "chapter4.tex"
    tex_path.write_text(
        "The high priest intercedes \\cite[1.81; 4.123--125]{philo:specleg}\n"
        "and the spring runs with wine \\cite[2.231; 31.16]{pliny:nh}.\n",
        encoding="utf-8",
    )

    citations = verify_citations.extract_citations(tex_path)
    assert [(c.key, c.passage) for c in citations] == [
        ("philo:specleg", "1.81"),
        ("philo:specleg", "4.123--125"),
        ("pliny:nh", "2.231"),
        ("pliny:nh", "31.16"),
    ]

    for c in citations:
        verify_citations.verify_citation(c, deep=True)
        c.claim_text = verify_citations.extract_claim(tex_path, c.line_num)

    assert [c.status for c in citations] == ["LOCATED", "LOCATED", "LOCATED", "LOCATED"]
    assert citations[0].snippet.startswith("[book1.txt]")
    assert "cosmic mediator" in citations[0].snippet
    assert citations[1].snippet.startswith("[book4.txt]")
    assert "guards justice" in citations[1].snippet
    assert citations[2].snippet.startswith("[book2.txt]")
    assert "In the island of Andros" in citations[2].snippet
    assert citations[3].snippet.startswith("[book31.txt]")
    assert "consecrated to Father Liber" in citations[3].snippet

    md_path = tmp_path / "verification_report.md"
    html_path = tmp_path / "citation_review.html"
    md_report = verify_citations.generate_report(citations, md_path)
    html_report = verify_citations.generate_review_report(citations, html_path)

    for expected in (
        "\\cite[1.81]{philo:specleg}",
        "\\cite[4.123--125]{philo:specleg}",
        "\\cite[2.231]{pliny:nh}",
        "\\cite[31.16]{pliny:nh}",
        "cosmic mediator",
        "guards justice",
        "In the island of Andros",
        "consecrated to Father Liber",
    ):
        assert expected in md_report
        assert expected in html_report


def test_direct_multi_passage_verify_citation_handles_full_partial_and_missing_sources(
    tmp_path, monkeypatch
):
    """Direct verify_citation calls with a semicolon-joined passage locate
    every sub-passage independently, report NOT_FOUND when any sub-passage is
    missing, and keep all sub-passages visible in both reports."""
    long_book1 = "81. First passage marker. " + ("alpha " * 90) + "\n"
    long_book4 = "123. Second passage marker. " + ("omega " * 90) + "\n"
    write_pages(
        tmp_path,
        monkeypatch,
        "philo:specleg",
        {"book1.txt": long_book1, "book4.txt": long_book4},
    )

    both_found = verify_citations.Citation(
        file="chapter4.tex",
        line_num=830,
        key="philo:specleg",
        passage="1.81; 4.123--125",
        context="context",
    )
    verify_citations.verify_citation(both_found)
    assert both_found.status == "LOCATED"
    assert "[1.81 | book1.txt]" in both_found.snippet
    assert "First passage marker" in both_found.snippet
    assert "[4.123--125 | book4.txt]" in both_found.snippet
    assert "Second passage marker" in both_found.snippet

    md_report = verify_citations.generate_report([both_found], tmp_path / "report.md")
    html_report = verify_citations.generate_review_report([both_found], tmp_path / "review.html")
    assert "First passage marker" in md_report
    assert "Second passage marker" in md_report
    assert "First passage marker" in html_report
    assert "Second passage marker" in html_report

    (tmp_path / "ancient" / "philo_specleg" / "book4.txt").write_text(
        "99. Unrelated section.\n", encoding="utf-8"
    )
    partial = verify_citations.Citation(
        file="chapter4.tex",
        line_num=830,
        key="philo:specleg",
        passage="1.81; 4.123--125",
        context="context",
    )
    verify_citations.verify_citation(partial)
    assert partial.status == "NOT_FOUND"
    assert "[1.81 | book1.txt]" in partial.snippet
    assert "[4.123--125]" in partial.snippet

    (tmp_path / "ancient" / "philo_specleg" / "book4.txt").unlink()
    missing_book = verify_citations.Citation(
        file="chapter4.tex",
        line_num=830,
        key="philo:specleg",
        passage="1.81; 4.123--125",
        context="context",
    )
    verify_citations.verify_citation(missing_book)
    assert missing_book.status == "NOT_FOUND"
    assert "[1.81 | book1.txt]" in missing_book.snippet
    assert "No downloaded source file" in missing_book.snippet

    monkeypatch.setattr(verify_citations, "SOURCES_DIR", tmp_path / "empty_sources")
    missing_source = verify_citations.Citation(
        file="chapter4.tex",
        line_num=830,
        key="philo:specleg",
        passage="1.81; 4.123--125",
        context="context",
    )
    verify_citations.verify_citation(missing_source)
    assert missing_source.status == "NO_SOURCE"

