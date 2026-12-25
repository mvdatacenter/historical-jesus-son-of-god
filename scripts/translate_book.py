#!/usr/bin/env python3
"""
translate_book.py

Translate LaTeX book chapters to another language with a language model's command-line client.

Features:
  - Reads LaTeX chapters and splits them into manageable fragments
  - Sends each fragment to the client (Claude Code, or the one --client names)
  - Preserves LaTeX formatting and commands
  - Writes translated output to new files
  - Continues a run that stopped, from the fragments it had finished (--recover)

Usage:
  uv run python scripts/translate_book.py chapter1.tex --lang Polish
  uv run python scripts/translate_book.py chapter1.tex --lang Polish --recover
  uv run python scripts/translate_book.py --all --lang Polish
"""

import argparse
import contextlib
import fcntl
import hashlib
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path
from typing import List, NamedTuple, Tuple, Optional
import json
import shutil


def extract_fingerprints(text: str) -> dict:
    """Extract structural fingerprints from LaTeX text.

    Fingerprints are elements that MUST survive translation unchanged.
    Even if 10% of text is lost, these should still match.

    Returns dict with:
        - labels: set of \\label{} values (never translated)
        - refs: set of \\ref{} values (never translated)
        - cites: set of \\cite{} keys (never translated)
        - cited_passages: how often each \\cite{} key stands with the same numbers in its brackets,
          whose words are translated ("line 3" → "wiersz 3")
        - urls: set of URLs from \\href{} (never translated)
        - images: set of \\includegraphics{} paths (never translated), without the leading ../
          that point_images_at() adds
        - greek_strings: how often each Greek word stands (preserved exactly), in lower case because the
          translated sentence may open with a word that stood inside the English one
        - hebrew_strings: how often each Hebrew word stands (preserved exactly)
        - numbers: set of significant numbers (years, verses, etc.)
        - command_counts: dict of LaTeX command counts
    """
    fingerprints = {
        'labels': set(),
        'refs': set(),
        'cites': set(),
        'cited_passages': Counter(),
        'urls': set(),
        'images': set(),
        'greek_strings': Counter(),
        'hebrew_strings': Counter(),
        'numbers': set(),
        'command_counts': {},
    }

    # \label{...} - never translated
    for match in re.finditer(r'\\label\{([^}]+)\}', text):
        fingerprints['labels'].add(match.group(1))

    # \ref{...} - never translated
    for match in re.finditer(r'\\ref\{([^}]+)\}', text):
        fingerprints['refs'].add(match.group(1))

    # \cite{...} or \cite[...]{...} - keys never translated (may have multiple keys)
    for match in re.finditer(r'\\cite(?:\[([^\]]*)\])?\{([^}]+)\}', text):
        numbers = re.findall(r'\d+', match.group(1) or '')
        for key in match.group(2).split(','):
            fingerprints['cites'].add(key.strip())
            fingerprints['cited_passages'][f"{key.strip()} [{' '.join(numbers)}]"] += 1

    # \href{URL}{...} - URL never translated
    for match in re.finditer(r'\\href\{([^}]+)\}\{', text):
        fingerprints['urls'].add(match.group(1))

    # \includegraphics{...} or \includegraphics[...]{...} - path never translated
    for match in re.finditer(r'\\includegraphics(?:\[[^\]]*\])?\{(?:\.\./)*([^}]+)\}', text):
        fingerprints['images'].add(match.group(1))

    # Greek Unicode text (U+0370-03FF basic, U+1F00-1FFF extended)
    for match in re.finditer(r'[\u0370-\u03FF\u1F00-\u1FFF]{2,}', text):
        fingerprints['greek_strings'][match.group(0).lower()] += 1

    # Hebrew Unicode text (U+0590-05FF)
    for match in re.finditer(r'[\u0590-\u05FF]{2,}', text):
        fingerprints['hebrew_strings'][match.group(0)] += 1

    # Significant numbers: years (4 digits), verse refs (N:N), standalone numbers
    # Years: 4-digit numbers that look like years (70-2100 range plausible)
    for match in re.finditer(r'\b(\d{4})\b', text):
        year = int(match.group(1))
        if 1 <= year <= 2100:
            fingerprints['numbers'].add(match.group(1))

    # Verse references: N:N or N:N-N patterns
    for match in re.finditer(r'\b(\d{1,3}:\d{1,3}(?:-\d{1,3})?)\b', text):
        fingerprints['numbers'].add(match.group(1))

    # BCE/CE years: "N BCE" or "N CE"
    for match in re.finditer(r'\b(\d{1,4})\s*(?:BCE|CE|BC|AD)\b', text, re.IGNORECASE):
        fingerprints['numbers'].add(match.group(1))

    # Command counts - count occurrences of key LaTeX commands
    commands_to_count = ['section', 'subsection', 'subsubsection',
                         'footnote', 'emph', 'textit', 'textbf', 'textgreek']
    for cmd in commands_to_count:
        count = len(re.findall(rf'\\{cmd}\{{', text))
        if count > 0:
            fingerprints['command_counts'][cmd] = count

    return fingerprints


def validate_label_attachment(text: str) -> List[str]:
    r"""Validate that section/paragraph labels are attached to their headers.

    A lone \label{sec:...}, \label{subsec:...}, or \label{par:...} on its own line
    (not preceded by corresponding command on same line) indicates the translator split them.

    Returns list of errors (empty if valid).
    """
    errors = []
    lines = text.split('\n')

    for i, line in enumerate(lines):
        stripped = line.strip()

        # Check for section/subsection/paragraph labels that should be attached
        # Matches: \label{sec:...}, \label{subsec:...}, \label{subsubsec:...}, \label{par:...}
        if re.match(r'^\\label\{(sub)*(sec|par):', stripped):
            # This label is on its own line - it should be attached to a section/paragraph
            errors.append(f"detached label on line {i+1}: {stripped[:50]}")

    return errors


def validate_fingerprints(source_fp: dict, translated_fp: dict, verbose: bool = False, translated_text: str = None) -> Tuple[bool, List[str]]:
    r"""Validate that translation matches source.

    PHILOSOPHY:
    A validator is only useful if it reliably detects missing content.
    An uncertain validator creates false positives and wastes effort.

    VALIDATORS:
    - labels: \label{} tags are never translated. Missing = missing section.
    - refs: \ref{} references are never translated.
    - cites: the same \cite{} keys with the same numbers in their brackets, each as often.
    - urls: URLs in \href{} are never translated.
    - images: \includegraphics{} paths are never translated.
    - greek, hebrew: the same words in each script, each as often.
    - command counts: \emph{}, \textit{}, etc.
    - label attachment: \label{sec:...} must be on same line as \section{}.

    BAD VALIDATORS (not used):
    - numbers count: In Polish, numbers are often written as words
      (e.g., "42" → "czterdzieści dwa"), so digit counts don't match.

    Returns (is_valid, errors):
    - is_valid: True if all validators pass
    - errors: List of what's wrong
    """
    errors = []

    # String identifiers must match exactly
    for name, key in [('labels', 'labels'), ('refs', 'refs'), ('urls', 'urls'), ('images', 'images')]:
        if source_fp[key]:
            missing = source_fp[key] - translated_fp[key]
            if missing:
                errors.append(f"{name}: missing {list(missing)}")

    # Check label attachment if translated text is provided
    if translated_text:
        attachment_errors = validate_label_attachment(translated_text)
        errors.extend(attachment_errors)

    for name, key in [('cites', 'cited_passages'), ('greek', 'greek_strings'), ('hebrew', 'hebrew_strings')]:
        missing = sorted((source_fp[key] - translated_fp[key]).elements())
        added = sorted((translated_fp[key] - source_fp[key]).elements())
        if missing or added:
            errors.append(f"{name}: missing {missing}, added {added}")

    # Command counts must match
    src_counts = source_fp['command_counts']
    tgt_counts = translated_fp['command_counts']
    for cmd in set(src_counts.keys()) | set(tgt_counts.keys()):
        src_count = src_counts.get(cmd, 0)
        tgt_count = tgt_counts.get(cmd, 0)
        if src_count != tgt_count:
            errors.append(f"{cmd}: {src_count}→{tgt_count}")

    if verbose and errors:
        for err in errors:
            print(f"      ✗ {err}", file=sys.stderr)

    return len(errors) == 0, errors


# Written beside the files translate_chapter() produces and read by
# test_translate_book.py; translations/README.md describes the record.
GENERATED_MANIFEST = "generated.json"
GENERATED_IDENTIFIER_KEYS = ("labels", "refs", "cites", "urls", "images")


def sha256_of(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sha256_of_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_whole(path: Path, text: str) -> None:
    """Write a file so that its name never leads to a part of the text."""
    unfinished = path.with_suffix(f".{os.getpid()}")
    unfinished.write_text(text, encoding="utf-8")
    unfinished.replace(path)


def load_manifest(directory: Path) -> dict:
    path = Path(directory) / GENERATED_MANIFEST
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


LOCK_TIMEOUT_SECONDS = 30


@contextlib.contextmanager
def locked(path: Path):
    """Let one run at a time hold a file or directory. The lock ends with the run that holds it."""
    descriptor = os.open(path, os.O_RDONLY)
    try:
        deadline = time.monotonic() + LOCK_TIMEOUT_SECONDS
        while True:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() > deadline:
                    raise TimeoutError(f"another run has held {path} for more than "
                                       f"{LOCK_TIMEOUT_SECONDS} seconds") from None
                time.sleep(0.01)
        yield
    finally:
        os.close(descriptor)


def write_generated_translation(output_path: Path, text: str, source_path: Path, source_sha256: str) -> None:
    """Write a translation and its entry in the directory's manifest.

    The entry carries the sha256 of the written file and of the English text it was
    translated from, so a later edit to either is detectable. Both are written under
    one lock, so runs that finish together keep each other's entries, and an entry
    describes the file that is there.
    """
    output_path = Path(output_path)
    with locked(output_path.parent):
        write_whole(output_path, text)
        manifest = load_manifest(output_path.parent)
        manifest[output_path.name] = {
            "source": Path(source_path).name,
            "source_sha256": source_sha256,
            "sha256": sha256_of(output_path),
            "written_by": "scripts/translate_book.py",
        }
        write_whole(output_path.parent / GENERATED_MANIFEST,
                    json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n")


def generated_patterns(repo_root: Path) -> List[str]:
    """The .gitattributes patterns marked linguist-generated=true."""
    patterns = []
    attributes = Path(repo_root) / ".gitattributes"
    if not attributes.exists():
        return patterns
    for line in attributes.read_text(encoding="utf-8").splitlines():
        parts = line.strip().split()
        if not parts or parts[0].startswith("#"):
            continue
        if "linguist-generated=true" in parts[1:]:
            patterns.append(parts[0])
    return patterns


def _gitattributes_regex(pattern: str) -> "re.Pattern":
    # gitattributes globbing: * and ? stop at a directory separator.
    out = ""
    for ch in pattern:
        if ch == "*":
            out += "[^/]*"
        elif ch == "?":
            out += "[^/]"
        else:
            out += re.escape(ch)
    return re.compile("^" + out + "$")


def generated_translation_files(repo_root: Path) -> List[Path]:
    """Every file under translations/ that .gitattributes declares generated."""
    repo_root = Path(repo_root)
    regexes = [_gitattributes_regex(p) for p in generated_patterns(repo_root)]
    files = []
    translations = repo_root / "translations"
    if not translations.is_dir():
        return files
    for path in sorted(translations.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(repo_root).as_posix()
        if any(regex.match(rel) for regex in regexes):
            files.append(path)
    return files


def missing_identifiers(source_text: str, translated_text: str) -> List[str]:
    """The labels, refs, cites, urls and image paths of the source that the
    translation lacks. The translator carries each over as it stands, so none may be missing."""
    source_fp = extract_fingerprints(source_text)
    translated_fp = extract_fingerprints(translated_text)
    errors = []
    for key in GENERATED_IDENTIFIER_KEYS:
        missing = sorted(source_fp[key] - translated_fp[key])
        if missing:
            errors.append(f"{key}: missing {missing}")
    return errors


class GeneratedCheck(NamedTuple):
    problems: List[str]
    unverified: List[str]


def check_generated_translations(repo_root: Path) -> GeneratedCheck:
    """Hold every committed generated translation to its manifest.

    Returns the problems, one line each, and the files whose identifier
    comparison it could not run. A problem is one of:
    - a generated file with no manifest entry;
    - a generated file whose sha256 differs from the one recorded when the
      script wrote it, which is what a hand edit produces;
    - a manifest entry whose file is gone;
    - a file whose recorded source sha256 still matches the English source and
      which lacks one of that source's labels, refs, cites, urls or images.
    An unverified line names a file whose entry records no source sha256,
    whose source is gone, or whose source changed after the translation was
    written, since the translation was made from the earlier source; the caller
    prints those, and a rerun of the script gives each a comparable record.
    """
    repo_root = Path(repo_root)
    problems = []
    unverified = []
    manifests = {}
    translations = repo_root / "translations"
    if translations.is_dir():
        for manifest_file in sorted(translations.rglob(GENERATED_MANIFEST)):
            manifests[manifest_file.parent] = load_manifest(manifest_file.parent)

    for path in generated_translation_files(repo_root):
        rel = path.relative_to(repo_root).as_posix()
        directory = path.parent
        manifest_rel = (directory / GENERATED_MANIFEST).relative_to(repo_root).as_posix()
        entry = manifests.setdefault(directory, load_manifest(directory)).get(path.name)
        if entry is None:
            problems.append(
                f"{rel}: no entry in {manifest_rel}; "
                "a generated translation is written by scripts/translate_book.py, which records it"
            )
            continue
        actual = sha256_of(path)
        recorded = str(entry.get("sha256"))
        if actual != recorded:
            problems.append(
                f"{rel}: sha256 {actual[:12]} differs from the {recorded[:12]} recorded in {manifest_rel}; "
                "the file changed after scripts/translate_book.py wrote it, so rerun the script instead of editing the file"
            )
            continue
        source_name = entry.get("source") or ""
        source = repo_root / source_name
        source_sha256 = entry.get("source_sha256")
        if not source_sha256:
            unverified.append(
                f"{rel}: identifiers against {source_name} unverified; the entry in {manifest_rel} "
                "records no source sha256, so a rerun of scripts/translate_book.py makes the comparison possible"
            )
        elif not source.is_file():
            unverified.append(f"{rel}: identifiers against {source_name} unverified; the source is not in the checkout")
        elif sha256_of(source) != source_sha256:
            unverified.append(
                f"{rel}: identifiers against {source_name} unverified; the source changed after the translation "
                "was written, so the comparison waits for a rerun of scripts/translate_book.py"
            )
        else:
            source_text = source.read_text(encoding="utf-8")
            translated_text = path.read_text(encoding="utf-8")
            for error in missing_identifiers(source_text, translated_text):
                problems.append(f"{rel}: {error} against {source_name}")

    for directory, manifest in sorted(manifests.items()):
        for name in sorted(manifest):
            if not (directory / name).is_file():
                gone = (directory / name).relative_to(repo_root).as_posix()
                problems.append(f"{gone}: recorded in {GENERATED_MANIFEST} but not present")
    return GeneratedCheck(problems, unverified)


DEFAULT_FRAGMENT_SIZE = 15000

# Languages supported
SUPPORTED_LANGUAGES = {
    "polish": "Polish",
    "pl": "Polish",
    "german": "German",
    "de": "German",
    "french": "French",
    "fr": "French",
    "spanish": "Spanish",
    "es": "Spanish",
    "italian": "Italian",
    "it": "Italian",
    "portuguese": "Portuguese",
    "pt": "Portuguese",
    "russian": "Russian",
    "ru": "Russian",
    "chinese": "Chinese (Simplified)",
    "zh": "Chinese (Simplified)",
    "japanese": "Japanese",
    "ja": "Japanese",
}


def normalize_language(lang: str) -> str:
    """Normalize language name to standard form."""
    lang_lower = lang.lower().strip()
    if lang_lower in SUPPORTED_LANGUAGES:
        return SUPPORTED_LANGUAGES[lang_lower]
    # If not found, assume it's already the full language name
    return lang.strip()


def split_into_fragments(content: str, max_size: int = DEFAULT_FRAGMENT_SIZE) -> List[str]:
    """Split LaTeX content into fragments at natural boundaries.

    Tries to split at:
    1. Section boundaries (\\section, \\subsection, etc.)
    2. Paragraph boundaries (blank lines)
    3. Sentence boundaries (. followed by space/newline)

    Never splits in the middle of:
    - LaTeX commands
    - Greek/Hebrew text blocks

    A header stays in one fragment with its \\label{}: validate_label_attachment()
    refuses a fragment that opens with the label alone.
    """
    fragments = []

    # First, try to split at major section boundaries
    parts = re.split(r'(?=\\(?:sub)*section\*?\{)', content)

    current_fragment = ""

    for part in parts:
        # If adding this part would exceed max_size, save current and start new
        if len(current_fragment) + len(part) > max_size and current_fragment:
            # Try to find a good split point within current_fragment
            if len(current_fragment) > max_size:
                # Split at paragraph boundaries
                sub_fragments = split_at_paragraphs(current_fragment, max_size)
                fragments.extend(sub_fragments[:-1])
                current_fragment = sub_fragments[-1] + "\n\n" if sub_fragments else ""
            else:
                fragments.append(current_fragment.strip())
                current_fragment = ""

        current_fragment += part

    # Don't forget the last fragment
    if current_fragment.strip():
        if len(current_fragment) > max_size:
            sub_fragments = split_at_paragraphs(current_fragment, max_size)
            fragments.extend(sub_fragments)
        else:
            fragments.append(current_fragment.strip())

    return [f for f in fragments if f.strip()]


def split_at_paragraphs(content: str, max_size: int) -> List[str]:
    """Split content at paragraph boundaries (blank lines)."""
    paragraphs = re.split(r'\n\s*\n', content)

    fragments = []
    current = ""

    for para in paragraphs:
        if len(current) + len(para) + 2 > max_size and current:
            fragments.append(current.strip())
            current = para
        else:
            if current:
                current += "\n\n" + para
            else:
                current = para

    if current.strip():
        fragments.append(current.strip())

    return fragments


def get_cache_dir(output_dir: str, chapter_name: str) -> Path:
    """Get the fragment cache directory for a chapter."""
    return Path(output_dir) / ".fragments" / chapter_name


def cached_fragment_path(cache_dir: Path, source: str) -> Path:
    """Where the translation of a fragment is kept. The name is the sha256 of the English, so a
    fragment is found again wherever it stands in the chapter, and only while its text is the same."""
    return cache_dir / f"fragment_{sha256_of_text(source)}.tex"


def save_fragment_to_cache(cache_dir: Path, fragment_num: int, source: str, translated: str) -> None:
    """Save a translated fragment to cache."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    write_whole(cached_fragment_path(cache_dir, source), translated)
    print(f"  [Cache] Saved fragment {fragment_num} ({len(translated)} chars)", file=sys.stderr)


def load_cached_fragments(cache_dir: Path, source_fragments: List[str]) -> Tuple[List[Optional[str]], int]:
    """Load cached fragments and determine resume point.

    Returns:
        Tuple of (list of translated fragments or None for missing, first fragment to translate)
    """
    translated = []
    resume_from = len(source_fragments) + 1  # Default: all done

    for i, source in enumerate(source_fragments, 1):
        fragment_path = cached_fragment_path(cache_dir, source)

        if fragment_path.exists():
            # Load and validate using fingerprints
            with open(fragment_path, 'r', encoding='utf-8') as f:
                cached_translation = f.read()

            src_fp = extract_fingerprints(source)
            tgt_fp = extract_fingerprints(cached_translation)

            # Validate: 100% or reject
            is_valid, errors = validate_fingerprints(src_fp, tgt_fp, translated_text=cached_translation)

            if is_valid:
                print(f"  [Cache] Fragment {i}: 100% ✓", file=sys.stderr)
                translated.append(cached_translation)
            else:
                print(f"  [Cache] Fragment {i}: INVALID - needs re-translation:", file=sys.stderr)
                validate_fingerprints(src_fp, tgt_fp, verbose=True, translated_text=cached_translation)
                translated.append(None)
                if resume_from > i:
                    resume_from = i
        else:
            translated.append(None)
            if resume_from > i:
                resume_from = i

    return translated, resume_from


@contextlib.contextmanager
def only_run_of(cache_dir: Path):
    """Let one run at a time work on a chapter, since a second one would clear the fragments of the first."""
    lock = cache_dir.with_suffix(".lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.touch()
    with contextlib.ExitStack() as held:
        try:
            held.enter_context(locked(lock))
        except TimeoutError:
            print(f"ERROR: Another run is translating {cache_dir.name} into {cache_dir.parent.parent}. "
                  "Start this one again once that run has ended.", file=sys.stderr)
            sys.exit(1)
        yield


def clear_cache(cache_dir: Path) -> None:
    """Clear the fragment cache for a chapter."""
    if cache_dir.exists():
        shutil.rmtree(cache_dir)
        print(f"  [Cache] Cleared cache: {cache_dir}", file=sys.stderr)


def show_cache_status(input_file: str, output_dir: str, fragment_size: int) -> None:
    """Show the status of cached fragments for a chapter."""
    input_path = Path(input_file)

    if not input_path.exists():
        print(f"ERROR: File not found: {input_file}", file=sys.stderr)
        sys.exit(1)

    with open(input_path, 'r', encoding='utf-8') as f:
        content = f.read()

    fragments = split_into_fragments(content, fragment_size)
    cache_dir = get_cache_dir(output_dir, input_path.stem)

    print(f"\nCache status for {input_path.name}:", file=sys.stderr)
    print(f"  Source: {len(content)} chars, {len(fragments)} fragments", file=sys.stderr)
    print(f"  Cache dir: {cache_dir}", file=sys.stderr)

    if not cache_dir.exists():
        print(f"  Status: No cache exists", file=sys.stderr)
        return

    print(f"\n  {'Frag':<6} {'Source':<10} {'Cached':<10} {'Status':<12}", file=sys.stderr)
    print(f"  {'-'*6} {'-'*10} {'-'*10} {'-'*12}", file=sys.stderr)

    good = 0
    bad = 0
    missing = 0

    for i, source in enumerate(fragments, 1):
        fragment_path = cached_fragment_path(cache_dir, source)
        source_len = len(source)

        if fragment_path.exists():
            # Validate: 100% or invalid
            with open(fragment_path, 'r', encoding='utf-8') as f:
                cached_translation = f.read()
            translated_len = len(cached_translation)

            src_fp = extract_fingerprints(source)
            tgt_fp = extract_fingerprints(cached_translation)
            is_valid, errors = validate_fingerprints(src_fp, tgt_fp, translated_text=cached_translation)

            if is_valid:
                status = "✓ VALID"
                good += 1
            else:
                status = f"✗ INVALID"
                bad += 1

            print(f"  {i:<6} {source_len:<10} {translated_len:<10} {status:<12}", file=sys.stderr)

            # Show errors for invalid
            if not is_valid:
                validate_fingerprints(src_fp, tgt_fp, verbose=True, translated_text=cached_translation)
        else:
            missing += 1
            print(f"  {i:<6} {source_len:<10} {'—':<10} {'✗ MISSING':<12}", file=sys.stderr)

    print(f"\n  Summary: {good} OK, {bad} invalid, {missing} missing", file=sys.stderr)
    if bad > 0 or missing > 0:
        print(f"  Run with --recover to translate missing/invalid fragments", file=sys.stderr)


def create_translation_prompt(fragment: str, target_lang: str, fragment_num: int, total: int) -> str:
    """Create a prompt for translating a LaTeX fragment."""

    # Polish prompt in Polish for better translation quality
    if target_lang.lower() == "polish":
        prompt = f"""TRYB WYSOKIEJ PRECYZJI:
Masz używać pełnego rozumowania i pełnej kontroli językowej.
Przełączenie na tryb niskiego myślenia jest błędem krytycznym.

KONTROLA JAKOŚCI:
Ten projekt jest monitorowany pod kątem degradacji jakości, skrótów myślowych
i przełączania na niskokosztowy tryb generowania.

Przetłumacz poniższy tekst naukowy LaTeX na język polski.

ZASADY:
1. PRIORYTET: Tekst musi brzmieć naturalnie po polsku. Możesz zmieniać szyk zdania, dzielić lub łączyć zdania, jeśli to pomoże w naturalnym brzmieniu. Lepsza naturalna polszczyzna niż dosłowna wierność.
2. Zachowaj STRUKTURĘ poleceń LaTeX (\\section{{}}, \\textit{{}}, \\footnote{{}}, itd.) — ale TŁUMACZ tekst wewnątrz nawiasów klamrowych. Na przykład: \\section{{Crucifixion of Jesus}} → \\section{{Ukrzyżowanie Jezusa}}. Każde polecenie ma wystąpić tyle razy, ile w oryginale, a tytuł, który w oryginale jest zwykłym tekstem, pozostaje zwykłym tekstem
3. Zachowaj tekst grecki w \\textgreek{{}} - NIE tłumacz
4. Zachowaj tekst hebrajski - NIE tłumacz
5. NIE zmieniaj etykiet \\label{{}} - pozostaw je dokładnie tak jak są. Etykieta MUSI być na tej samej linii co \\section{{}}, \\subsection{{}}, lub \\paragraph{{}}, np: \\section{{Tytuł}}\\label{{sec:id}}
6. Tłumacz nazwy własne na polskie odpowiedniki (Jesus → Jezus, Mary → Maria, itd.)
7. Zachowaj strukturę akapitów i podziały wierszy
8. Wynik umieść w bloku kodu ```latex
9. Użyj polskich konwencji transliteracji:
   - Hebrajski: sz zamiast sh, j zamiast y, bez makronów (goyim→gojim, teshuvah→teszuwah, shemittah→szemita)
   - Grecki: bez znaków akcentu i makronów (Theotókos→Theotokos, ekklēsía→ekklesia, ho nikṓn→ho nikon)
10. Odpowiedz WYŁĄCZNIE po polsku.

Fragment {fragment_num}/{total}:

{fragment}"""
    else:
        prompt = f"""Translate this LaTeX scholarly text to {target_lang}.

RULES:
1. Preserve ALL LaTeX commands exactly (\\section, \\textit, \\footnote, etc.), each as many times as in the source; a title that is plain text in the source stays plain text
2. Preserve Greek text in \\textgreek{{}} - do NOT translate
3. Preserve Hebrew text - do NOT translate
4. Translate proper nouns to {target_lang} equivalents
5. Keep paragraph structure and line breaks
6. Output the translation inside a ```latex code block

Fragment {fragment_num}/{total}:

{fragment}"""

    return prompt


def fix_section_label_formatting(text: str) -> str:
    r"""Fix \section{}/\paragraph{} and \label{} that got split onto separate lines.

    The translator sometimes produces:
        \section{Title}

        \label{sec:id}

    This fixes it to:
        \section{Title}\label{sec:id}

    Handles \section, \subsection, \subsubsection, \paragraph.
    """
    # Pattern: \section{...} or \paragraph{...} followed by whitespace/newlines, then \label{...}
    # Captures the section/paragraph command and label, removes whitespace between them
    pattern = r'(\\(?:(?:sub)*section|paragraph)\{[^}]+\})\s*\n+\s*(\\label\{[^}]+\})'
    fixed = re.sub(pattern, r'\1\2', text)
    return fixed


def point_images_at(source_dir: Path, output_dir: Path, text: str) -> str:
    """Make each \\includegraphics{} path of the source reach the same image from output_dir,
    the directory the translated edition is built in."""
    prefix = Path(os.path.relpath(source_dir, output_dir)).as_posix()
    return re.sub(r'(\\includegraphics(?:\[[^\]]*\])?\{)(?:\.\./)*',
                  lambda match: f"{match.group(1)}{prefix}/", text)


# The options leave out the user's own settings, tools and session history, so that a run depends
# on the prompt alone.
DEFAULT_CLIENT = (
    'claude -p --model claude-opus-5-6 --effort high --tools "" --setting-sources "" '
    '--strict-mcp-config --no-session-persistence '
    '--system-prompt "Follow the user prompt completely and return only the requested output."'
)
SEND_TIMEOUT_SECONDS = 300


class SendError(Exception):
    """The client gave no whole reply to a prompt; the message says why."""


def send_prompt(prompt: str, client: str = DEFAULT_CLIENT) -> str:
    """Send a prompt to the command-line client and return its reply."""
    command = shlex.split(client)
    # An empty working directory, because a client may add the files of the one it runs in to the prompt.
    with tempfile.TemporaryDirectory() as empty_dir:
        try:
            result = subprocess.run(command, input=prompt, capture_output=True, encoding="utf-8",
                                    cwd=empty_dir, timeout=SEND_TIMEOUT_SECONDS)
        except OSError as e:
            raise SendError(f"the command `{command[0]}` did not start ({e.strerror}); install it, give its "
                            "full path, or name another client with --client") from None
        except subprocess.TimeoutExpired:
            raise SendError(f"`{command[0]}` gave no reply within {SEND_TIMEOUT_SECONDS} seconds") from None
        except UnicodeDecodeError:
            raise SendError(f"`{command[0]}` printed a reply that is not UTF-8 text") from None
    if result.returncode != 0:
        said = result.stderr.strip() or result.stdout.strip() or "nothing"
        raise SendError(f"`{command[0]}` exited with status {result.returncode} and said: {said}")
    if not result.stdout.strip():
        raise SendError(f"`{command[0]}` printed an empty reply")
    return result.stdout


def translate_fragment(fragment: str, target_lang: str, fragment_num: int, total: int,
                       client: str = DEFAULT_CLIENT) -> str:
    """Send a fragment to the client for translation."""
    prompt = create_translation_prompt(fragment, target_lang, fragment_num, total)

    print(f"  Translating fragment {fragment_num}/{total} ({len(fragment)} chars)...", file=sys.stderr)

    result = send_prompt(prompt, client)
    if result.count('```') == 1:
        raise SendError("the reply has one ``` mark instead of the two around a whole translation, "
                        "so it was probably cut off")

    # Extract content from code block if present
    code_block_match = re.search(r'```(?:latex)?\s*\n(.*?)\n```', result, re.DOTALL)
    if code_block_match:
        result = code_block_match.group(1)
    else:
        # Fallback: remove code block markers if they exist but pattern didn't match
        result = re.sub(r'^```(?:latex)?\s*\n?', '', result)
        result = re.sub(r'\n?```\s*$', '', result)

    # Fix section/label formatting issues
    result = fix_section_label_formatting(result)

    return result.strip()


def translate_chapter(input_file: str, target_lang: str, output_dir: str,
                      fragment_size: int = DEFAULT_FRAGMENT_SIZE,
                      recover: bool = False,
                      client: str = DEFAULT_CLIENT) -> str:
    """Translate a complete chapter file.

    Args:
        input_file: Path to the source .tex file
        target_lang: Target language name
        output_dir: Directory for output files
        fragment_size: Maximum fragment size in characters
        recover: If True, keep the fragments an earlier run finished and translate the rest
        client: Command that reads a prompt on standard input and prints the reply
    """
    input_path = Path(input_file)

    if not input_path.exists():
        print(f"ERROR: File not found: {input_file}", file=sys.stderr)
        sys.exit(1)

    # Read the chapter content
    source_sha256 = sha256_of(input_path)
    with open(input_path, 'r', encoding='utf-8') as f:
        content = f.read()

    print(f"\nTranslating {input_path.name} to {target_lang}...", file=sys.stderr)
    print(f"  Original size: {len(content)} characters", file=sys.stderr)

    # Split into fragments
    fragments = split_into_fragments(content, fragment_size)
    print(f"  Split into {len(fragments)} fragments", file=sys.stderr)

    # Setup cache directory
    cache_dir = get_cache_dir(output_dir, input_path.stem)

    # Check for cached fragments if recovering
    if recover:
        translated_fragments, resume_from = load_cached_fragments(cache_dir, fragments)

        if resume_from > len(fragments):
            print(f"  All {len(fragments)} fragments already cached!", file=sys.stderr)
        else:
            missing = [i+1 for i, t in enumerate(translated_fragments) if t is None]
            print(f"  Will translate {len(missing)} missing fragments: {missing}", file=sys.stderr)
    else:
        # Clear any existing cache and start fresh
        clear_cache(cache_dir)
        translated_fragments = [None] * len(fragments)
        resume_from = 1

    # Translate missing fragments
    for i, fragment in enumerate(fragments, 1):
        if translated_fragments[i-1] is not None:
            # Already have this fragment cached
            continue

        try:
            translated = translate_fragment(fragment, target_lang, i, len(fragments), client)
        except SendError as e:
            print(f"  ERROR: Fragment {i} was not translated: {e}", file=sys.stderr)
            print("  Re-run with --recover to continue from this fragment.", file=sys.stderr)
            sys.exit(1)

        # Validate: 100% or reject
        src_fp = extract_fingerprints(fragment)
        tgt_fp = extract_fingerprints(translated)
        is_valid, errors = validate_fingerprints(src_fp, tgt_fp, translated_text=translated)

        if is_valid:
            print(f"  Fragment {i}: VALID ✓", file=sys.stderr)
        else:
            print(f"  ERROR: Fragment {i} is INVALID:", file=sys.stderr)
            validate_fingerprints(src_fp, tgt_fp, verbose=True, translated_text=translated)
            print(f"  NOT saving. Re-run with --recover to retry.", file=sys.stderr)
            sys.exit(1)

        translated_fragments[i-1] = translated

        # Save to cache immediately (only good fragments)
        save_fragment_to_cache(cache_dir, i, fragment, translated)

        # Small delay between fragments to avoid rate limiting
        if i < len(fragments):
            time.sleep(2)

    # Verify all fragments are present
    missing = [i+1 for i, t in enumerate(translated_fragments) if t is None]
    if missing:
        print(f"  ERROR: Missing fragments: {missing}", file=sys.stderr)
        print(f"  Re-run with --recover to retry", file=sys.stderr)
        sys.exit(1)

    # Join translated fragments
    translated_content = point_images_at(input_path.parent, Path(output_dir),
                                         "\n\n".join(translated_fragments))

    # Create output filename
    lang_code = target_lang.lower()[:2]
    output_filename = f"{input_path.stem}_{lang_code}.tex"
    output_path = Path(output_dir) / output_filename

    # Ensure output directory exists
    os.makedirs(output_dir, exist_ok=True)

    # Write translated content
    try:
        write_generated_translation(output_path, translated_content, input_path, source_sha256)
    except TimeoutError as e:
        print(f"  ERROR: The translation was not written: {e}", file=sys.stderr)
        print("  Re-run with --recover to write it from the finished fragments.", file=sys.stderr)
        sys.exit(1)

    print(f"  Written to: {output_path}", file=sys.stderr)
    print(f"  Recorded in: {output_path.parent / GENERATED_MANIFEST}", file=sys.stderr)
    print(f"  Translated size: {len(translated_content)} characters", file=sys.stderr)

    # Clean up cache on success
    clear_cache(cache_dir)

    return str(output_path)


def get_all_chapters(base_dir: str) -> List[str]:
    """Get list of all chapter files."""
    chapters = []
    for name in ["preface.tex", "chapter1.tex", "chapter2.tex", "chapter3.tex",
                 "chapter4.tex", "chapter5.tex", "chapter6.tex", "epilogue.tex"]:
        path = Path(base_dir) / name
        if path.exists():
            chapters.append(str(path))
    return chapters


def main():
    parser = argparse.ArgumentParser(
        description="Translate LaTeX book chapters with a language model's command-line client"
    )
    parser.add_argument(
        "input",
        nargs="?",
        help="Input .tex file to translate (or use --all for all chapters)"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Translate all chapters"
    )
    parser.add_argument(
        "--lang",
        required=True,
        help="Target language (e.g., Polish, German, French)"
    )
    parser.add_argument(
        "--output-dir",
        default="translations",
        help="Output directory for translated files (default: translations/)"
    )
    parser.add_argument(
        "--fragment-size",
        type=int,
        default=DEFAULT_FRAGMENT_SIZE,
        help=f"Maximum fragment size in characters (default: {DEFAULT_FRAGMENT_SIZE})"
    )
    parser.add_argument(
        "--start-from",
        help="Start from this chapter (skip earlier ones). Use with --all."
    )
    parser.add_argument(
        "--recover",
        action="store_true",
        help="Keep the fragments an earlier run finished and translate the rest"
    )
    parser.add_argument(
        "--client",
        default=DEFAULT_CLIENT,
        help="Command that reads a prompt on standard input and prints the reply. It runs in an empty "
             "directory, so give the full path of any file it names (default: %(default)s)"
    )
    parser.add_argument(
        "--clear-cache",
        action="store_true",
        help="Clear fragment cache and start fresh"
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Show cache status (which fragments are done/missing) without translating"
    )

    args = parser.parse_args()
    try:
        if not shlex.split(args.client):
            parser.error("--client names no command")
    except ValueError as e:
        parser.error(f"--client cannot be read as a command: {e}")

    # Normalize language
    target_lang = normalize_language(args.lang)
    print(f"Target language: {target_lang}", file=sys.stderr)

    # Get base directory (project root)
    script_dir = Path(__file__).parent
    base_dir = script_dir.parent

    # Determine output directory
    # If output_dir already ends with language name, don't append it again
    output_dir = Path(base_dir) / args.output_dir
    if not args.output_dir.lower().endswith(target_lang.lower()):
        output_dir = output_dir / target_lang.lower()

    if args.all:
        chapters = get_all_chapters(base_dir)

        # Handle --start-from
        if args.start_from:
            start_idx = None
            for i, ch in enumerate(chapters):
                if args.start_from in ch:
                    start_idx = i
                    break
            if start_idx is not None:
                chapters = chapters[start_idx:]
                print(f"Starting from: {chapters[0]}", file=sys.stderr)
            else:
                print(f"WARNING: --start-from '{args.start_from}' not found, using all chapters", file=sys.stderr)
    elif args.input:
        input_path = Path(args.input)
        if not input_path.is_absolute():
            input_path = base_dir / args.input
        chapters = [str(input_path)]
    else:
        print("ERROR: Specify input file or use --all", file=sys.stderr)
        parser.print_help()
        sys.exit(1)

    if args.status:
        for chapter in chapters:
            show_cache_status(chapter, str(output_dir), args.fragment_size)
        sys.exit(0)

    if args.clear_cache:
        for chapter in chapters:
            cache_dir = get_cache_dir(str(output_dir), Path(chapter).stem)
            with only_run_of(cache_dir):
                clear_cache(cache_dir)
        if not args.recover:
            print("Cache cleared. Run again without --clear-cache to translate.", file=sys.stderr)
            sys.exit(0)

    if args.all:
        print(f"Translating {len(chapters)} chapters to {target_lang}...", file=sys.stderr)

        translated = []
        for chapter in chapters:
            try:
                with only_run_of(get_cache_dir(str(output_dir), Path(chapter).stem)):
                    output = translate_chapter(chapter, target_lang, str(output_dir),
                                              args.fragment_size, recover=args.recover,
                                              client=args.client)
                translated.append(output)
            except (Exception, SystemExit) as e:
                # translate_chapter() exits once it has printed why it stopped
                if not isinstance(e, SystemExit):
                    print(f"ERROR translating {chapter}: {e}", file=sys.stderr)
                without = " and without --clear-cache" if args.clear_cache else ""
                print(f"Stopping. To go on, run the same command with --start-from {Path(chapter).name} --recover "
                      f"at its end{without}.", file=sys.stderr)
                sys.exit(1)

        print(f"\n{'='*60}", file=sys.stderr)
        print(f"Translation complete: {len(translated)} chapters", file=sys.stderr)
        print(f"Output directory: {output_dir}", file=sys.stderr)
        print(f"{'='*60}", file=sys.stderr)

    else:
        with only_run_of(get_cache_dir(str(output_dir), Path(chapters[0]).stem)):
            translate_chapter(chapters[0], target_lang, str(output_dir),
                              args.fragment_size, recover=args.recover, client=args.client)


if __name__ == "__main__":
    main()
