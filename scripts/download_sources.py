#!/usr/bin/env python3
"""
download_sources.py — Download public domain source texts for citation verification.

Downloads ancient and patristic texts from public domain web sources,
strips HTML to plain text, and saves to sources/{category}/{bib_key}/.

Usage:
    uv run python scripts/download_sources.py                    # Download all
    uv run python scripts/download_sources.py --category ancient  # Ancient only
    uv run python scripts/download_sources.py --key josephus:war  # Single source
    uv run python scripts/download_sources.py --dry-run           # Show what would download
"""

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    print("Missing dependencies. Run: uv sync")
    sys.exit(1)

try:
    import pymupdf  # PDF text extraction (optional)
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False

# Add scripts dir to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from source_registry import (
    SOURCES,
    ANCIENT,
    PATRISTIC,
    MODERN,
    get_sources_by_category,
    get_downloadable_sources,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCES_DIR = PROJECT_ROOT / "sources"
REQUEST_DELAY = 3  # Seconds between requests (polite crawling)
MAX_RETRIES = 3    # Number of retry attempts per URL
REQUEST_TIMEOUT = 60  # Seconds

# Honest client identifier; Perseus's Varnish rejects spoofed Chrome/ strings
# with "403 Outdated browser" while serving 200 OK to non-browser clients.
HEADERS = {
    "User-Agent": (
        "historical-jesus-son-of-god-citation-verifier/1.0 "
        "(+https://github.com/mvdatacenter/historical-jesus-son-of-god)"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

# Minimum acceptable file size (chars) — below this, treat as stub/redirect
MIN_TEXT_SIZE = {
    "newadvent.org": 500,       # New Advent pages should be substantial
    "perseus.tufts.edu": 500,   # Perseus pages should have actual text
    "gutenberg.org": 1000,      # Gutenberg pages should be very substantial
    "earlychristianwritings.com": 500,  # ECW pages should have actual text
    "default": 100,
}


def clean_html_to_text(html_content, url=""):
    """Extract readable text from HTML, removing navigation, scripts, etc."""
    soup = BeautifulSoup(html_content, "html.parser")

    # Remove script, style, nav elements
    for tag in soup(["script", "style", "nav", "header", "footer", "aside"]):
        tag.decompose()

    # For Perseus, find the main text div
    if "perseus.tufts.edu" in url:
        text_div = soup.find("div", class_="text_container")
        if not text_div:
            text_div = soup.find("div", id="text_container")
        if text_div:
            soup = text_div

    # For New Advent, find the main content
    elif "newadvent.org" in url:
        # New Advent uses various structures. Try multiple selectors:
        content = None
        # Try <div class="entry-content"> (newer pages)
        content = soup.find("div", class_="entry-content")
        if not content:
            # Try the body element directly — strip nav/sidebar
            body = soup.find("body")
            if body:
                # Remove navigation, sidebar, footer elements
                for tag in body(["nav", "header", "footer", "aside",
                                 "script", "style"]):
                    tag.decompose()
                # Remove common nav/menu divs
                for div in body.find_all("div", class_=re.compile(
                        r"nav|menu|sidebar|footer|header", re.I)):
                    div.decompose()
                content = body
        if content:
            soup = content

    # For LacusCurtius, find the text body
    elif "penelope.uchicago.edu" in url:
        content = soup.find("div", class_="text")
        if not content:
            content = soup.find("td", class_="text")
        if content:
            soup = content

    # For Early Jewish Writings — full text is in the body, not a specific div
    elif "earlyjewishwritings.com" in url:
        body = soup.find("body")
        if body:
            for tag in body(["nav", "header", "footer", "script", "style"]):
                tag.decompose()
            soup = body

    # For Early Christian Writings — text is in div#infolayer or body
    elif "earlychristianwritings.com" in url:
        content = soup.find("div", id="infolayer")
        if not content:
            body = soup.find("body")
            if body:
                for tag in body(["nav", "header", "footer", "script", "style"]):
                    tag.decompose()
                content = body
        if content:
            soup = content

    # For tertullian.org — text is in body, strip navigation
    elif "tertullian.org" in url:
        # tertullian.org sometimes has malformed tags (e.g. </style without >)
        # which causes html.parser to fail. Re-parse if body not found.
        body = soup.find("body")
        if not body:
            import re as _re
            fixed_html = _re.sub(r'</style(?!\s*>)', '</style>', html_content, flags=_re.I)
            soup = BeautifulSoup(fixed_html, "html.parser")
            body = soup.find("body")
        if body:
            for tag in body(["nav", "header", "footer", "script", "style"]):
                tag.decompose()
            soup = body

    # For Project Gutenberg — text is in body, strip nav
    elif "gutenberg.org" in url:
        body = soup.find("body")
        if body:
            for tag in body(["nav", "header", "footer", "script", "style"]):
                tag.decompose()
            soup = body

    # For Attalus.org — text is in body
    elif "attalus.org" in url:
        body = soup.find("body")
        if body:
            for tag in body(["nav", "header", "footer", "script", "style"]):
                tag.decompose()
            soup = body

    # For Wikisource — main content in div.mw-parser-output
    elif "wikisource.org" in url:
        content = soup.find("div", class_="mw-parser-output")
        if not content:
            body = soup.find("body")
            if body:
                for tag in body(["nav", "header", "footer", "script", "style"]):
                    tag.decompose()
                content = body
        if content:
            # Remove edit links, navigation boxes, etc.
            for tag in content.find_all("span", class_="mw-editsection"):
                tag.decompose()
            for tag in content.find_all("div", class_=re.compile(r"nav|catlinks|mw-jump")):
                tag.decompose()
            soup = content

    # Get text and clean up
    text = soup.get_text(separator="\n")

    # Clean up whitespace
    lines = []
    for line in text.split("\n"):
        line = line.strip()
        if line:
            lines.append(line)

    text = "\n".join(lines)

    # Remove excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


class SefariaPayloadError(ValueError):
    """Raised when a Sefaria /api/texts/ response cannot be cleaned to plain text."""

    def __init__(self, message, *, retryable=False):
        super().__init__(message)
        self.retryable = retryable


def _flatten_sefaria_segments(value):
    """Yield stripped plain-text strings from a Sefaria text or he field."""
    if isinstance(value, str):
        soup = BeautifulSoup(value, "html.parser")
        for tag in soup.find_all("br"):
            tag.replace_with(" ")
        for tag in soup.find_all(["p", "div"]):
            tag.insert_before(" ")
            tag.insert_after(" ")
        cleaned = re.sub(r"\s+", " ", soup.get_text()).strip()
        if cleaned:
            yield cleaned
    elif isinstance(value, list):
        for item in value:
            yield from _flatten_sefaria_segments(item)


def clean_sefaria_json_to_text(raw_json):
    """Extract reference headings, English text, and Hebrew text from a Sefaria
    /api/texts/ JSON payload as readable plain text.

    Raises SefariaPayloadError when the payload is not valid JSON (retryable),
    is not a JSON object, carries a Sefaria API error, or has no text/he content.
    """
    try:
        data = json.loads(raw_json)
    except ValueError as exc:
        raise SefariaPayloadError(
            f"response is not valid Sefaria JSON ({exc})", retryable=True
        ) from exc
    if not isinstance(data, dict):
        raise SefariaPayloadError(
            f"expected a Sefaria JSON object, got {type(data).__name__}",
            retryable=False,
        )
    if data.get("error"):
        raise SefariaPayloadError(
            f"Sefaria API error: {data['error']}", retryable=False
        )
    body = list(_flatten_sefaria_segments(data.get("text")))
    body.extend(_flatten_sefaria_segments(data.get("he")))
    if not body:
        raise SefariaPayloadError(
            "Sefaria API returned no English ('text') or Hebrew ('he') passages",
            retryable=False,
        )
    parts = []
    for key in ("ref", "heRef"):
        heading = data.get(key)
        if isinstance(heading, str) and heading.strip():
            parts.append(heading.strip())
    parts.extend(body)
    return "\n\n".join(parts).strip()


def _is_sefaria_texts_api_url(url):
    """Return True when url points to Sefaria's /api/texts/ JSON endpoint."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    return host in ("sefaria.org", "www.sefaria.org") and parsed.path.startswith("/api/texts/")


def _get_min_size(url):
    """Get the minimum acceptable text size for a given URL's domain."""
    for domain, size in MIN_TEXT_SIZE.items():
        if domain in url:
            return size
    return MIN_TEXT_SIZE["default"]


# Section markers as they appear in extracted Perseus text: "[261]" bracket
# style or a bare number on its own line. Numbers above this bound are years,
# Stephanus pages, or other numerals, not section markers.
MAX_SECTION_MARKER = 2000


ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def _roman_to_int(numeral):
    values = [ROMAN_VALUES[c] for c in numeral]
    return sum(
        -value if value < following else value
        for value, following in zip(values, values[1:] + [0])
    )


def _present_markers(text, kind="section"):
    """Return the set of section or chapter numbers whose markers appear in text.

    Chapter-split Perseus texts (Bostock and Riley's Pliny) head each chapter
    "CHAP. 76.—" or "CHAP. I.—" and print footnote numbers as bare lines, so
    for chapters only the heading counts as a marker.
    """
    if kind == "chapter":
        return {
            int(n) if n.isdigit() else _roman_to_int(n)
            for n in re.findall(r"^\s*CHAP\.\s*(\d+|[IVXLC]+)\.", text, re.MULTILINE)
        }
    sections = set()
    for match in re.finditer(r"\[\s*(\d+)\s*\]", text):
        number = int(match.group(1))
        if number <= MAX_SECTION_MARKER:
            sections.add(number)
    for match in re.finditer(r"^\s*(\d+)\s*$", text, re.MULTILINE):
        number = int(match.group(1))
        if number <= MAX_SECTION_MARKER:
            sections.add(number)
    return sections


def perseus_chunk_links(html, doc):
    """Return (kind, numbers) for the section or chapter links the page's
    navigation offers for this doc. Perseus splits Josephus's War by section
    and Bostock and Riley's Pliny by chapter; section links win when a page
    carries both. Returns (None, []) when it carries neither."""
    for kind in ("section", "chapter"):
        pattern = rf"href=\"\?doc={re.escape(doc)}%3A{kind}%3D(\d+)\""
        numbers = sorted({int(s) for s in re.findall(pattern, html)})
        if numbers:
            return kind, numbers
    return None, []


def complete_perseus_book(url, html, text):
    """Build a chunked Perseus book from its section or chapter chunks.

    Perseus renders only the first chunk of a large book at its book URL
    (War book 2 came back as chapters 1–4 of 22), and a book it renders in
    full carries a section marker only where a chunk happens to start, so
    most cited sections have no marker to locate. The page's navigation
    lists a link per section (or, for chapter-split texts, per chapter) of
    the requested book; each link renders the whole chunk containing it,
    with the chunk's markers. Walk those links in order, skipping numbers
    whose markers fetched chunks already carry, and build the book from the
    chunks alone. Raises
    requests.RequestException on a failed chunk fetch so the caller's
    retry loop sees the failure instead of caching a partial book.
    """
    doc_match = re.search(r"doc=([^&]+)", url)
    if not doc_match:
        return text
    doc = doc_match.group(1)
    kind, numbers = perseus_chunk_links(html, doc)
    if not numbers:
        return text

    covered = set()
    pieces = []
    fetches = 0
    for number in numbers:
        if number in covered:
            continue
        chunk_url = (
            f"https://www.perseus.tufts.edu/hopper/text?doc={doc}"
            f"%3A{kind}%3D{number}"
        )
        # Perseus returns intermittent 503s; retry the chunk itself so one
        # transient failure does not restart the whole book.
        for attempt in range(1, MAX_RETRIES + 1):
            time.sleep(REQUEST_DELAY * attempt)
            try:
                resp = requests.get(
                    chunk_url, headers=HEADERS, timeout=REQUEST_TIMEOUT
                )
                resp.raise_for_status()
                break
            except requests.RequestException:
                if attempt == MAX_RETRIES:
                    raise
        chunk_text = clean_html_to_text(resp.text, chunk_url)
        fetches += 1
        new_numbers = _present_markers(chunk_text, kind) - covered
        if not new_numbers and pieces:
            continue
        covered |= new_numbers
        pieces.append(chunk_text)
    if fetches:
        print(f"  Perseus: fetched {fetches} more chunk(s) to complete the book")
    return "\n".join(pieces)


def _has_heading(text, heading):
    """Whether a line of text is the work's title line. earlyjewishwritings.com puts a footnote star after some titles."""
    return heading is None or any(line.strip().rstrip("*") == heading for line in text.splitlines())


def download_url(url, dest_path, dry_run=False, heading=None):
    """Download a single URL and save as plain text. Returns True on success.

    With a heading, a file already saved without that line is another work's
    page: it is removed and fetched again, and a fetched page without it fails.
    """
    min_size = _get_min_size(url)

    if dest_path.exists() and dest_path.stat().st_size > min_size:
        if _has_heading(dest_path.read_text(encoding="utf-8"), heading):
            print(f"  SKIP (exists): {dest_path.name}")
            return True
        print(f"  WRONG PAGE: {dest_path.name} has no line '{heading}'")
        if not dry_run:
            dest_path.unlink()

    if dry_run:
        print(f"  WOULD DOWNLOAD: {url}")
        print(f"    -> {dest_path}")
        return True

    # Plain text URLs (e.g., archive.org DjVu text) — save directly
    is_plain_text = url.endswith(".txt")
    is_pdf = url.lower().endswith(".pdf")

    if is_pdf and not HAS_PYMUPDF:
        print("  SKIP (PDF): pymupdf not installed. Run: uv sync")
        return False

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            if attempt > 1:
                wait = REQUEST_DELAY * attempt
                print(f"  Retry {attempt}/{MAX_RETRIES} (waiting {wait}s)...")
                time.sleep(wait)

            print(f"  Downloading: {url}")
            resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()

            # A dead page that redirects to the site root returns 200 with
            # the homepage, which then poisons the cache (classics.mit.edu
            # did this for every http:// URL). Treat the dropped path as a
            # failed download, not a page.
            if urlparse(url).path not in ("", "/") and urlparse(resp.url).path in ("", "/"):
                raise requests.RequestException(
                    f"redirected to site root ({resp.url}); the requested page is gone"
                )

            content_type = (getattr(resp, "headers", None) or {}).get("Content-Type", "").lower()
            if is_pdf:
                doc = pymupdf.open(stream=resp.content, filetype="pdf")
                pages = [page.get_text() for page in doc]
                doc.close()
                text = "\n\n".join(pages).strip()
            elif is_plain_text and "html" not in content_type:
                text = resp.text.strip()
            elif _is_sefaria_texts_api_url(url):
                text = clean_sefaria_json_to_text(resp.text)
            else:
                text = clean_html_to_text(resp.text, url)
                if "perseus.tufts.edu" in url:
                    text = complete_perseus_book(url, resp.text, text)

            if len(text) < min_size:
                print(f"  WARNING: Very short text ({len(text)} chars) — "
                      f"below {min_size} char minimum for this source")
                if attempt < MAX_RETRIES:
                    continue  # Retry — might be a partial response
                return False

            if not _has_heading(text, heading):
                print(f"  ERROR: {url} has no line '{heading}'; correct this file's address or heading in source_registry.py")
                return False

            dest_path.parent.mkdir(parents=True, exist_ok=True)
            dest_path.write_text(text, encoding="utf-8")
            print(f"  SAVED: {dest_path.name} ({len(text):,} chars)")
            return True

        except SefariaPayloadError as e:
            print(f"  ERROR: {url}: {e}; check this endpoint in source_registry.py")
            if e.retryable and attempt < MAX_RETRIES:
                continue
            return False

        except requests.RequestException as e:
            print(f"  ERROR: {e}")
            if attempt < MAX_RETRIES:
                continue
            return False

    return False


def download_source(key, source_info, dry_run=False):
    """Download all URLs for a single bibliography entry."""
    category = source_info["category"]
    urls = source_info.get("urls", {})

    if not urls:
        if source_info.get("note"):
            print(f"  NOTE: {source_info['note']}")
        else:
            print(f"  No URLs available")
        return 0, 0

    dest_dir = SOURCES_DIR / category / key.replace(":", "_")

    success = 0
    total = 0

    for section_name, url in urls.items():
        total += 1
        safe_name = re.sub(r"[^\w\-]", "_", section_name)
        dest_path = dest_dir / f"{safe_name}.txt"

        if download_url(url, dest_path, dry_run, source_info.get("headings", {}).get(section_name)):
            success += 1

        if not dry_run and total < len(urls):
            time.sleep(REQUEST_DELAY)

    return success, total


def print_modern_instructions():
    """Print instructions for obtaining modern copyrighted works."""
    modern = get_sources_by_category(MODERN)
    print("\n" + "=" * 70)
    print("MODERN WORKS — Copyrighted (not downloaded)")
    print("=" * 70)
    print(f"See sources/modern/README.md for detailed instructions.")
    print(f"{len(modern)} modern works registered:")
    for key, info in modern.items():
        print(f"  - {key}: {info['title']} ({info.get('year', 'n.d.')})")
    print()


def main():
    parser = argparse.ArgumentParser(
        description="Download public domain source texts for citation verification."
    )
    parser.add_argument(
        "--category",
        choices=["ancient", "patristic", "all"],
        default="all",
        help="Category to download (default: all)",
    )
    parser.add_argument(
        "--key",
        type=str,
        help="Download a single source by bib key (e.g., josephus:war)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be downloaded without downloading",
    )
    args = parser.parse_args()

    print("=" * 70)
    print("Source Text Downloader")
    print("=" * 70)

    if args.key:
        # Single source
        if args.key not in SOURCES:
            print(f"ERROR: Unknown key '{args.key}'")
            print(f"Available keys: {', '.join(sorted(SOURCES.keys()))}")
            sys.exit(1)

        info = SOURCES[args.key]
        if info["category"] == MODERN and not info.get("urls"):
            print(f"\n'{args.key}' is a modern (copyrighted) work with no download URL.")
            print(f"  Obtain: {info.get('obtain', 'See sources/modern/README.md')}")
            return 0

        print(f"\nDownloading: {args.key} — {info['title']}")
        success, total = download_source(args.key, info, args.dry_run)
        print(f"\nResult: {success}/{total} files downloaded")
        return 0 if args.dry_run or success == total else 1

    # Category-based download
    total_success = 0
    total_count = 0

    if args.category in ("ancient", "all"):
        ancient = get_sources_by_category(ANCIENT)
        print(f"\n--- ANCIENT SOURCES ({len(ancient)} entries) ---\n")
        for key, info in ancient.items():
            print(f"\n[{key}] {info['title']}")
            s, t = download_source(key, info, args.dry_run)
            total_success += s
            total_count += t
            if not args.dry_run and t > 0:
                time.sleep(REQUEST_DELAY)

    if args.category in ("patristic", "all"):
        patristic = get_sources_by_category(PATRISTIC)
        print(f"\n--- PATRISTIC SOURCES ({len(patristic)} entries) ---\n")
        for key, info in patristic.items():
            print(f"\n[{key}] {info['title']}")
            s, t = download_source(key, info, args.dry_run)
            total_success += s
            total_count += t
            if not args.dry_run and t > 0:
                time.sleep(REQUEST_DELAY)

    print_modern_instructions()

    print("=" * 70)
    print(f"TOTAL: {total_success}/{total_count} files downloaded successfully")
    if args.dry_run:
        print("(dry run — nothing was actually downloaded)")
    print("=" * 70)
    return 0 if args.dry_run or total_success == total_count else 1


if __name__ == "__main__":
    sys.exit(main())
