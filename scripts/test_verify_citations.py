#!/usr/bin/env python3
"""Tests for verify_citations.py."""

import ast
from pathlib import Path

import pytest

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


@pytest.mark.parametrize(
    "passage, expected",
    [
        ("Syrian Wars 56", {"keyword": "Syrian Wars", "number": 56}),
        ("Syrian Wars 56--57", {"keyword": "Syrian Wars", "number": 56}),
        ("Syrian~Wars~56", {"keyword": "Syrian Wars", "number": 56}),
        ("Civil Wars 1.56", {"book": 1, "section": 56}),
    ],
)
def test_a_part_named_in_several_words_is_read_as_that_part(passage, expected):
    """Read as the bare section 56, Syrian Wars 56 located Civil Wars 1.56. A
    name followed by a book and section keeps both numbers, and a LaTeX tie
    reads as the space it prints."""
    assert normalize_ref(passage) == expected


@pytest.mark.parametrize(
    "downloaded, expected",
    [(["civilwars1", "syrianwars_12"], ["syrianwars_12.txt"]), (["civilwars1"], [])],
)
def test_a_part_named_in_several_words_searches_only_its_page(tmp_path, monkeypatch, downloaded, expected):
    names = part_file_names(
        tmp_path, monkeypatch, "Syrian Wars 56", ["civilwars1", "syrianwars_12"], downloaded
    )

    assert names == expected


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


SENECA_LETTERS = {
    "full.txt": "14.\nCan anyone be found who would prefer wasting away in pain, dying limb by limb,\n",
    "letter90.txt": "14.\nHow, I ask, can you consistently admire both Diogenes and Daedalus? Which of these two "
    "seems to you a wise man—the one who devised the saw, or the one who, on seeing a boy drink water from "
    "the hollow of his hand, forthwith took his cup from his wallet and\n",
}

APPIAN_PAGES = {
    "civilwars1.txt": "56. Sulla marched on Rome.\n",
    "syrianwars_12.txt": "Section\n56\n57\n58\n59\n60\n" + SNIPPET_GAP + "[11.56] Alexander departed "
    "from life in Babylon and Seleucus became the ruler of a larger part of his dominions than any "
    "other of Alexander's successors.\n[11.57] Such are the prophecies\n",
}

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
        "Christians",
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
        "Christians",
    ),
    ("seneca:epistles", "90.14", SENECA_LETTERS, "letter90.txt", "hollow of his hand"),
    ("seneca:epistles", "101.14", SENECA_LETTERS, "full.txt", "wasting away"),
    (
        "plutarch:lives",
        "Sulla 22",
        {
            "lysander.txt": "22\n1\nLysander was a Spartan.\n",
            "sulla.txt": "the actions at Chaeroneia and Orchomenus.\n22\n1\nNow since Cinna and Carbo at Rome "
            "were treating the most eminent men with injustice and violence\n",
        },
        "sulla.txt",
        "Cinna and Carbo",
    ),
    (
        "plutarch:antony",
        "68",
        {
            "chapter66.txt": "[\n3\n]\nsuddenly the sixty ships of Cleopatra were seen hoisting their sails for "
            "flight and making off through the midst of the combatants\n",
            "chapter68.txt": "This, then, was the situation of Antony. There were not more than five thousand "
            "dead, but three hundred ships were captured, as Caesar himself has written.\n[\n2\n]\n",
        },
        "chapter68.txt",
        "three hundred ships were captured",
    ),
    ("appian:romanhistory", "Syrian Wars 56", APPIAN_PAGES, "syrianwars_12.txt", "ruler of a larger part"),
    ("appian:romanhistory", "Syrian~Wars~56", APPIAN_PAGES, "syrianwars_12.txt", "ruler of a larger part"),
    (
        "nabre",
        "note on Mark 13:3--37",
        {
            "1timothy_intro.txt": "1 Timothy\nIntroduction\n1\n2\n3\n4\n5\n6\nTHE FIRST LETTER TO TIMOTHY\n",
            "mark13.txt": "Mark\nIntroduction\n1\n2\n3\nCHAPTER 13\n" + SNIPPET_GAP + "). The response to "
            "their questions was Jesus’ eschatological discourse prior to his imminent death.\n",
        },
        "mark13.txt",
        "eschatological discourse",
    ),
]


def write_pages(tmp_path, monkeypatch, key, pages, category="ancient"):
    source_dir = tmp_path / category / key.replace(":", "_")
    source_dir.mkdir(parents=True)
    for name, text in pages.items():
        (source_dir / name).write_text(text, encoding="utf-8")
    monkeypatch.setattr(verify_citations, "SOURCES_DIR", tmp_path)


@pytest.mark.parametrize("key, passage, pages, expected, cited", REGISTERED_PAGES)
def test_the_registry_places_each_registered_passage_on_its_page(
    tmp_path, monkeypatch, key, passage, pages, expected, cited
):
    """Annals Book XV is two pages, the Lives of the Caesars are one page per
    Life, Plutarch's Life of Sulla is one page and his Life of Antony one page
    per chapter, and Seneca's letters are one page per letter. The page of
    Antony 68 does not print its chapter number, so only the hint locates it.
    Each letter numbers its sections from 1, so Letters 90 and 101 both carry a
    line reading "14.". Appian's Syrian Wars 56 sits on a Livius page that lists
    its sections 56 to 60 on lines of their own above the text, and written with
    LaTeX ties it reaches the same page and hint. Each New American Bible page
    lists its book's chapters near its top, one number to a line. The note on
    Mark 13:3--37 reads as book 13, section 3, so without its hint it lands on
    the "3" of the 1 Timothy page, which sorts first, instead of on the note on
    the Mark 13 page. Each page a case writes is one the registry downloads,
    and each citation's text sits on the page named here."""
    assert {name.removesuffix(".txt") for name in pages} <= set(verify_citations.SOURCES[key]["urls"])
    write_pages(tmp_path, monkeypatch, key, pages, category=verify_citations.SOURCES[key]["category"])
    citation = verify_citations.Citation(
        file="chapter6.tex", line_num=1, key=key, passage=passage, context=""
    )

    verify_citations.verify_citation(citation)

    assert citation.status == "LOCATED"
    assert citation.snippet.startswith(f"[{expected}]")
    assert cited in citation.snippet


HINTED_PASSAGES = [
    ("sanders:jesus", "modern", "57", "",
     "but rather made use of, and thus preserved, individual units — ",
     "57 \n\nTHE HISTORICAL FIGURE OF JESUS "),
    ("sanders:jesus", "modern", "59", "",
     "At some point these small units were written down and collected ",
     "59 \n\nTHE HISTORICAL FIGURE OF JESUS "),
    ("sanders:jesus", "modern", "120", "",
     "restoration of the people of Israel. The symbolic value of the ",
     "120 \n\nTHE BEGINNING OF JESUS’ MINISTRY "),
    ("sanders:jesus", "modern", "182", "",
     "this tradition passes with flying colours. First, the predicted event did ",
     "182 \n\n\nTHE COMING OF THE KINGDOM "),
    ("sanders:jesus", "modern", "205", "CONTENTS \n\n205 \n\n249 \n276 ",
     "Disputes over the law were part and parcel of Jewish life. In ",
     "205 \n\nTHE HISTORICAL FIGURE OF JESUS "),
    ("sanders:jesus", "modern", "215", "",
     "obvious or serious transgression. In comparison with other legal ",
     "215 \n\nTHE HISTORICAL FIGURE OF JESUS \n\n26. War 2.184—205; Philo, Embassy 159, 192-215. "),
    ("sanders:jesus", "modern", "248", "",
     "Jesus, was God’s last emissary. He thought therefore that he was in ",
     "mission, Jesus’ view of own, 232-7, 238, \n248 \n\n\nINDEX OF NAMES AND SUBJECTS "),
    ("sanders:jesus", "modern", "261", "",
     "the twelve tribes of Israel were again assembled, there would be a ",
     "261 \n\nTHE HISTORICAL FIGURE OF JESUS "),
    ("sanders:jesus", "modern", "10", "",
     "Jesus was born c. 4 BCE, near the time of the death of ", ""),
    ("sanders:jesus", "modern", "10--11", "",
     "Jesus was born c. 4 BCE, near the time of the death of ", ""),
    ("sanders:jesus", "modern", "11", "",
     "the decisive fact is that Matthew dates Jesus’ birth at about the time ", ""),
    ("sanders:jesus", "modern", "12",
     "11. Aretas’ invasion, 18.114 \n12. the death of John the Baptist, 18.116—-119 ",
     "towns of Galilee. Nazareth itself was quite a small village. It was in ",
     "12 \n\nTHE HISTORICAL FIGURE OF JESUS "),
    ("sanders:jesus", "modern", "81", "",
     "Israel would be born in Bethlehem, the city of David (2.6). In the ",
     "81 \n\nTHE HISTORICAL FIGURE OF JESUS "),
    ("sanders:jesus", "modern", "85", "",
     "clearest cases of invention are in the birth narratives. Matthew and ",
     "85 \n\nTHE HISTORICAL FIGURE OF JESUS "),
    ("sanders:jesus", "modern", "85--86", "",
     "clearest cases of invention are in the birth narratives. Matthew and ",
     "85 \n\nTHE HISTORICAL FIGURE OF JESUS "),
    ("sanders:jesus", "modern", "86", "",
     "Itis not possible for both these stories to be accurate. It is improbable ",
     "86 \n\nTWO CONTEXTS "),
    ("sanders:jesus", "modern", "88", "",
     "Egypt. Matthew cites a statement in Hosea: ‘Out of Egypt I have ",
     "88 \n\nTWO CONTEXTS "),
    ("sanders:jesus", "modern", "104", "",
     "minor village, since it is not mentioned in the Hebrew Bible, ",
     "104 \n\nTHE SETTING AND METHOD OF JESUS’ MINISTRY "),
    ("vermes:jesus", "modern", "20", "",
     "The main Gospel, as opposed to the birth stories in Matthew ",
     "10. Mark 6: 3. 11. Matt. 13: 55; Mark 6: 3 var. \n12. Mark 6: 2-3. \n"
     "13. D. Flusser, Jesus (Herder & Herder, New York, 1969), p. 20. "),
    ("vermes:jesus", "modern", "20--21", "",
     "The main Gospel, as opposed to the birth stories in Matthew ",
     "10. Mark 6: 3. 11. Matt. 13: 55; Mark 6: 3 var. \n12. Mark 6: 2-3. \n"
     "13. D. Flusser, Jesus (Herder & Herder, New York, 1969), p. 20. "),
    ("vermes:jesus", "modern", "21", "",
     "implies that his birthplace was Nazareth, the unimportant little ",
     "105. Mark 5: 24; Luke 8: 42. 106. Luke 7: 11. \n107. Mark 2: 1, 133 3: 20; 4: 13 §: 21. "),
    ("vermes:jesus", "modern", "220", "",
     "One last source must be examined, the work of Philo of Alexandria, ",
     "See above, p. 220. "),
    ("tabor:dynasty", "modern", "4",
     "1, Jesus Christ—Royal office. 2. Jesus Christ—Genealogy. 3. Jews—Kings and rulers. 4. Christianity—Origin. ",
     "twelve regional officials, one over each of the twelve tribes or districts of ", ""),
    ("tabor:dynasty", "modern", "23--26", "",
     "of names associated with the Jesus family, including a Mary, a Joseph, ",
     ". Palestinian Tosephta t. Hullin 2.22-23. A version is also found in Babylon- "),
    ("tabor:dynasty", "modern", "25", "",
     "Several pointed out that the name Mary was the most common female ",
     "work Antiquities 18,11-25. "),
    ("tabor:dynasty", "modern", "25--26", "",
     "that although the names were interesting, they were so common in this ",
     "work Antiquities 18,11-25. "),
    ("tabor:dynasty", "modern", "49", "",
     "Luke and Matthew give Jesus no human father yet they give different ",
     "Baptizer (John 1:35-49). We are subsequently told: "),
    ("tabor:dynasty", "modern", "49--52", "",
     "JESUS’ LEGAL LINEAGE AND ",
     "Baptizer (John 1:35-49). We are subsequently told: "),
    ("tabor:dynasty", "modern", "79", "IN THE BEGINNING WAS THE FAMILY 79 ",
     "records tell us that an aged man known as “Simon son of Clophas” suc- ", ""),
    ("tabor:dynasty", "modern", "162--163", "",
     "made up of an inner cabinet or Council of Twelve. From among his fol- ",
     "preaching campaign of Jesus in, 160, 162 "),
    ("tabor:dynasty", "modern", "309", "",
     "expectations of the coming of Two Messiahs current in their time—one ",
     "Pharisees, 117-20, 148, 152, 162, 197, 209, 285, \n309 "),
    ("maccoby:revolution", "modern", "132",
     "Kochba revolt of 132-135 A.D. The first of these is sometimes called the Zealot ",
     "one: that Jesus was making a bid for power as a literal, not metaphorical or \"spiritual,\" ",
     "The most obvious feature that points to the autumn as the {132} date of the "),
    ("eusebius:he", "patristic", "3.11", "11. Besides these, that Areopagite, named",
     "Chapter 11. Symeon rules the Church of Jerusalem after James.", ""),
    ("diogenes:lives", "ancient", "6.37", "",
     "On one occasion he saw a child drinking out of its hands,", ""),
    ("diogenes:lives", "ancient", "6.38", "",
     "Houseless and citiless, a piteous exile", ""),
    ("diogenes:lives", "ancient", "6.58",
     "as his pupil; and he gave him a saperda\n[58]\nand made him",
     "lecture of Anaximenes.” Being once reproached for eating in", ""),
    ("diogenes:lives", "ancient", "6.61",
     "the hieromnemones\n[61]\nleading off one of the stewards who had",
     "On one occasion he was eating his dinner in the market-place,", ""),
    ("josephus:war", "ancient", "6.300--309",
     "[\n281\n]\nAnd now the Romans, judging that it was in vain to spare what was\n[\n288\n]\n"
     "Thus were the miserable people persuaded by these deceivers, and\n"
     "such as belied God himself; while they did not attend nor give credit to\n"
     "the signs that were so evident, and did so plainly foretell their future\n"
     "desolation, but, like men infatuated, without either eyes to see or minds",
     "But, what is still more terrible, there was one Jesus, the son of Ananus,",
     "[\n310\n]"),
    ("hoelscher:chephren", "modern", "52", "",
     "Würfelform nähern, sind wesentlich schwerer, z. B. einer (a-b, I 0- ",
     "Abb. 52. Fallsteinkonstruktion am Ende des ehemaligen schrägen Eingangsstollens. "),
    ("volney:voyage", "modern", "122", "",
     "qui fut la divinité de ces deux temples. Son culte existait à Balbek dès",
     "immense[97], concentre dans nos mains l’exploitation de tout le"),
    ("alouf:baalbek", "modern", "113--114", "caused her to be beheaded in 114. ",
     "6 high, and 42 f. thick, each block having a volume of from ", "— 114—"),
]


@pytest.mark.parametrize("key, category, passage, before, cited, after", HINTED_PASSAGES)
def test_the_registry_hints_place_each_hinted_page_and_section_on_its_passage(
    tmp_path, monkeypatch, key, category, passage, before, cited, after
):
    """The downloaded Sanders text prints a page number as a folio at the foot
    of its page and again in the contents, the notes and the index, but prints
    no folio for page 248, whose number stands alone only in an index entry
    that wraps onto a line of its own. The downloaded Tabor text prints each
    page's number in its running head ("IN THE BEGINNING WAS THE FAMILY 79"),
    a form none of the section-numbering patterns matches. A page under 100,
    which only those patterns look for, is therefore either not located (79)
    or located on a verse reference or endnote where the number is followed by
    ")" or ". " (49, 23, 25), and page 4 lands on the catalog entry
    "4. Christianity—Origin." of the copyright page. Pages 162 and 309 land on
    index entries. The downloaded Maccoby text closes each page with a
    {n} marker, but the date "132-135 A.D." in another chapter comes earlier in
    the text, so a bare 132 matches the date first. McGiffert's Eusebius
    numbers the sections of each chapter from 1, so the book.chapter reference
    3.11 matches section 11 of chapter 4 ("11. Besides these, that Areopagite")
    before the heading of chapter 11. The downloaded Vermes text prints its
    page numbers in running heads, while a bare number matches its endnotes,
    which number notes in runs and cite pages as "p. 20". Yonge's
    Diogenes Laertius numbers no sections while its footnote markers [58] and
    [61] sit in other anecdotes. The Perseus text of Whiston's Jewish War
    prints a section number only at the head of each chunk, so book 6 carries
    [288] and next [310]: 6.300--309 matches no number and reads from the
    nearest marker before it, [288], 46 lines above Jesus son of Ananus. The
    downloaded Hölscher text prints no folio on page 52, so 52 lands on the
    caption of figure 52. The Volney text prints no page numbers, so 122 reads
    from the nearest footnote marker before it, [97]. The Alouf text prints
    folio 114 between the two cited pages, but the year 114 in a martyr's story
    comes earlier. Each case sets the line the cited page or section carries in
    the downloaded text among the lines a bare number or a section marker
    matches there, and the registry's hint must locate that line."""
    text = "\n".join([before, SNIPPET_GAP, cited, SNIPPET_GAP, after])
    write_pages(tmp_path, monkeypatch, key, {"full.txt": text}, category=category)
    citation = verify_citations.Citation(
        file="chapter1.tex", line_num=1, key=key, passage=passage, context=""
    )

    verify_citations.verify_citation(citation)

    assert citation.status == "LOCATED"
    assert cited in citation.snippet


@pytest.mark.parametrize("key, passage, pages, expected, cited", REGISTERED_PAGES)
def test_the_review_report_shows_each_registered_passage_from_its_page(
    tmp_path, monkeypatch, key, passage, pages, expected, cited
):
    """The DD-0001 review report pairs each claim with its source snippet from
    the same page verify_citation locates, using LOCATED (never retired FOUND)."""
    write_pages(tmp_path, monkeypatch, key, pages, category=verify_citations.SOURCES[key]["category"])
    book = tmp_path / "book"
    book.mkdir()
    chapter = book / "chapter6.tex"
    chapter.write_text(
        f"The claim rests on this passage.\\cite[{passage}]{{{key}}}\n", encoding="utf-8"
    )
    monkeypatch.setattr(verify_citations, "PROJECT_ROOT", book)

    citations = verify_citations.extract_citations(chapter)
    for c in citations:
        verify_citations.verify_citation(c, deep=True)
        c.claim_text = verify_citations.extract_claim(chapter, c.line_num)

    report = verify_citations.generate_review_report(citations, tmp_path / "citation_review.html")

    assert f"[{expected}]" in report
    assert cited in report
    assert "LOCATED" in report
    assert ">FOUND<" not in report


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


def test_normalize_ref_does_not_leak_later_semicolon_range_end_into_first_passage():
    """#255: '18.159; 19.276--277' must not attach section_end=277 to book 18 section 159."""
    ref = normalize_ref("18.159; 19.276--277")

    assert ref == {"book": 18, "section": 159}


def test_semicolon_multipassage_locates_and_presents_every_passage_across_books(
    tmp_path, monkeypatch
):
    """#255: semicolon-separated citations across multiple books locate every
    sub-passage and render all of them in both HTML and Markdown reports."""
    write_pages(
        tmp_path,
        monkeypatch,
        "example:multi",
        {
            "book18.txt": "Book XVIII\n[159]\nFirst cited passage about Agrippa.\n",
            "book19.txt": "Book XIX\n[276]\nSecond cited passage about Claudius.\n",
        },
    )
    monkeypatch.setitem(
        verify_citations.SOURCES,
        "example:multi",
        {"category": "ancient", "title": "Multi Book Work", "author": "Author", "urls": {}},
    )
    citation = verify_citations.Citation(
        file="chapter3.tex",
        line_num=533,
        key="example:multi",
        passage="18.159; 19.276--277",
        context="Agrippa and Claudius \\cite[18.159; 19.276--277]{example:multi}.",
        claim_text="Agrippa and Claudius.",
    )

    verify_citations.verify_citation(citation, deep=True)

    assert citation.status == "LOCATED"
    assert "First cited passage about Agrippa" in citation.snippet
    assert "Second cited passage about Claudius" in citation.snippet
    assert "book18.txt" in citation.snippet
    assert "book19.txt" in citation.snippet

    md_path = tmp_path / "verification_report.md"
    html_path = tmp_path / "citation_review.html"
    md_report = verify_citations.generate_report([citation], md_path)
    html_report = verify_citations.generate_review_report([citation], html_path)

    for report in (md_report, html_report):
        assert "First cited passage about Agrippa" in report
        assert "Second cited passage about Claudius" in report


def test_semicolon_multipassage_marks_not_found_when_a_later_passage_is_missing(
    tmp_path, monkeypatch
):
    """#255: a multi-passage citation whose second passage cannot be located
    must not silently report LOCATED."""
    write_pages(
        tmp_path,
        monkeypatch,
        "example:multi",
        {
            "book18.txt": "Book XVIII\n[159]\nFirst cited passage about Agrippa.\n",
            "book19.txt": "Book XIX\n[1]\nUnrelated opening section.\n",
        },
    )
    monkeypatch.setitem(
        verify_citations.SOURCES,
        "example:multi",
        {"category": "ancient", "title": "Multi Book Work", "author": "Author", "urls": {}},
    )
    citation = verify_citations.Citation(
        file="chapter3.tex",
        line_num=533,
        key="example:multi",
        passage="18.159; 19.276--277",
        context="",
    )

    verify_citations.verify_citation(citation)

    assert citation.status == "NOT_FOUND"
    assert "19.276--277" in citation.snippet
    assert "First cited passage about Agrippa" in citation.snippet


def test_full_run_scans_preface_chapters_and_epilogue_in_book_order(tmp_path, monkeypatch):
    """#258: full verify_citations runs scan preface.tex, chapter*.tex, and
    epilogue.tex in book order rather than globbing only chapter*.tex."""
    book = tmp_path / "book"
    book.mkdir()
    (book / "preface.tex").write_text("Preface claim \\cite[1]{example:book}.\n", encoding="utf-8")
    (book / "chapter1.tex").write_text("Chapter 1 claim \\cite[2]{example:book}.\n", encoding="utf-8")
    (book / "chapter2.tex").write_text("Chapter 2 claim \\cite[3]{example:book}.\n", encoding="utf-8")
    (book / "epilogue.tex").write_text("Epilogue claim \\cite[4]{example:book}.\n", encoding="utf-8")

    sources_dir = tmp_path / "sources"
    (sources_dir / "ancient" / "example_book").mkdir(parents=True)
    (sources_dir / "ancient" / "example_book" / "full.txt").write_text(
        "1. First.\n2. Second.\n3. Third.\n4. Fourth.\n", encoding="utf-8"
    )

    monkeypatch.setattr(verify_citations, "PROJECT_ROOT", book)
    monkeypatch.setattr(verify_citations, "SOURCES_DIR", sources_dir)
    monkeypatch.setattr(verify_citations, "REPORT_PATH", sources_dir / "verification_report.md")
    monkeypatch.setattr(verify_citations, "REVIEW_REPORT_PATH", sources_dir / "citation_review.html")
    monkeypatch.setitem(
        verify_citations.SOURCES,
        "example:book",
        {"category": "ancient", "title": "Example", "author": "Author", "urls": {}},
    )
    monkeypatch.setattr(verify_citations.sys, "argv", ["verify_citations.py", "--review"])

    verify_citations.main()

    html_report = (sources_dir / "citation_review.html").read_text(encoding="utf-8")
    md_report = (sources_dir / "verification_report.md").read_text(encoding="utf-8")

    for report in (html_report, md_report):
        positions = [
            report.index(name)
            for name in ("preface.tex", "chapter1.tex", "chapter2.tex", "epilogue.tex")
        ]
        assert positions == sorted(positions)


def test_only_verify_citations_generates_citation_review_html_per_dd0001():
    """#256: sources/citation_review.html has one DD-0001-compliant generator
    (scripts/verify_citations.py --review); no other script may overwrite it
    or assign the retired FOUND status."""
    scripts_dir = Path(verify_citations.__file__).resolve().parent
    assert not (scripts_dir / "review_citations.py").exists()

    writers = []
    found_assigners = []
    for path in sorted(scripts_dir.glob("*.py")):
        if path.name.startswith("test_"):
            continue
        source = path.read_text(encoding="utf-8")
        if "citation_review.html" in source:
            writers.append(path.name)
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if (
                        isinstance(target, ast.Attribute)
                        and target.attr == "status"
                        and isinstance(node.value, ast.Constant)
                        and node.value.value == "FOUND"
                    ):
                        found_assigners.append(path.name)

    assert writers == ["verify_citations.py"]
    assert found_assigners == []


def test_pliny_letters_10_52_locates_the_accession_oath_letter_in_unnumbered_latin_text():
    """Perseus renders Pliny Epistulae Book 10 without letter numbers, so
    10.52 ('chapter2.tex:394') needs a registered passage hint like 10.96/97."""
    text = (
        "C\n.\nPlinius\nTraiano\nImperatori\n"
        "Diem\n,\ndomine\n,\nquo\nservasti\nimperium\n,\ndum\nsuscipis\n.\n"
        "Praeivimus\net\ncommilitonibus\nius\niurandum\nmore\nsollemni\n.\n"
    )

    snippet = search_passage_in_text(text, "10.52", "pliny:letters", deep=True)

    assert "Praeivimus" in snippet
    assert "sollemni" in snippet


def test_excerpta_barbari_86_locates_the_magi_names_in_unnumbered_english_text():
    """Attalus's English translation of Excerpta Latina Barbari omits Frick's
    section number 86, so chapter1.tex:164 and chapter2.tex:770 need a hint."""
    text = (
        "Some earlier chronicle entry.\n"
        "Magi\n"
        "brought him gifts and worshipped him.  "
        "The names of the Magi were Bithisarea, Melichior and Gathaspa.\n"
    )

    snippet = search_passage_in_text(text, "86", "excerpta:barbari")

    assert "Bithisarea, Melichior and Gathaspa" in snippet


def test_athenaeus_1_34a_b_locates_theopompus_despite_inline_footnote_break():
    """LacusCurtius splits 'Theopompus of Chios relates' and 'that the vine was discovered'
    across footnote line 105; without a line-local hint the search landed on footnote 34."""
    text = (
        '34\n"ornaments of a feast."\n' + SNIPPET_GAP
        + "34\nAstydamas was a tragic poet.\n"
        "Theopompus of Chios relates\n105\n"
        "that the vine was discovered in Olympia; the inhabitants shut up and seal "
        "three empty cauldrons in the presence of visitors.\n"
    )

    snippet = search_passage_in_text(text, "1.34a--b", "athenaeus:deipnosophistae")

    assert "three empty cauldrons" in snippet
    assert "ornaments of a feast" not in snippet


def test_diodorus_3_66_2_locates_teos_wine_fountain_despite_footnote_break():
    """LacusCurtius splits 'a fountain of wine,' and 'of unusually sweet fragrance'
    across footnote line 16; without a line-local hint the search landed on 3.62.2."""
    text = (
        "62\n1\nIntro.\n2\nEarly composers of myths.\n" + SNIPPET_GAP
        + "66\n2\nThe Teans advance as proof that at fixed times in their\n"
        "city a fountain of wine,\n16\nof unusually sweet fragrance, flows from the earth.\n"
    )

    snippet = search_passage_in_text(text, "3.66.2", "diodorus:library")

    assert "fountain of wine" in snippet
    assert "Early composers of myths" not in snippet


def test_plutarch_lysander_28_4_locates_cissusa_spring_not_footnote_28():
    """LacusCurtius prints footnote 28 on its own line in chapter 14, shadowing
    chapter 28 section 4 (the Cissusa spring where nurses bathed Dionysus)."""
    text = (
        "14\n1\nHe would speedily capture the city.\n28\nBut since the Athenians held out.\n"
        + SNIPPET_GAP
        + "28\n4\nAt the spring called Cissusa, his nurses bathed the infant Dionysus; "
        "the water has the colour and sparkle of wine.\n"
    )

    snippet = search_passage_in_text(text, "Lysander 28.4", "plutarch:lives")

    assert "spring called Cissusa" in snippet
    assert "capture the city" not in snippet


def test_multibook_text_narrows_to_cited_book_instead_of_matching_book_one():
    """Herodotus full.txt holds Books I-IV preceded by a TOC; a 2.73 citation
    must jump to Book II (the phoenix) instead of matching 1.73 (Croesus)."""
    text = (
        "BOOK I. THE FIRST BOOK\n"
        "BOOK II. THE SECOND BOOK\n\n"
        "BOOK I. THE FIRST BOOK OF THE HISTORIES, CALLED CLIO\n"
        "73. Now for the following reasons Croesus was marching into Cappadokia.\n"
        + SNIPPET_GAP
        + "BOOK II. THE SECOND BOOK OF THE HISTORIES, CALLED EUTERPE\n"
        "73. There is also another sacred bird called the phoenix from Arabia.\n"
    )

    snippet = search_passage_in_text(text, "2.73", "herodotus:histories")

    assert "sacred bird called the phoenix" in snippet
    assert "Croesus" not in snippet


def test_three_part_reference_narrows_to_roman_chapter_before_matching_section():
    """In Irenaeus Against Heresies (Book.Chapter.Section), searching for section
    '3.' across the whole book matched Chapter I section 3 instead of Chapter XXX section 3."""
    text = (
        "Chapter I.-Christ Alone is Able to Teach.\n"
        "1. First section of chapter one.\n"
        "3. Third section of chapter one about Valentinus.\n"
        + SNIPPET_GAP
        + "Chapter XXX.-The Name of Antichrist.\n"
        "1. First section of chapter thirty.\n"
        "3. Teitan too is worthy of credit; even the sun is termed Titan.\n"
    )

    snippet = search_passage_in_text(text, "5.30.3", "irenaeus:advhaer")

    assert "even the sun is termed Titan" in snippet
    assert "Valentinus" not in snippet


def test_bare_number_search_skips_lacuscurtius_footnote_markers():
    """LacusCurtius splits inline footnotes after U+2060 (word joiner) onto bare
    number lines, which shadowed Tacitus 14.14, Suetonius Nero 53, and Plutarch
    Sertorius 26 with earlier footnotes."""
    text = (
        "7\n1\nSeneca glanced at Burrus near the sea-wall,\u2060\n14\nsome into boats.\n"
        + SNIPPET_GAP
        + "14\n1\nAn enclosure was made in the Vatican valley for his horses.\n"
    )

    snippet = search_passage_in_text(text, "14.14", "tacitus:annals")

    assert "Vatican valley" in snippet
    assert "Seneca glanced at Burrus" not in snippet


def test_single_book_chapter_section_narrows_to_bare_chapter_heading():
    """Single-book texts like suetonius:claudius (full.txt) use bare chapter
    headings ('25' followed by '1'); citing '25.4' must narrow to chapter 25
    and match section 4 ('Chrestus') instead of section 4 of chapter 1."""
    text = (
        "1\n1\nDrusus fought in Germany.\n4\nApparition of a barbarian woman.\n"
        + SNIPPET_GAP
        + "25\n1\nClaudius reorganized the military careers.\n"
        "4\nSince the Jews constantly made disturbances at the instigation of Chrestus.\n"
    )

    snippet = search_passage_in_text(text, "25.4", "suetonius:claudius")

    assert "instigation of Chrestus" in snippet
    assert "barbarian woman" not in snippet


@pytest.mark.parametrize(
    ("passage", "expected"),
    [
        ("25:1--5", "that wonderful sign"),
        ("25:3--4", "it places them on the altar of the sun"),
    ],
)
def test_clement_phoenix_ranges_find_chapter_25_instead_of_the_first_verse_number(passage, expected):
    text = (
        "Chapter 1. Salutation.\nChapter 3. Sedition.\n"
        + SNIPPET_GAP
        + "Chapter 25. The Phœnix an Emblem of Our Resurrection.\n"
        "Let us consider that wonderful sign [of the resurrection]\n"
        "it takes up that nest in which are the bones of its parent\n"
        "Egypt\n, to the city called Heliopolis.\nmen\n"
        ", it places them on the altar of the sun, and having done this,\n"
    )

    snippet = search_passage_in_text(text, passage, "clement:firstclement")

    assert expected in snippet
    assert "Salutation" not in snippet
    assert "Sedition" not in snippet


def test_clement_chapter_heading_alone_cannot_locate_the_altar_in_hints_only_mode():
    text = "Chapter 25. The Phœnix an Emblem of Our Resurrection.\nLet us consider that wonderful sign"
    assert search_passage_in_text(text, "25:1--5", "clement:firstclement", hints_only=True) == text
    assert search_passage_in_text(text, "25:3--4", "clement:firstclement", hints_only=True) == ""


def test_commentary_page_87_hint_skips_an_earlier_bare_page_number():
    """The note on Clement falls between the page heading and a later reference to Polybius."""
    text = (
        "TO THE CORINTHIANS.\n87\n"
        + SNIPPET_GAP
        + "The way was thus prepared for the\napplication of Clement. This Apo-\n"
        "stolic father however confines the\nsymbolism to the resurrection of\nman.\n"
        + SNIPPET_GAP
        + "note). Polybius (i. 87. 1, xviii. 35.\n6) has the proverb.\n"
    )

    snippet = search_passage_in_text(text, "87", "lightfoot:clement")

    assert "confines the" in snippet
    assert "TO THE CORINTHIANS" not in snippet
    assert "Polybius" not in snippet


def test_martial_5_1_to_2_finds_the_address_and_kers_note_in_book_five():
    text = (
        "1  Presents were made to women at the Matronalia on March 1.\n"
        + SNIPPET_GAP
        + "BOOK    V\n\nTHIS  to  thee,  Caesar,  whether  them  art  enjoying\n"
        "II\nthis  one  Germanicus  may,  with  unblushing  face,  read\n"
        "6  Pallas,  claimed  by  Domitian  (Germanicus)  as  his\npatroness.\n"
    )

    snippet = search_passage_in_text(text, "5.1--2", "martial:epigrams", deep=True)

    assert "Caesar" in snippet and "Domitian  (Germanicus)" in snippet
    assert "Matronalia" not in snippet


def test_martial_5_7_hint_finds_the_epigram_under_a_numeral_every_book_repeats():
    """Books 1 and 5 both use VII. The fixture keeps the scan's double spaces."""
    text = (
        "VII \n\nAn epigram of Book 1. \n"
        + SNIPPET_GAP
        + "VII \n\nAs  when  the  fire  renews  the  Assyrian  nest,  when- \n"
        "ever one  bird4  has  lived  its  ten  cycles,  so  has  new  Rome \n"
    )

    snippet = search_passage_in_text(text, "5.7", "martial:epigrams")

    assert "Assyrian  nest" in snippet
    assert "Book 1" not in snippet


@pytest.mark.parametrize(
    ("passage", "expected"),
    [
        ("7.20, 7.22", ["7.20", "7.22"]),
        ("7.20, 22", ["7.20", "7.22"]),
        ("25.4, 5", ["25.4", "25.5"]),
        ("25.4, 5--7", ["25.4", "25.5--7"]),
        ("5.30.1, 3", ["5.30.1", "5.30.3"]),
        ("5.30.1, 31.2", ["5.30.1", "5.31.2"]),
        ("5.30.1, 31.2, 4", ["5.30.1", "5.31.2", "5.31.4"]),
        ("5.30.1, 31.2--31.4, 6", ["5.30.1", "5.31.2--5.31.4", "5.31.6"]),
        ("25:1--5, 7", ["25:1--5", "25:7"]),
        ("1.100, 1,050", ["1.100", "1.1050"]),
        ("1.100, 1,050--1,060", ["1.100", "1.1050--1060"]),
        ("25:100, 1,050", ["25:100", "25:1050"]),
        ("1.34a--b, 35c", ["1.34a--b", "1.35c"]),
        ("4.12, 6.6", ["4.12", "6.6"]),
        (
            "4.10, 4.20, 4.45, 6.43, 8.5, 8.30--31",
            ["4.10", "4.20", "4.45", "6.43", "8.5", "8.30--31"],
        ),
        ("5.1.17, 5.1.49", ["5.1.17", "5.1.49"]),
        ("22, 31, 49", ["22", "31", "49"]),
        ("63--74, 175--176", ["63--74", "175--176"]),
        ("1.34a--b, 1.35c", ["1.34a--b", "1.35c"]),
        ("1,234, 1,567", ["1,234", "1,567"]),
        ("Line 1,234, Line 1,567", ["Line 1,234", "Line 1,567"]),
        ("Vision 3, Similitude 9", ["Vision 3", "Similitude 9"]),
        ("Book 1, Book 2", ["Book 1", "Book 2"]),
        ("Chapter 1, Chapter 12", ["Chapter 1", "Chapter 12"]),
        ("18.159; 19.276--277, 20.100", ["18.159", "19.276--277", "20.100"]),
        ("Matt.~6:13, note", ["Matt.~6:13, note"]),
        ("Book 1, on Timaeus 21e", ["Book 1, on Timaeus 21e"]),
        ("Book 5, Introduction 1", ["Book 5, Introduction 1"]),
        ("Book 5, Chapter 2", ["Book 5, Chapter 2"]),
        ("Book 1, Homily 3", ["Book 1, Homily 3"]),
        ("Book 2, Fragment 4", ["Book 2, Fragment 4"]),
        ("Book 1, Part 2", ["Book 1, Part 2"]),
        ("Volume 1, Book 2", ["Volume 1, Book 2"]),
        ("Vision 3, Chapter 2", ["Vision 3, Chapter 2"]),
        ("Homily 1, Section 3", ["Homily 1, Section 3"]),
        ("1,234", ["1,234"]),
        ("1,234--1,250", ["1,234--1,250"]),
        ("1,234--56", ["1,234--56"]),
        ("§1,234", ["§1,234"]),
        ("7.20, §22", ["7.20, §22"]),
    ],
)
def test_split_passages_splits_comma_lists_while_keeping_qualifiers(passage, expected):
    """Comma-separated passage lists split into individual sub-passages (carrying
    book/chapter prefixes onto shorter trailing numeric parts), while qualifiers
    ('Matt.~6:13, note', 'Book 1, on Timaeus 21e', 'Book 5, Introduction 1',
    'Book 1, Homily 3', 'Vision 3, Chapter 2') and thousands-grouped numerals
    stay intact."""
    result = verify_citations.split_passages(passage)
    assert result == expected
    for sub in result:
        assert verify_citations.split_passages(sub) == [sub]


def test_normalize_ref_does_not_leak_later_comma_range_end_into_first_passage():
    """'4.10, 8.30--31' must not attach section_end=31 to book 4 section 10."""
    ref = normalize_ref("4.10, 8.30--31")

    assert ref == {"book": 4, "section": 10}


@pytest.mark.parametrize(
    ("passage", "expected"),
    [
        ("1,234", {"section": 1234}),
        ("1,234--1,250", {"section": 1234, "section_end": 1250}),
        ("§1,234", {"section": 1234}),
        ("1,234, 1,567", {"section": 1234}),
        ("Line 1,234", {"keyword": "Line", "number": 1234}),
        ("1.1050", {"book": 1, "section": 1050}),
        ("1.1050--1060", {"book": 1, "section": 1050, "section_end": 1060}),
    ],
)
def test_normalize_ref_preserves_thousands_grouped_numerals(passage, expected):
    """Thousands commas in '1,234' or '1,234--1,250' must parse as full section
    numbers rather than splitting on the comma into section 1."""
    assert normalize_ref(passage) == expected


def test_comma_multipassage_locates_hinted_second_passage_in_refutatio(tmp_path, monkeypatch):
    """chapter4.tex cites '7.20, 7.22' in hippolytus:refutatio; splitting on
    commas lets 7.22 reach its registered hint (Greek 7.22 / ANF chapter 10,
    where Basilides quotes John 1:9) instead of dropping 7.22."""
    source_dir = tmp_path / "patristic" / "hippolytus_refutatio"
    source_dir.mkdir(parents=True)
    (source_dir / "book7.txt").write_text(
        "Chapter 20. First Basilides heading.\n"
        "20. Basilides invokes the non-existent god.\n"
        + SNIPPET_GAP
        + "Chapter 10. Origin of the World; Basilides' Account of the Sonship.\n"
        "And this, he says, is that which has been stated in the Gospels:\n"
        "He was the true light, which lights every man that comes into the world.\n"
        + SNIPPET_GAP
        + "Chapter 22. Doctrine of the Ebionaeans.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(verify_citations, "SOURCES_DIR", tmp_path)
    citation = verify_citations.Citation(
        file="chapter4.tex",
        line_num=50,
        key="hippolytus:refutatio",
        passage="7.20, 7.22",
        context="Basilides quotes John \\cite[7.20, 7.22]{hippolytus:refutatio}.",
    )

    verify_citations.verify_citation(citation)

    assert citation.status == "LOCATED"
    part_720, part_722 = citation.snippet.split("\n\n")
    assert part_720.startswith("[7.20 — book7.txt]")
    assert "non-existent god" in part_720
    assert part_722.startswith("[7.22 — book7.txt]")
    assert "which lights every man" in part_722
    assert "Ebionaeans" not in part_722


def test_comma_multipassage_locates_across_books_and_reports_missing_book(tmp_path, monkeypatch):
    """chapter4.tex cites '4.12, 6.6' in clement:stromata; verify_citation opens
    both book4.txt and book6.txt and marks NOT_FOUND when 6.6 is missing."""
    source_dir = tmp_path / "patristic" / "clement_stromata"
    source_dir.mkdir(parents=True)
    (source_dir / "book4.txt").write_text(
        "Book IV\nChapter 12\nBasilides teaches about suffering.\n",
        encoding="utf-8",
    )
    (source_dir / "book6.txt").write_text(
        "Book VI\nChapter 6\nThe preaching of Peter in Stromata six.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(verify_citations, "SOURCES_DIR", tmp_path)
    citation = verify_citations.Citation(
        file="chapter4.tex",
        line_num=49,
        key="clement:stromata",
        passage="4.12, 6.6",
        context="Clement on Basilides \\cite[4.12, 6.6]{clement:stromata}.",
        claim_text="Clement on Basilides.",
    )

    verify_citations.verify_citation(citation, deep=True)

    assert citation.status == "LOCATED"
    assert "[4.12 — book4.txt]" in citation.snippet
    assert "[6.6 — book6.txt]" in citation.snippet
    assert "Basilides teaches about suffering" in citation.snippet
    assert "preaching of Peter" in citation.snippet

    md_report = verify_citations.generate_report([citation], tmp_path / "verification_report.md")
    html_report = verify_citations.generate_review_report([citation], tmp_path / "citation_review.html")
    for report in (md_report, html_report):
        assert "Basilides teaches about suffering" in report
        assert "preaching of Peter" in report

    (source_dir / "book6.txt").write_text(
        "Book VI\nChapter 1\nOnly the opening chapter is present.\n",
        encoding="utf-8",
    )
    missing = verify_citations.Citation(
        file="chapter4.tex",
        line_num=49,
        key="clement:stromata",
        passage="4.12, 6.6",
        context="",
    )
    verify_citations.verify_citation(missing)

    assert missing.status == "NOT_FOUND"
    assert "6.6" in missing.snippet
    assert "Basilides teaches about suffering" in missing.snippet


def test_comma_named_divisions_locate_every_part_and_fail_when_one_is_missing(
    tmp_path, monkeypatch
):
    """chapter6.tex cites 'Vision 3, Similitude 9' in shepherd:hermas; both
    divisions must be located independently rather than stopping at Vision 3."""
    source_dir = tmp_path / "patristic" / "shepherd_hermas"
    source_dir.mkdir(parents=True)
    (source_dir / "full.txt").write_text(
        "Vision 3\nThe tower is built upon the waters.\n"
        + SNIPPET_GAP
        + "Similitude 9\nThe great white rock and the twelve mountains.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(verify_citations, "SOURCES_DIR", tmp_path)
    citation = verify_citations.Citation(
        file="chapter6.tex",
        line_num=498,
        key="shepherd:hermas",
        passage="Vision 3, Similitude 9",
        context="",
    )

    verify_citations.verify_citation(citation)

    assert citation.status == "LOCATED"
    assert "[Vision 3 — full.txt]" in citation.snippet
    assert "[Similitude 9 — full.txt]" in citation.snippet
    assert "tower is built upon the waters" in citation.snippet
    assert "twelve mountains" in citation.snippet

    (source_dir / "full.txt").write_text(
        "Vision 3\nThe tower is built upon the waters.\n",
        encoding="utf-8",
    )
    incomplete = verify_citations.Citation(
        file="chapter6.tex",
        line_num=498,
        key="shepherd:hermas",
        passage="Vision 3, Similitude 9",
        context="",
    )
    verify_citations.verify_citation(incomplete)

    assert incomplete.status == "NOT_FOUND"
    assert "Similitude 9" in incomplete.snippet
    assert "tower is built upon the waters" in incomplete.snippet


def test_qualified_comma_citation_stays_single_passage(tmp_path, monkeypatch):
    """'Book 5, Introduction 1' qualifies a single passage inside Book 5 and must
    not split 'Introduction 1' into a separate citation."""
    source_dir = tmp_path / "patristic" / "eusebius_he"
    source_dir.mkdir(parents=True)
    (source_dir / "book5.txt").write_text(
        "Book V\nIntroduction 1\nSoter, bishop of the church of Rome, died.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(verify_citations, "SOURCES_DIR", tmp_path)
    citation = verify_citations.Citation(
        file="chapter5.tex",
        line_num=311,
        key="eusebius:he",
        passage="Book 5, Introduction 1",
        context="",
    )

    verify_citations.verify_citation(citation)

    assert citation.status == "LOCATED"
    assert citation.snippet.startswith("[book5.txt]")
    assert "Soter, bishop" in citation.snippet


def test_shorthand_comma_citation_stays_within_the_cited_book_and_chapter(tmp_path, monkeypatch):
    """Shorthand comma lists such as '7.20, 22' and '25.4, 5' must carry forward
    the book/chapter prefix onto trailing parts so a trailing number never falls
    back to book1.txt or chapter 1."""
    write_pages(
        tmp_path,
        monkeypatch,
        "example:shorthand",
        {
            "book1.txt": "Book I\n22. Wrong book one section twenty-two.\n",
            "book7.txt": (
                "Book VII\n20. Book seven section twenty.\n"
                + SNIPPET_GAP
                + "22. Book seven section twenty-two.\n"
            ),
        },
    )
    monkeypatch.setitem(
        verify_citations.SOURCES,
        "example:shorthand",
        {"category": "ancient", "title": "Shorthand Work", "author": "Author", "urls": {}},
    )
    citation = verify_citations.Citation(
        file="chapter4.tex", line_num=50, key="example:shorthand", passage="7.20, 22", context=""
    )
    verify_citations.verify_citation(citation)

    assert citation.status == "LOCATED"
    part_20, part_22 = citation.snippet.split("\n\n")
    assert part_20.startswith("[7.20 — book7.txt]")
    assert "Book seven section twenty." in part_20
    assert part_22.startswith("[7.22 — book7.txt]")
    assert "Book seven section twenty-two." in part_22
    assert "Wrong book one" not in citation.snippet

    (tmp_path / "ancient" / "example_shorthand" / "book7.txt").write_text(
        "Book VII\n20. Book seven section twenty.\n", encoding="utf-8"
    )
    missing = verify_citations.Citation(
        file="chapter4.tex", line_num=50, key="example:shorthand", passage="7.20, 22", context=""
    )
    verify_citations.verify_citation(missing)

    assert missing.status == "NOT_FOUND"
    assert "7.22" in missing.snippet
    assert "Wrong book one" not in missing.snippet

    claudius_dir = tmp_path / "ancient" / "suetonius_claudius"
    claudius_dir.mkdir(parents=True)
    (claudius_dir / "full.txt").write_text(
        "1\n1\nDrusus fought in Germany.\n4\nWrong chapter one four.\n5\nWrong chapter one five.\n"
        + SNIPPET_GAP
        + "25\n1\nClaudius reorganized the military careers.\n"
        "4\nSince the Jews constantly made disturbances at the instigation of Chrestus.\n"
        + SNIPPET_GAP
        + "5\nHe abolished the Druid religion among the Gauls.\n",
        encoding="utf-8",
    )
    claudius = verify_citations.Citation(
        file="chapter5.tex", line_num=1, key="suetonius:claudius", passage="25.4, 5", context=""
    )
    verify_citations.verify_citation(claudius)

    assert claudius.status == "LOCATED"
    part_4, part_5 = claudius.snippet.split("\n\n")
    assert part_4.startswith("[25.4 — full.txt]")
    assert "instigation of Chrestus" in part_4
    assert part_5.startswith("[25.5 — full.txt]")
    assert "Druid religion" in part_5
    assert "Wrong chapter one" not in claudius.snippet


def test_shorthand_thousands_grouped_citation_locates_full_section_not_section_one(
    tmp_path, monkeypatch
):
    """Prefixed thousands-grouped shorthand ('1.100, 1,050') must strip thousands
    commas so verify_citation locates section 1050 instead of re-splitting
    '1.1,050' into section 1."""
    write_pages(
        tmp_path,
        monkeypatch,
        "example:thousands",
        {
            "book1.txt": (
                "Book I\n1. Wrong section one.\n"
                + SNIPPET_GAP
                + "100. Book one section one hundred.\n"
                + SNIPPET_GAP
                + "1050. Book one section one thousand fifty.\n"
            ),
        },
    )
    monkeypatch.setitem(
        verify_citations.SOURCES,
        "example:thousands",
        {"category": "ancient", "title": "Thousands Work", "author": "Author", "urls": {}},
    )
    citation = verify_citations.Citation(
        file="chapter1.tex", line_num=10, key="example:thousands", passage="1.100, 1,050", context=""
    )
    verify_citations.verify_citation(citation)

    assert citation.status == "LOCATED"
    part_100, part_1050 = citation.snippet.split("\n\n")
    assert part_100.startswith("[1.100 — book1.txt]")
    assert "section one hundred." in part_100
    assert part_1050.startswith("[1.1050 — book1.txt]")
    assert "section one thousand fifty." in part_1050
    assert "Wrong section one." not in citation.snippet

    (tmp_path / "ancient" / "example_thousands" / "book1.txt").write_text(
        "Book I\n1. Wrong section one.\n" + SNIPPET_GAP + "100. Book one section one hundred.\n",
        encoding="utf-8",
    )
    missing = verify_citations.Citation(
        file="chapter1.tex", line_num=10, key="example:thousands", passage="1.100, 1,050", context=""
    )
    verify_citations.verify_citation(missing)

    assert missing.status == "NOT_FOUND"
    assert "1.1050" in missing.snippet
    assert "Wrong section one." not in missing.snippet


def test_chapter_colon_section_markers_locate_exact_chapter_and_skip_wrong_chapter(
    tmp_path, monkeypatch
):
    """Single-file patristic texts formatted with 'Chapter:Section' headings
    (such as Lightfoot's 'Barnabas 9:7') or line-leading 'Chapter.Section'
    headings must locate exact 2-part passages while ignoring wrong chapters,
    inline or standalone scripture references like 'Isaiah 9:7', mid-sentence
    decimals like '9.7', and 3-part citations whose chapter is absent."""
    source_dir = tmp_path / "patristic" / "barnabas_epistle"
    source_dir.mkdir(parents=True)
    (source_dir / "full.txt").write_text(
        "Barnabas 1:7\nWrong opening chapter section seven.\n"
        + SNIPPET_GAP
        + "As the prophet says in Isaiah 9:7 about the throne.\n"
        + SNIPPET_GAP
        + "Isaiah 9:7\n"
        + SNIPPET_GAP
        + "A stray decimal 9.7 inside prose must not anchor the lookup.\n"
        + SNIPPET_GAP
        + "Barnabas 9:7\nAnd Abraham circumcised of his household eighteen males and three hundred.\n"
        "Barnabas 9:8\nNo man hath ever learnt from me a more genuine word.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(verify_citations, "SOURCES_DIR", tmp_path)
    citation = verify_citations.Citation(
        file="chapter6.tex", line_num=18, key="barnabas:epistle", passage="9.7--8", context=""
    )
    verify_citations.verify_citation(citation)

    assert citation.status == "LOCATED"
    assert "Barnabas 9:7" in citation.snippet
    assert "eighteen males and three hundred" in citation.snippet
    assert "Wrong opening chapter" not in citation.snippet
    assert "Isaiah 9:7" not in citation.snippet
    assert "stray decimal" not in citation.snippet

    missing = verify_citations.Citation(
        file="chapter6.tex", line_num=18, key="barnabas:epistle", passage="9.99", context=""
    )
    verify_citations.verify_citation(missing)
    assert missing.status == "NOT_FOUND"

    dotted_dir = tmp_path / "ancient" / "example_dotted"
    dotted_dir.mkdir(parents=True)
    (dotted_dir / "full.txt").write_text(
        "1.7 Wrong chapter one seven.\n"
        + SNIPPET_GAP
        + "Inline reference to Psalm 9:7 in commentary.\n"
        + SNIPPET_GAP
        + "9.7 Target line-leading dotted heading.\n",
        encoding="utf-8",
    )
    monkeypatch.setitem(
        verify_citations.SOURCES,
        "example:dotted",
        {"category": "ancient", "title": "Dotted Work", "author": "Author", "urls": {}},
    )
    dotted = verify_citations.Citation(
        file="chapter6.tex", line_num=18, key="example:dotted", passage="9.7", context=""
    )
    verify_citations.verify_citation(dotted)
    assert dotted.status == "LOCATED"
    assert "Target line-leading dotted heading." in dotted.snippet
    assert "Psalm 9:7" not in dotted.snippet

    three_part_dir = tmp_path / "patristic" / "example_threepart"
    three_part_dir.mkdir(parents=True)
    (three_part_dir / "book5.txt").write_text(
        "5:3 Wrong colon match that drops chapter thirty.\n"
        + SNIPPET_GAP
        + "5.3 Wrong dotted match that drops chapter thirty.\n",
        encoding="utf-8",
    )
    monkeypatch.setitem(
        verify_citations.SOURCES,
        "example:threepart",
        {"category": "patristic", "title": "Three Part", "author": "Author", "urls": {}},
    )
    three_part = verify_citations.Citation(
        file="chapter6.tex", line_num=18, key="example:threepart", passage="5.30.3", context=""
    )
    verify_citations.verify_citation(three_part)
    assert three_part.status == "NOT_FOUND"


@pytest.mark.parametrize(
    ("passage", "expected"),
    [
        ("25:1--5", {"chapter": 25, "section": 1, "section_end": 5}),
        ("25:3--4", {"chapter": 25, "section": 3, "section_end": 4}),
        ("6:24", {"chapter": 6, "section": 24}),
        ("11:40--42", {"chapter": 11, "section": 40, "section_end": 42}),
        ("12:11", {"chapter": 12, "section": 11}),
    ],
)
def test_normalize_ref_parses_chapter_verse_ranges_as_chapter_and_section(passage, expected):
    assert normalize_ref(passage) == expected


@pytest.mark.parametrize("passage", ["25:1--5", "25:3--4"])
def test_clement_chapter_verse_ranges_locate_chapter_25_without_hints(monkeypatch, passage):
    clement_entry = dict(verify_citations.SOURCES["clement:firstclement"])
    clement_entry.pop("passage_hints", None)
    monkeypatch.setitem(verify_citations.SOURCES, "clement:firstclement", clement_entry)

    text = (
        "Chapter 1. Salutation.\nPraise of the Corinthians.\n"
        + SNIPPET_GAP
        + "Chapter 3. Sedition.\nThe sad state of the Corinthian church.\n"
        + SNIPPET_GAP
        + "Chapter 25. The Phœnix an Emblem of Our Resurrection.\n"
        "Let us consider that wonderful sign which takes place in eastern lands.\n"
        "It places them on the altar of the sun.\n"
    )

    snippet = search_passage_in_text(text, passage, "clement:firstclement")

    assert "Chapter 25." in snippet
    assert "that wonderful sign" in snippet
    assert "Salutation" not in snippet
    assert "Sedition" not in snippet

    truncated = "Chapter 1. Salutation.\nChapter 3. Sedition.\n"
    assert search_passage_in_text(truncated, passage, "clement:firstclement") == ""


def test_chapter_verse_narrows_to_bare_bracketed_chapters_and_colon_headings(
    tmp_path, monkeypatch
):
    ezra_text = (
        "4Ezra.1\n[\n11\n] I have destroyed all nations before them.\n"
        + SNIPPET_GAP
        + "[\n40\n] and Nahum and Habakkuk, Zephaniah, Haggai, Zechariah.\n"
        + SNIPPET_GAP
        + "11\n[\n1\n] On the second night I had a dream.\n"
        + SNIPPET_GAP
        + "[\n40\n] You, the fourth that has come, have held sway with grievous oppression.\n"
        + SNIPPET_GAP
        + "12\n[\n1\n] While the lion was saying these words to the eagle.\n"
        + SNIPPET_GAP
        + "[\n11\n] The eagle is the fourth kingdom seen by your brother Daniel.\n"
    )

    ezra_11 = search_passage_in_text(ezra_text, "11:40--42", "fourezdras")
    assert "grievous oppression" in ezra_11
    assert "Habakkuk" not in ezra_11

    ezra_12 = search_passage_in_text(ezra_text, "12:11", "fourezdras")
    assert "fourth kingdom" in ezra_12
    assert "destroyed all nations" not in ezra_12

    assert search_passage_in_text(ezra_text, "99:1", "fourezdras") == ""

    barnabas_dir = tmp_path / "patristic" / "barnabas_epistle"
    barnabas_dir.mkdir(parents=True)
    (barnabas_dir / "full.txt").write_text(
        "Barnabas 1:7\nWrong opening chapter.\n"
        + SNIPPET_GAP
        + "Barnabas 9:7\nAnd Abraham circumcised eighteen males and three hundred.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(verify_citations, "SOURCES_DIR", tmp_path)
    barnabas = verify_citations.Citation(
        file="chapter6.tex", line_num=18, key="barnabas:epistle", passage="9:7--8", context=""
    )
    verify_citations.verify_citation(barnabas)
    assert barnabas.status == "LOCATED"
    assert "eighteen males and three hundred" in barnabas.snippet
    assert "Wrong opening chapter" not in barnabas.snippet

    peter_text = (
        "VI. 21 They plucked the nails.\n"
        "which 24 he did. And he brought him unto the Garden of Joseph.\n"
    )
    peter_snippet = search_passage_in_text(peter_text, "6:24", "gospelpeter")
    assert "Garden of Joseph" in peter_snippet


def test_standalone_page_number_line_beats_inline_section_reference_without_hints(monkeypatch):
    lightfoot_entry = dict(verify_citations.SOURCES["lightfoot:clement"])
    lightfoot_entry.pop("passage_hints", None)
    monkeypatch.setitem(verify_citations.SOURCES, "lightfoot:clement", lightfoot_entry)

    text = (
        "Earlier note citing Il. p. 87), apparently not classical.\n"
        + SNIPPET_GAP
        + "TO THE CORINTHIANS. \n\n87 \n\n"
        "Thus the phoenix was a symbol from the very beginning.\n"
        "This Apostolic father however confines the symbolism to man.\n"
        + SNIPPET_GAP
        + "note). Polybius (i. 87. 1, xviii. 35.\n6) has the proverb.\n"
        + SNIPPET_GAP
        + "1881, p. 87. Another trailing page reference.\n"
    )

    snippet = search_passage_in_text(text, "87", "lightfoot:clement")

    assert "TO THE CORINTHIANS." in snippet
    assert "confines the symbolism" in snippet
    assert "Il. p. 87)" not in snippet
    assert "Polybius" not in snippet

    range_text = (
        "note). Polybius (i. 87. 1, xviii. 35.\n"
        + SNIPPET_GAP
        + "88\nContinuation of the phoenix commentary on page 88.\n"
    )
    range_snippet = search_passage_in_text(range_text, "87--88", "lightfoot:clement")
    assert "page 88" in range_snippet
    assert "Polybius" not in range_snippet

    chapter_text = (
        "Chapter 5. Earlier Chapter.\n"
        "19. After speaking of some other things, Josephus proceeds.\n"
        + SNIPPET_GAP
        + "Chapter 19. Domitian commands the Descendants of David to be slain.\n"
    )
    chapter_snippet = search_passage_in_text(chapter_text, "3.19--20", "eusebius:he")
    assert "Descendants of David" in chapter_snippet
    assert "Josephus proceeds" not in chapter_snippet

    inline_only = "Preface line.\nText citing 87. Inline-only fallback target.\n"
    assert "Inline-only fallback target." in search_passage_in_text(
        inline_only, "87", "example:source"
    )


def test_suetonius_augustus_94_and_100_4_locates_birth_portents_and_ascension_oath(
    tmp_path, monkeypatch
):
    """Augustus 94 must reach the birth portents and Apollo temple conception in
    94.2-4, and Augustus 100.4 must locate the ex-praetor's post-mortem
    ascension oath rather than stopping in 100.1-2."""
    aug_dir = tmp_path / "ancient" / "suetonius_caesars"
    aug_dir.mkdir(parents=True)
    aug_text = (
        "94\n1\nHaving reached this point, it will not be out of place to add an account of the omens.\n"
        "2\nIn ancient days, a prediction was made that a citizen of that town would one day rule the world.\n"
        "3\nAccording to Julius Marathus, the senate in consternation decreed that no male child born that year should be reared.\n"
        "4\nWhen Atia had come to the solemn service of Apollo, a serpent glided up to her, and Augustus was regarded as the son of Apollo.\n"
        + SNIPPET_GAP
        + "100\n1\nHe died in the same room as his father Octavius.\n"
        "2\nHis body was carried by the senators from Nola to Bovillae.\n"
        + SNIPPET_GAP
        + "3\nHis eulogy was twice delivered before the temple of the Deified Julius.\n"
        "4\nThere was even an\nex-praetor\nwho took oath that he had seen the form of the Emperor, "
        "after he had been\np285\nreduced to ashes, on its way to heaven.\n"
    )
    (aug_dir / "augustus.txt").write_text(aug_text, encoding="utf-8")
    monkeypatch.setattr(verify_citations, "SOURCES_DIR", tmp_path)

    cit = verify_citations.Citation(
        file="chapter3.tex",
        line_num=679,
        key="suetonius:caesars",
        passage="Augustus 94; Augustus 100.4",
        context="",
    )
    verify_citations.verify_citation(cit)

    assert cit.status == "LOCATED"
    assert "senate in consternation decreed" in cit.snippet
    assert "solemn service of Apollo" in cit.snippet
    assert "who took oath" in cit.snippet
    assert "on its way to heaven" in cit.snippet

    deep_cit = verify_citations.Citation(
        file="chapter3.tex",
        line_num=679,
        key="suetonius:caesars",
        passage="Augustus 94; Augustus 100.4",
        context="",
    )
    verify_citations.verify_citation(deep_cit, deep=True)
    assert deep_cit.status == "LOCATED"
    assert "rule the world" in deep_cit.snippet
    assert "son of Apollo" in deep_cit.snippet
    assert "who took oath" in deep_cit.snippet

    unhinted_entry = dict(verify_citations.SOURCES["suetonius:caesars"])
    unhinted_entry["passage_hints"] = {}
    monkeypatch.setitem(verify_citations.SOURCES, "suetonius:caesars", unhinted_entry)
    unhinted = verify_citations.Citation(
        file="chapter3.tex",
        line_num=679,
        key="suetonius:caesars",
        passage="Augustus 100.4",
        context="",
    )
    verify_citations.verify_citation(unhinted)
    assert "who took oath" not in unhinted.snippet


def test_plato_republic_342e_345d_and_473c_d_locates_shepherd_and_philosopher_king(
    tmp_path, monkeypatch
):
    """Plato Republic 342e--345d and 473c--d must locate the Book I shepherd-ruler
    dialogue and Book V philosopher-king passage rather than Jowett's introduction
    or returning NOT_FOUND on unnumbered Gutenberg text."""
    rep_dir = tmp_path / "ancient" / "plato_republic"
    rep_dir.mkdir(parents=True)
    rep_text = (
        "INTRODUCTION AND ANALYSIS.\n"
        "For you fancy that shepherds and rulers never think of their own interest.\n"
        "In Book V philosophers are discussed as rulers.\n"
        + SNIPPET_GAP
        + "BOOK I.\n"
        "Yet surely the art of the\n"
        "shepherd is concerned only with the good of his subjects; he has only to\n"
        "provide the best for them, since the perfection of the art is already ensured.\n"
        "And that was what I was saying just now about the ruler.\n"
        "I conceived that the art of the ruler, considered as ruler, could only regard\n"
        "the good of his flock or subjects; whereas you seem to think otherwise.\n"
        + SNIPPET_GAP
        + "BOOK V.\n"
        "I said: ‘Until philosophers are kings, or the kings and princes of this\n"
        "world have the spirit and power of philosophy, cities will never have rest\n"
        "from their evils.’\n"
    )
    (rep_dir / "full.txt").write_text(rep_text, encoding="utf-8")
    monkeypatch.setattr(verify_citations, "SOURCES_DIR", tmp_path)

    cit = verify_citations.Citation(
        file="chapter3.tex",
        line_num=595,
        key="plato:republic",
        passage="342e--345d; 473c--d",
        context="",
    )
    verify_citations.verify_citation(cit)

    assert cit.status == "LOCATED"
    assert "shepherd is concerned only with the good of his subjects" in cit.snippet
    assert "about the ruler" in cit.snippet
    assert "Until philosophers are kings" in cit.snippet
    assert "INTRODUCTION AND ANALYSIS" not in cit.snippet

    deep_cit = verify_citations.Citation(
        file="chapter3.tex",
        line_num=595,
        key="plato:republic",
        passage="342e--345d; 473c--d",
        context="",
    )
    verify_citations.verify_citation(deep_cit, deep=True)
    assert deep_cit.status == "LOCATED"
    assert "shepherd is concerned only with the good of his subjects" in deep_cit.snippet
    assert "good of his flock or subjects" in deep_cit.snippet
    assert "Until philosophers are kings" in deep_cit.snippet

    unhinted_entry = dict(verify_citations.SOURCES["plato:republic"])
    unhinted_entry["passage_hints"] = {}
    monkeypatch.setitem(verify_citations.SOURCES, "plato:republic", unhinted_entry)
    unhinted = verify_citations.Citation(
        file="chapter3.tex",
        line_num=595,
        key="plato:republic",
        passage="342e--345d",
        context="",
    )
    verify_citations.verify_citation(unhinted)
    assert unhinted.status == "NOT_FOUND"
    assert "shepherd is concerned only with the good of his subjects" not in unhinted.snippet


def test_paragraph_range_pages_scope_trypho_and_ccc_and_reject_uncovered_numbers(
    tmp_path, monkeypatch
):
    """Sources with first_and_last_paragraph_by_page (justinmartyr:trypho and
    ccc) must restrict lookup to pages whose registered range overlaps the
    cited chapter or paragraph instead of scanning earlier pages alphabetically."""
    write_pages(
        tmp_path,
        monkeypatch,
        "justinmartyr:trypho",
        {
            "chapters48_54.txt": "Chapter 49.\n100. Footnote decoy in chapters 48-54.\n",
            "chapters55_68.txt": "Chapter 55. Opening of chapters 55-68.\n",
            "full.txt": "Chapter 100. Target chapter 100 text.\n",
        },
        category="patristic",
    )
    assert [
        f.name for f in find_source_files("justinmartyr:trypho", ref=normalize_ref("100"))
    ] == ["full.txt"]
    assert [
        f.name for f in find_source_files("justinmartyr:trypho", ref=normalize_ref("49.3"))
    ] == ["chapters48_54.txt"]
    assert [
        f.name for f in find_source_files("justinmartyr:trypho", ref=normalize_ref("Chapter 49"))
    ] == ["chapters48_54.txt"]
    assert [
        f.name for f in find_source_files("justinmartyr:trypho", ref=normalize_ref("54--55"))
    ] == ["chapters48_54.txt", "chapters55_68.txt"]
    assert find_source_files("justinmartyr:trypho", ref=normalize_ref("20")) == []
    assert [
        f.name for f in find_source_files("justinmartyr:trypho", ref=normalize_ref("Preface 1"))
    ] == ["chapters48_54.txt", "chapters55_68.txt", "full.txt"]
    assert [
        f.name for f in find_source_files("justinmartyr:trypho", ref=None)
    ] == ["chapters48_54.txt", "chapters55_68.txt", "full.txt"]

    trypho = verify_citations.Citation(
        file="chapter3.tex", line_num=747, key="justinmartyr:trypho", passage="100", context=""
    )
    verify_citations.verify_citation(trypho)
    assert trypho.status == "LOCATED"
    assert trypho.snippet.startswith("[full.txt]")
    assert "Target chapter 100 text." in trypho.snippet
    assert "Footnote decoy" not in trypho.snippet

    write_pages(
        tmp_path,
        monkeypatch,
        "ccc",
        {
            "judgment.txt": "679. Christ is Lord of eternal life.\n77. Footnote decoy on judgment page.\n",
            "orders.txt": "1554. Target orders paragraph.\n",
            "tradition.txt": "77. Target tradition paragraph.\n",
        },
        category="modern",
    )
    assert [f.name for f in find_source_files("ccc", ref=normalize_ref("77"))] == ["tradition.txt"]
    assert [f.name for f in find_source_files("ccc", ref=normalize_ref("1554"))] == ["orders.txt"]
    assert find_source_files("ccc", ref=normalize_ref("999")) == []

    ccc_cit = verify_citations.Citation(
        file="chapter6.tex", line_num=888, key="ccc", passage="77", context=""
    )
    verify_citations.verify_citation(ccc_cit)
    assert ccc_cit.status == "LOCATED"
    assert ccc_cit.snippet.startswith("[tradition.txt]")
    assert "Target tradition paragraph." in ccc_cit.snippet
    assert "Footnote decoy" not in ccc_cit.snippet


def test_single_unit_files_scope_chapters_letters_epistles_orations_and_homilies(
    tmp_path, monkeypatch
):
    """Single-unit-keyed files (chapterN, letterN, epN, orationN, homilyN) must
    restrict to the cited unit plus any general files so an alphabetically
    earlier unit never shadows the cited passage."""
    write_pages(
        tmp_path,
        monkeypatch,
        "plutarch:antony",
        {
            "chapter36.txt": "36.\n[2]\nWrong chapter 36 section 2.\n",
            "chapter61.txt": "61.\n[2]\nTarget chapter 61 section 2.\n",
        },
        category="ancient",
    )
    assert [
        f.name for f in find_source_files("plutarch:antony", ref=normalize_ref("61.2"))
    ] == ["chapter61.txt"]
    assert find_source_files("plutarch:antony", ref=normalize_ref("66")) == []

    antony = verify_citations.Citation(
        file="chapter2.tex", line_num=48, key="plutarch:antony", passage="61.2", context=""
    )
    verify_citations.verify_citation(antony)
    assert antony.status == "LOCATED"
    assert antony.snippet.startswith("[chapter61.txt]")
    assert "Target chapter 61 section 2." in antony.snippet
    assert "Wrong chapter 36" not in antony.snippet

    write_pages(
        tmp_path,
        monkeypatch,
        "clement:exhortation",
        {
            "chapter1.txt": "Chapter 1\n1. Wrong chapter one text.\n",
            "chapter10.txt": "Chapter 10\n1. Target chapter ten text.\n",
            "chapter12.txt": "Chapter 12\nTarget chapter twelve text.\n",
        },
        category="patristic",
    )
    assert [
        f.name for f in find_source_files("clement:exhortation", ref=normalize_ref("10.1"))
    ] == ["chapter10.txt"]
    assert [
        f.name for f in find_source_files("clement:exhortation", ref=normalize_ref("Chapter 12"))
    ] == ["chapter12.txt"]
    assert find_source_files("clement:exhortation", ref=normalize_ref("Chapter 7")) == []

    clement = verify_citations.Citation(
        file="chapter6.tex", line_num=847, key="clement:exhortation", passage="10.1", context=""
    )
    verify_citations.verify_citation(clement)
    assert clement.status == "LOCATED"
    assert clement.snippet.startswith("[chapter10.txt]")
    assert "Target chapter ten text." in clement.snippet

    seneca_entry = dict(verify_citations.SOURCES["seneca:epistles"])
    seneca_entry["passage_hints"] = {}
    monkeypatch.setitem(verify_citations.SOURCES, "seneca:epistles", seneca_entry)
    write_pages(tmp_path, monkeypatch, "seneca:epistles", SENECA_LETTERS, category="ancient")
    assert [
        f.name for f in find_source_files("seneca:epistles", ref=normalize_ref("90.14"))
    ] == ["letter90.txt", "full.txt"]
    assert [
        f.name for f in find_source_files("seneca:epistles", ref=normalize_ref("Epistle 90"))
    ] == ["letter90.txt", "full.txt"]
    assert [
        f.name for f in find_source_files("seneca:epistles", ref=normalize_ref("101.14"))
    ] == ["full.txt"]
    assert [
        f.name for f in find_source_files("seneca:epistles", ref=normalize_ref("Preface 1"))
    ] == ["full.txt", "letter90.txt"]

    seneca_90 = verify_citations.Citation(
        file="chapter1.tex", line_num=244, key="seneca:epistles", passage="90.14", context=""
    )
    verify_citations.verify_citation(seneca_90)
    assert seneca_90.status == "LOCATED"
    assert seneca_90.snippet.startswith("[letter90.txt]")
    assert "hollow of his hand" in seneca_90.snippet

    for key, category, filename, hit_passages, miss_passage in (
        ("cyprian:epistles", "patristic", "ep67.txt", ("67.4--5", "67", "Epistle 67"), "55.4"),
        ("gregorynazianzus:orations", "patristic", "oration18.txt", ("18.5", "Oration 18"), "21.5"),
        ("chrysostom:hommatt", "patristic", "homily19.txt", ("Homily 19", "19.4"), "Homily 5"),
        ("jerome:epistulae", "patristic", "letter127.txt", ("127.5", "Letter 127"), "22.5"),
    ):
        write_pages(tmp_path, monkeypatch, key, {filename: "placeholder\n"}, category=category)
        for hit in hit_passages:
            assert [f.name for f in find_source_files(key, ref=normalize_ref(hit))] == [filename]
        assert find_source_files(key, ref=normalize_ref(miss_passage)) == []


def test_chapter_split_book_files_and_keyword_book_refs_scope_to_target_file(
    tmp_path, monkeypatch
):
    """bookNchC files (strabo:geography) must narrow on both book and chapter,
    and 'Book N' keyword citations (eusebius:he) must scope to bookN.txt."""
    write_pages(
        tmp_path,
        monkeypatch,
        "strabo:geography",
        {
            "book16ch1.txt": "4. Wrong chapter 1 Assyria text.\n",
            "book16ch2.txt": "4. Target chapter 2 Syria text.\n",
            "book17ch1a.txt": "1. Alexandria part A.\n",
            "book17ch1b.txt": "6. Alexandria part B.\n",
        },
        category="ancient",
    )
    assert [
        f.name for f in find_source_files("strabo:geography", ref=normalize_ref("16.2.4"))
    ] == ["book16ch2.txt"]
    assert [
        f.name for f in find_source_files("strabo:geography", ref=normalize_ref("17.1.6"))
    ] == ["book17ch1a.txt", "book17ch1b.txt"]
    assert find_source_files("strabo:geography", ref=normalize_ref("16.3.1")) == []

    strabo = verify_citations.Citation(
        file="chapter6.tex", line_num=798, key="strabo:geography", passage="16.2.4", context=""
    )
    verify_citations.verify_citation(strabo)
    assert strabo.status == "LOCATED"
    assert strabo.snippet.startswith("[book16ch2.txt]")
    assert "Target chapter 2 Syria text." in strabo.snippet
    assert "Assyria" not in strabo.snippet

    write_pages(
        tmp_path,
        monkeypatch,
        "eusebius:he",
        {
            "book1.txt": "Book I\nIntroduction 1\nWrong book 1 introduction.\n",
            "book5.txt": "Book V\nIntroduction 1\nTarget book 5 introduction.\n",
            "full.txt": "General fallback text.\n",
        },
        category="patristic",
    )
    assert [
        f.name
        for f in find_source_files("eusebius:he", ref=normalize_ref("Book 5, Introduction 1"))
    ] == ["book5.txt", "full.txt"]
    assert [
        f.name for f in find_source_files("eusebius:he", ref=normalize_ref("5.1.3"))
    ] == ["book5.txt", "full.txt"]

    eusebius = verify_citations.Citation(
        file="chapter5.tex",
        line_num=311,
        key="eusebius:he",
        passage="Book 5, Introduction 1",
        context="",
    )
    verify_citations.verify_citation(eusebius)
    assert eusebius.status == "LOCATED"
    assert eusebius.snippet.startswith("[book5.txt]")
    assert "Target book 5 introduction." in eusebius.snippet
    assert "Wrong book 1" not in eusebius.snippet


@pytest.mark.parametrize("hints_only", [True, False])
def test_a_dictionary_entry_is_found_by_the_registry_hint_for_its_headword(monkeypatch, hints_only):
    """A locator such as "s.v.~λόγος" holds no number, so only the registry hint can find its entry."""
    monkeypatch.setitem(
        verify_citations.SOURCES,
        "example:dictionary",
        {"passage_hints": {"s.v. λόγος": [r"^\s*λόγος\.\s*$"]}},
    )
    text = "λόγιος.\nlearned, eloquent.\n\nλόγος.\na word, a saying."

    def found(passage):
        return search_passage_in_text(text, passage, "example:dictionary", hints_only=hints_only)

    assert "a word, a saying" in found("s.v.~λόγος")
    assert [found("s.v.~λόγιος"), found("")] == ["", ""]
