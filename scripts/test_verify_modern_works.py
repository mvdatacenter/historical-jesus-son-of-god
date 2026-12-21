#!/usr/bin/env python3
"""Tests for verify_modern_works.py."""

import pytest

import verify_modern_works

CHAPTER_BIB = """\
@incollection{example:chapter,
  author    = {Scholar, Ann},
  title     = {A Chapter on the {Cult} of the Highest God},
  booktitle = {One God: Pagan Monotheism
               in the Roman Empire},
  editor    = {Mitchell, Stephen and {Van Nuffelen}, Peter},
  year      = {2010},
  keywords  = {modern},
}

@book{example:modern,
  author    = {Scholar, Ann},
  title     = {Example Modern Study},
  year      = {2020},
  keywords  = {modern},
}
"""

ONE_GOD = "One God: Pagan Monotheism in the Roman Empire"


def book_citing(tmp_path, monkeypatch, key, bib):
    """A book root whose chapter1.tex cites `key` and whose references.bib is
    `bib`, with the working directory set elsewhere and `key` registered as a
    modern work."""
    book_root = tmp_path / "book"
    book_root.mkdir()
    (book_root / "chapter1.tex").write_text(
        f"Modern scholars discuss this inscription \\cite{{{key}}}.\n",
        encoding="utf-8",
    )
    (book_root / "references.bib").write_text(bib, encoding="utf-8")

    elsewhere = tmp_path / "other_cwd"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    monkeypatch.setattr(verify_modern_works, "PROJECT_ROOT", book_root)
    monkeypatch.setitem(
        verify_modern_works.SOURCES,
        key,
        {
            "category": verify_modern_works.MODERN,
            "title": "Example Modern Study",
            "author": "Ann Scholar",
            "year": "2020",
        },
    )


def test_get_manuscript_claims_resolves_tex_paths_outside_repo_root(tmp_path, monkeypatch):
    """get_manuscript_claims must resolve manuscript files via PROJECT_ROOT so
    it does not raise FileNotFoundError when invoked outside the repository root."""
    book_citing(tmp_path, monkeypatch, "example:modern", CHAPTER_BIB)

    claims = verify_modern_works.get_manuscript_claims()

    assert "example:modern" in claims
    assert len(claims["example:modern"]["citations"]) == 1
    entry = claims["example:modern"]["citations"][0]
    assert entry["file"] == "chapter1.tex"
    assert entry["line"] == 1
    assert "Modern scholars discuss this inscription" in entry["claim"]
    assert claims["example:modern"]["book"] is None


def test_get_manuscript_claims_gives_an_incollection_chapter_its_book(tmp_path, monkeypatch):
    book_citing(tmp_path, monkeypatch, "example:chapter", CHAPTER_BIB)

    claims = verify_modern_works.get_manuscript_claims()

    assert claims["example:chapter"]["book"] == {"title": ONE_GOD, "editor": "Stephen Mitchell"}


def test_bib_entries_reads_types_and_multiline_nested_braced_fields():
    entries = verify_modern_works.bib_entries(CHAPTER_BIB)

    assert set(entries) == {"example:chapter", "example:modern"}
    assert entries["example:chapter"]["type"] == "incollection"
    assert entries["example:chapter"]["title"] == "A Chapter on the {Cult} of the Highest God"
    assert entries["example:chapter"]["editor"] == "Mitchell, Stephen and {Van Nuffelen}, Peter"
    assert entries["example:modern"]["type"] == "book"
    assert entries["example:modern"]["year"] == "2020"


@pytest.mark.parametrize(
    "bib",
    [
        pytest.param("@book{example:broken,\n  title = {Open {Brace},\n}\n", id="closed-by-the-entry-brace"),
        pytest.param(
            "@book{example:broken,\n  title = {Open {Brace},\n  year = {2020},\n}\n",
            id="closed-by-the-next-field-brace",
        ),
        pytest.param("@book{example:broken,\n  title = {Open {Brace}\n", id="never-closed"),
    ],
)
def test_bib_entries_refuses_an_unbalanced_field_and_names_it(bib):
    with pytest.raises(ValueError, match="example:broken field title"):
        verify_modern_works.bib_entries(bib)


def test_bib_entries_reads_a_last_field_with_no_trailing_comma():
    entries = verify_modern_works.bib_entries("@book{example:last,\n  title = {Closed {Brace}}\n}\n")

    assert entries["example:last"]["title"] == "Closed {Brace}"


def test_containing_book_reads_booktitle_and_first_editor_of_a_chapter_only():
    book = verify_modern_works.containing_book
    chapter = verify_modern_works.bib_entries(CHAPTER_BIB)["example:chapter"]

    assert book(chapter) == {"title": ONE_GOD, "editor": "Stephen Mitchell"}
    assert book({**chapter, "editor": "van Henten, Jan Willem"})["editor"] == "Jan Willem van Henten"
    assert book({**chapter, "editor": "{Confraternity of Christian Doctrine}"})["editor"] == (
        "Confraternity of Christian Doctrine"
    )
    without_editor = {key: value for key, value in chapter.items() if key != "editor"}
    assert book(without_editor) == {"title": ONE_GOD, "editor": ""}
    assert book({**chapter, "type": "book"}) is None
    assert book({}) is None


def test_every_incollection_entry_of_references_bib_has_a_book_to_search():
    """The real bibliography parses, and each @incollection entry in it gives the
    catalogues a book title."""
    bib = (verify_modern_works.PROJECT_ROOT / "references.bib").read_text(encoding="utf-8")
    entries = verify_modern_works.bib_entries(bib)
    chapters = {key: entry for key, entry in entries.items() if entry["type"] == "incollection"}

    assert chapters
    assert [key for key, entry in chapters.items() if not verify_modern_works.containing_book(entry)] == []
    assert verify_modern_works.containing_book(entries["mitchell:hypsistos"]) == {
        "title": ONE_GOD,
        "editor": "Stephen Mitchell",
    }


def run_verify_work(monkeypatch, book, open_library_finds):
    """Run verify_work on a chapter-shaped claim with every network lookup
    replaced, and return the verification and the (lookup, title, author)
    calls made."""
    calls = []

    def catalogue(name, finds):
        def search(title, author):
            calls.append((name, title, author))
            return finds(title)
        return search

    monkeypatch.setattr(verify_modern_works, "search_google_books", catalogue("google", lambda title: None))
    monkeypatch.setattr(
        verify_modern_works,
        "search_open_library",
        catalogue(
            "openlibrary",
            lambda title: {
                "title": title, "authors": [], "publisher": [], "first_publish_year": 2010,
                "isbn": [], "description": "", "ol_url": "",
            } if title == open_library_finds else None,
        ),
    )
    monkeypatch.setattr(
        verify_modern_works, "search_claim_on_web", lambda query: calls.append(("wikipedia", query, "")) or []
    )
    monkeypatch.setattr(
        verify_modern_works,
        "fetch_wikipedia_summary",
        lambda title, author: calls.append(("wikipedia-summary", title, author)),
    )
    monkeypatch.setattr(verify_modern_works.time, "sleep", lambda seconds: None)

    claim_info = {
        "title": "A Chapter on the Cult of the Highest God",
        "author": "Ann Scholar",
        "year": 2010,
        "book": book,
        "citations": [{"file": "chapter6.tex", "line": 261, "claim": "The dedications were studied."}],
    }
    return verify_modern_works.verify_work("example:chapter", claim_info), calls


def test_verify_work_searches_the_catalogues_for_a_chapters_book(monkeypatch):
    book = {"title": ONE_GOD, "editor": "Stephen Mitchell"}

    verification, calls = run_verify_work(monkeypatch, book, open_library_finds=ONE_GOD)

    assert ("google", ONE_GOD, "Stephen Mitchell") in calls
    assert ("openlibrary", ONE_GOD, "Stephen Mitchell") in calls
    assert ("wikipedia-summary", "A Chapter on the Cult of the Highest God", "Ann Scholar") in calls
    assert verification["book"] == book
    assert verification["book_exists"] is True


def test_verify_work_searches_a_chapter_with_no_editor_by_its_author(monkeypatch):
    book = {"title": ONE_GOD, "editor": ""}

    verification, calls = run_verify_work(monkeypatch, book, open_library_finds=None)

    assert ("openlibrary", ONE_GOD, "Ann Scholar") in calls
    assert "book_exists" not in verification


def test_verify_work_searches_a_monograph_by_its_own_title(monkeypatch):
    verification, calls = run_verify_work(
        monkeypatch, None, open_library_finds="A Chapter on the Cult of the Highest God"
    )

    assert ("openlibrary", "A Chapter on the Cult of the Highest God", "Ann Scholar") in calls
    assert verification["book"] is None
    assert verification["book_exists"] is True


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload
        self.status_code = 200

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


def open_library_titles(monkeypatch, found_titles):
    """Replace requests.get with an Open Library that finds only `found_titles`,
    and return the list of titles searched."""
    searched = []

    def get(url, params=None, timeout=None):
        if url.endswith("/search.json"):
            searched.append(params["title"])
            if params["title"] in found_titles:
                return FakeResponse({"numFound": 1, "docs": [{"title": params["title"], "key": "/works/OL1W"}]})
            return FakeResponse({"numFound": 0, "docs": []})
        return FakeResponse({"description": "A volume."})

    monkeypatch.setattr(verify_modern_works.requests, "get", get)
    return searched


def test_search_open_library_retries_the_title_before_its_subtitle(monkeypatch):
    searched = open_library_titles(monkeypatch, {"One God"})

    found = verify_modern_works.search_open_library(ONE_GOD, "Stephen Mitchell")

    assert searched == [ONE_GOD, "One God"]
    assert found["title"] == "One God"
    assert found["description"] == "A volume."


def test_search_open_library_asks_once_when_the_full_title_is_found_or_has_no_subtitle(monkeypatch):
    searched = open_library_titles(monkeypatch, {ONE_GOD})
    assert verify_modern_works.search_open_library(ONE_GOD, "Stephen Mitchell")["title"] == ONE_GOD
    assert searched == [ONE_GOD]

    searched = open_library_titles(monkeypatch, set())
    assert verify_modern_works.search_open_library("Example Modern Study", "Ann Scholar") is None
    assert searched == ["Example Modern Study"]


def test_search_open_library_finds_nothing_when_neither_title_matches(monkeypatch):
    searched = open_library_titles(monkeypatch, set())

    assert verify_modern_works.search_open_library(ONE_GOD, "Stephen Mitchell") is None
    assert searched == [ONE_GOD, "One God"]


def test_generate_report_names_a_chapters_book_and_reads_checks_saved_without_one(tmp_path):
    base = {
        "author": "Ann Scholar",
        "year": 2010,
        "manuscript_claims": [],
        "verified": False,
        "evidence": [],
    }
    report = tmp_path / "report.md"

    verify_modern_works.generate_report(
        [
            {**base, "key": "example:chapter", "title": "A Chapter", "book": {"title": ONE_GOD, "editor": ""}},
            {**base, "key": "example:saved", "title": "Saved Before Books"},
        ],
        report,
    )

    text = report.read_text(encoding="utf-8")
    assert f"In *{ONE_GOD}*" in text
    assert text.count("In *") == 1
