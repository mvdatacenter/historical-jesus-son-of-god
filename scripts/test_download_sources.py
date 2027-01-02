#!/usr/bin/env python3
"""Tests for download_sources.py."""

import download_sources
from download_sources import (
    _present_markers,
    complete_perseus_book,
    download_url,
    perseus_chunk_links,
)


def test_present_markers_reads_bracket_and_bare_line_markers():
    text = """Book II
1
2
Some narrative text follows the bare markers.
[250]
More text after a bracketed marker, and an inline [261] marker too.
In the year 4004 nothing is marked.
"""

    sections = _present_markers(text)

    assert {1, 2, 250, 261} <= sections
    assert 4004 not in sections


def test_redirect_to_site_root_is_a_failed_download(tmp_path, monkeypatch):
    """classics.mit.edu redirected every http:// page URL to its homepage,
    which cached the homepage as source text for 17 files. A response whose
    final URL dropped the requested path is a dead page, not a download."""

    class FakeResponse:
        url = "https://classics.mit.edu/"
        text = "<html>homepage</html>"

        def raise_for_status(self):
            pass

    monkeypatch.setattr(
        download_sources.requests, "get", lambda *a, **k: FakeResponse()
    )
    monkeypatch.setattr(download_sources.time, "sleep", lambda seconds: None)
    dest = tmp_path / "full.txt"

    ok = download_url("http://classics.mit.edu/Plato/stateman.html", dest)

    assert ok is False
    assert not dest.exists()


def test_perseus_chunk_links_reads_only_the_requested_doc():
    doc = "Perseus%3Atext%3A1999.01.0148%3Abook%3D2"
    html = (
        '<a href="?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D2%3Asection%3D1">1</a>'
        '<a href="?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D2%3Asection%3D117">117</a>'
        '<a href="?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D1%3Asection%3D99">99</a>'
    )

    assert perseus_chunk_links(html, doc) == ("section", [1, 117])


def test_perseus_chunk_links_reads_chapter_links():
    """Perseus splits Bostock and Riley's Pliny by chapter: the book 16 page
    carries only ...book%3D16%3Achapter%3D<n> links, which the section-only
    pattern missed, saving chapters 1-10 of 95 as the whole book (#187)."""
    doc = "Perseus%3Atext%3A1999.02.0137%3Abook%3D16"
    html = (
        '<a href="?doc=Perseus%3Atext%3A1999.02.0137%3Abook%3D16%3Achapter%3D1">1</a>'
        '<a href="?doc=Perseus%3Atext%3A1999.02.0137%3Abook%3D16%3Achapter%3D76">76</a>'
        '<a href="?doc=Perseus%3Atext%3A1999.02.0137%3Abook%3D17%3Achapter%3D3">3</a>'
    )

    assert perseus_chunk_links(html, doc) == ("chapter", [1, 76])


def test_present_markers_reads_chapter_headings_not_footnote_numbers():
    """Bostock heads chapters "CHAP. I.—" or "CHAP. 3. (4.)—" and prints
    footnote numbers as bare lines; for chapters only the heading counts."""
    text = """BOOK XVI. THE NATURAL HISTORY OF THE FOREST TREES.
CHAP. I.—COUNTRIES THAT HAVE NO TREES.
food and the various aliments
8
CHAP. 3. (4.)—THE ACORN OAK. THE CIVIC CROWN.
It is with the leaves of this class of trees
CHAP. XIV.—A ROMAN NUMERAL HEADING.
"""

    assert _present_markers(text, "chapter") == {1, 3, 14}


def _complete_with_fake_chunks(monkeypatch, url, html, page_text, chunks):
    """Run complete_perseus_book with each chunk URL answered by the text in
    chunks whose key ends that URL; return the book and the URLs fetched."""
    fetched_urls = []

    class FakeResponse:
        def __init__(self, chunk_url):
            self.text = chunk_url

        def raise_for_status(self):
            pass

    def fake_get(chunk_url, headers=None, timeout=None):
        fetched_urls.append(chunk_url)
        return FakeResponse(chunk_url)

    def fake_clean(html_content, url=""):
        for suffix, chunk_text in chunks.items():
            if html_content.endswith(suffix):
                return chunk_text
        raise AssertionError(f"unexpected chunk fetch: {html_content}")

    monkeypatch.setattr(download_sources.requests, "get", fake_get)
    monkeypatch.setattr(download_sources.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(download_sources, "clean_html_to_text", fake_clean)

    text = complete_perseus_book(url, html, page_text)
    return text, fetched_urls


def test_complete_perseus_book_builds_the_book_from_its_chunks(monkeypatch):
    """The nav offers sections 1, 2 and 117; sections 1 and 2 share a chunk.
    The book is built from chunk fetches alone — the book page's own
    rendering (first chunk or full text, either way sparsely marked) is
    discarded, and a chunk is fetched only for sections no fetched chunk
    already marked."""
    url = "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D2"
    html = (
        '<a href="?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D2%3Asection%3D1">1</a>'
        '<a href="?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D2%3Asection%3D2">2</a>'
        '<a href="?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D2%3Asection%3D117">117</a>'
    )
    page_text = "Book II\nFull page text without section markers.\n"

    chunks = {
        "%3Asection%3D1": "[1]\nArchelaus chunk.\n[2]\nStill the Archelaus chunk.\n",
        "%3Asection%3D117": "[117]\nJudas the Galilean chunk.\n",
    }

    text, fetched_urls = _complete_with_fake_chunks(
        monkeypatch, url, html, page_text, chunks
    )

    assert fetched_urls == [
        "https://www.perseus.tufts.edu/hopper/text?"
        "doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D2%3Asection%3D1",
        "https://www.perseus.tufts.edu/hopper/text?"
        "doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D2%3Asection%3D117",
    ]
    assert "Full page text without section markers." not in text
    assert "Archelaus chunk." in text
    assert "Judas the Galilean chunk." in text


def test_complete_perseus_book_follows_chapter_links(monkeypatch):
    """A chapter-split book is built from its chapter chunks, fetched by
    chapter URL; footnote numbers in one chunk do not mark later chapters
    as covered, so chapter 76 is still fetched (#187)."""
    doc = "Perseus%3Atext%3A1999.02.0137%3Abook%3D16"
    url = f"https://www.perseus.tufts.edu/hopper/text?doc={doc}"
    html = "".join(
        f'<a href="?doc={doc}%3Achapter%3D{n}">{n}</a>' for n in (1, 2, 76)
    )
    page_text = "BOOK XVI.\nCHAP. I.—COUNTRIES THAT HAVE NO TREES.\n"

    chunks = {
        "%3Achapter%3D1": "CHAP. I.—COUNTRIES THAT HAVE NO TREES.\nfood\n2\n76\n",
        "%3Achapter%3D2": "CHAP. 2.—WONDERS CONNECTED WITH TREES.\nforests\n",
        "%3Achapter%3D76": "CHAP. 76.—THE SIZE OF TREES.\nthe fir\n",
    }

    text, fetched_urls = _complete_with_fake_chunks(
        monkeypatch, url, html, page_text, chunks
    )

    assert fetched_urls == [f"{url}%3Achapter%3D{n}" for n in (1, 2, 76)]
    assert "the fir" in text


def test_user_agent_identifies_the_project_without_spoofing_a_browser():
    """Perseus's Varnish rejects spoofed Chrome/ User-Agent strings with
    '403 Outdated browser' while serving 200 OK to an honest client identifier."""
    ua = download_sources.HEADERS["User-Agent"]

    assert "Chrome/" not in ua
    assert "Mozilla/" not in ua
    assert "historical-jesus-son-of-god" in ua


def test_main_returns_nonzero_when_single_key_download_fails(monkeypatch):
    monkeypatch.setattr(
        download_sources, "download_source", lambda key, info, dry_run=False: (0, 1)
    )
    monkeypatch.setattr(
        download_sources.sys, "argv", ["download_sources.py", "--key", "pliny:letters"]
    )

    assert download_sources.main() == 1


def test_main_returns_zero_when_single_key_download_succeeds(monkeypatch):
    monkeypatch.setattr(
        download_sources, "download_source", lambda key, info, dry_run=False: (1, 1)
    )
    monkeypatch.setattr(
        download_sources.sys, "argv", ["download_sources.py", "--key", "pliny:letters"]
    )

    assert download_sources.main() == 0


def test_main_returns_nonzero_when_category_run_has_a_failed_download(monkeypatch):
    fake_sources = {"pliny:letters": {"category": "ancient", "title": "Letters", "urls": {"book10": "https://example.invalid"}}}
    monkeypatch.setattr(
        download_sources,
        "get_sources_by_category",
        lambda category: fake_sources if category == download_sources.ANCIENT else {},
    )
    monkeypatch.setattr(
        download_sources, "download_source", lambda key, info, dry_run=False: (0, 1)
    )
    monkeypatch.setattr(download_sources.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(
        download_sources.sys, "argv", ["download_sources.py", "--category", "ancient"]
    )

    assert download_sources.main() == 1


def test_main_returns_zero_on_dry_run_even_without_downloads(monkeypatch):
    monkeypatch.setattr(
        download_sources, "download_source", lambda key, info, dry_run=False: (1, 1)
    )
    monkeypatch.setattr(
        download_sources.sys,
        "argv",
        ["download_sources.py", "--key", "pliny:letters", "--dry-run"],
    )

    assert download_sources.main() == 0


def test_txt_url_returning_html_is_cleaned_not_saved_raw(tmp_path, monkeypatch):
    """Archive.org /stream/..._djvu.txt URLs end in .txt but serve an HTML page
    wrapped in CSS; download_url must strip HTML when Content-Type is text/html."""

    class FakeResponse:
        url = "https://archive.org/stream/example/example_djvu.txt"
        headers = {"Content-Type": "text/html; charset=UTF-8"}
        text = (
            "<!DOCTYPE html><html><head><style>.media-subnav-1 { color: red; }</style></head>"
            "<body><pre>" + ("Apollonius of Tyana healed the boy. " * 10) + "</pre></body></html>"
        )

        def raise_for_status(self):
            pass

    monkeypatch.setattr(download_sources.requests, "get", lambda *a, **k: FakeResponse())
    dest = tmp_path / "full.txt"

    ok = download_url("https://archive.org/stream/example/example_djvu.txt", dest)

    assert ok is True
    saved = dest.read_text(encoding="utf-8")
    assert ".media-subnav-1" not in saved
    assert "Apollonius of Tyana healed the boy." in saved


def _philo_page(heading):
    """A page in the form earlyjewishwritings.com serves: the work's title on its own line, then its text."""
    return f"<html><body><p>{heading}</p><p>{'(215) the text of the work. ' * 20}</p></body></html>"


def _serve(monkeypatch, html):
    """Answer every request with html and count the requests."""
    asked = []

    class Page:
        text = html

        def __init__(self, url):
            self.url = url

        def raise_for_status(self):
            pass

    monkeypatch.setattr(download_sources.requests, "get", lambda url, **k: asked.append(url) or Page(url))
    monkeypatch.setattr(download_sources.time, "sleep", lambda seconds: None)
    return asked


LAWS_I = {
    "category": download_sources.ANCIENT,
    "urls": {"book1": "https://www.earlyjewishwritings.com/text/philo/book27.html"},
    "headings": {"book1": "THE SPECIAL LAWS, I"},
}


def test_a_file_saved_from_another_works_page_is_fetched_again(tmp_path, monkeypatch):
    """Correcting an address left the old page in place, because the file kept its name and was skipped.
    Book II's title begins with Book I's, so the whole line is compared."""
    monkeypatch.setattr(download_sources, "SOURCES_DIR", tmp_path)
    saved = tmp_path / "ancient" / "philo_specleg" / "book1.txt"
    saved.parent.mkdir(parents=True)
    saved.write_text("THE SPECIAL LAWS, II*\n" + "(81) text of the second book. " * 20)
    asked = _serve(monkeypatch, _philo_page("THE SPECIAL LAWS, I*"))

    assert download_sources.download_source("philo:specleg", LAWS_I, dry_run=True) == (1, 1)
    assert "THE SPECIAL LAWS, II*" in saved.read_text() and asked == []

    assert download_sources.download_source("philo:specleg", LAWS_I) == (1, 1)
    assert "THE SPECIAL LAWS, I*" in saved.read_text().splitlines()

    assert download_sources.download_source("philo:specleg", LAWS_I) == (1, 1)
    assert len(asked) == 1, "a file with the right heading is kept"


def test_a_page_without_the_works_heading_is_a_failed_download(tmp_path, monkeypatch):
    """A wrong address, or a site that renumbers its pages, serves another work with a 200."""
    monkeypatch.setattr(download_sources, "SOURCES_DIR", tmp_path)
    asked = _serve(monkeypatch, _philo_page("ON THE VIRTUES*"))

    assert download_sources.download_source("philo:specleg", LAWS_I) == (0, 1)
    assert not (tmp_path / "ancient" / "philo_specleg" / "book1.txt").exists()
    assert len(asked) == 1, "asking again for the wrong page cannot help"


def test_clean_sefaria_json_to_text_extracts_headings_english_and_hebrew():
    """Sefaria /api/texts/ payloads wrap English and Hebrew text with inline
    HTML tags inside JSON; the cleaner strips tags without adding stray spaces
    before punctuation, flattens lists, preserves Hebrew-only payloads, and
    raises SefariaPayloadError on API errors, empty bodies, or invalid JSON."""
    payload = (
        '{"ref": "Mishnah Bekhorot 8:7", "heRef": "משנה בכורות ח׳:ז׳", '
        '"text": "The <b>five <i>sela</i></b> coins, calculated<br><b>using a Tyrian maneh.</b>'
        '<p>Second clause.</p><div>Third clause.</div>", '
        '"he": ["חָמֵשׁ סְלָעִים שֶׁל בֵּן — בְּמָנֶה צוֹרִי."], '
        '"versions": [{"status": "locked"}]}'
    )
    cleaned = download_sources.clean_sefaria_json_to_text(payload)
    assert cleaned.splitlines()[0] == "Mishnah Bekhorot 8:7"
    assert "משנה בכורות ח׳:ז׳" in cleaned
    assert "The five sela coins, calculated using a Tyrian maneh. Second clause. Third clause." in cleaned
    assert "בְּמָנֶה צוֹרִי" in cleaned
    assert '"versions"' not in cleaned
    assert "<b>" not in cleaned

    hebrew_only = (
        '{"ref": "Tosefta Sanhedrin 9:3", "heRef": "תוספתא סנהדרין ט׳:ג׳", '
        '"text": "", "he": "לא היו קוברין אותו בקברי אבותיו אלא בקברי ב\\"ד"}'
    )
    cleaned_he = download_sources.clean_sefaria_json_to_text(hebrew_only)
    assert "Tosefta Sanhedrin 9:3" in cleaned_he
    assert "בקברי אבותיו" in cleaned_he

    for raw, expected_msg, expected_retryable in (
        (
            '{"ref": "Mishnah Bekhorot 8:7", "heRef": "משנה בכורות ח׳:ז׳", "text": "", "he": []}',
            "no English",
            False,
        ),
        ('{"error": "Could not find text"}', "Could not find text", False),
        ('["unexpected list"]', "expected a Sefaria JSON object", False),
        ("not json", "not valid Sefaria JSON", True),
    ):
        try:
            download_sources.clean_sefaria_json_to_text(raw)
        except download_sources.SefariaPayloadError as exc:
            assert expected_msg in str(exc)
            assert exc.retryable is expected_retryable
        else:
            raise AssertionError(f"expected SefariaPayloadError for {raw!r}")


def test_download_url_cleans_sefaria_json_and_rejects_error_or_html_payload(
    tmp_path, monkeypatch, capsys
):
    """download_url routes Sefaria /api/texts/ URLs through the JSON cleaner
    regardless of Content-Type, fails immediately with the API error on
    deterministic error payloads, retries boundedly on non-JSON HTML shells,
    and leaves non-Sefaria hosts on the HTML path."""

    class FakeSefariaOk:
        url = "https://www.sefaria.org/api/texts/Tosefta_Ketubot.12.14?context=0"
        headers = {"Content-Type": "text/plain; charset=utf-8"}
        text = (
            '{"ref": "Tosefta Ketubot 12:14", "heRef": "תוספתא כתובות י״ב:י״ד", '
            '"text": "Money that the Torah speaks about in any place is <b>Tyrian money</b>; '
            'Tyrian money is Yerushalmi money.", '
            '"he": "כסף שדברה בו תורה בכ\\"מ זה כסף צורי איזה כסף צורי זה כסף ירושלמי.", '
            '"isComplex": false}'
        )

        def raise_for_status(self):
            pass

    monkeypatch.setattr(download_sources.requests, "get", lambda *a, **k: FakeSefariaOk())
    dest = tmp_path / "ketubot.txt"
    assert download_url(FakeSefariaOk.url, dest) is True
    saved = dest.read_text(encoding="utf-8")
    assert "Tyrian money; Tyrian money is Yerushalmi money." in saved
    assert "זה כסף צורי" in saved
    assert '"isComplex"' not in saved

    class FakeSefariaError:
        url = "https://www.sefaria.org/api/texts/Invalid.1.1?context=0"
        headers = {"Content-Type": "application/json; charset=utf-8"}
        text = '{"error": "Could not find text"}'

        def raise_for_status(self):
            pass

    error_calls = 0

    def fake_get_error(*a, **k):
        nonlocal error_calls
        error_calls += 1
        return FakeSefariaError()

    monkeypatch.setattr(download_sources.requests, "get", fake_get_error)
    monkeypatch.setattr(download_sources.time, "sleep", lambda seconds: None)
    capsys.readouterr()
    err_dest = tmp_path / "invalid.txt"
    assert download_url(FakeSefariaError.url, err_dest) is False
    assert not err_dest.exists()
    assert error_calls == 1, "deterministic Sefaria API errors must not retry"
    err_out = capsys.readouterr().out
    assert "Could not find text" in err_out
    assert "source_registry.py" in err_out

    class FakeSefariaHtmlShell:
        url = "https://www.sefaria.org/api/texts/Mishnah_Bekhorot.8.7?context=0"
        headers = {"Content-Type": "text/html; charset=utf-8"}
        text = (
            "<!DOCTYPE html><html><head><title>Sefaria</title></head>"
            "<body><div id='app'>" + ("Loading Sefaria client application. " * 10) + "</div></body></html>"
        )

        def raise_for_status(self):
            pass

    html_calls = 0

    def fake_get_html(*a, **k):
        nonlocal html_calls
        html_calls += 1
        return FakeSefariaHtmlShell()

    monkeypatch.setattr(download_sources.requests, "get", fake_get_html)
    capsys.readouterr()
    html_dest = tmp_path / "shell.txt"
    assert download_url(FakeSefariaHtmlShell.url, html_dest) is False
    assert not html_dest.exists()
    assert html_calls == download_sources.MAX_RETRIES
    html_out = capsys.readouterr().out
    assert "not valid Sefaria JSON" in html_out
    assert "source_registry.py" in html_out

    class FakeNonSefariaHost:
        url = "https://example.org/mirror/sefaria.org/api/texts/page.html"
        headers = {"Content-Type": "text/html; charset=utf-8"}
        text = "<html><body><p>" + ("Ordinary Greek inscription commentary text. " * 4) + "</p></body></html>"

        def raise_for_status(self):
            pass

    monkeypatch.setattr(download_sources.requests, "get", lambda *a, **k: FakeNonSefariaHost())
    non_sefaria_dest = tmp_path / "mirror.txt"
    assert download_url(FakeNonSefariaHost.url, non_sefaria_dest) is True
    assert "Ordinary Greek inscription commentary text." in non_sefaria_dest.read_text(encoding="utf-8")
