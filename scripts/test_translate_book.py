#!/usr/bin/env python3
"""
Tests for translate_book.py
"""

import json
import shlex
import sys
import threading
import warnings
from concurrent.futures import ThreadPoolExecutor

import pytest
from pathlib import Path
from translate_book import (
    split_into_fragments,
    split_at_paragraphs,
    normalize_language,
    create_translation_prompt,
    extract_fingerprints,
    fix_section_label_formatting,
    validate_fingerprints,
    check_generated_translations,
    generated_translation_files,
    load_cached_fragments,
    load_manifest,
    main,
    locked,
    only_run_of,
    save_fragment_to_cache,
    send_prompt,
    sha256_of,
    show_cache_status,
    translate_chapter,
    write_generated_translation,
    write_whole,
    DEFAULT_FRAGMENT_SIZE,
    GENERATED_MANIFEST,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestNormalizeLanguage:
    def test_polish_variations(self):
        assert normalize_language("polish") == "Polish"
        assert normalize_language("Polish") == "Polish"
        assert normalize_language("POLISH") == "Polish"
        assert normalize_language("pl") == "Polish"
        assert normalize_language("PL") == "Polish"

    def test_other_languages(self):
        assert normalize_language("german") == "German"
        assert normalize_language("de") == "German"
        assert normalize_language("french") == "French"
        assert normalize_language("fr") == "French"

    def test_unknown_language_passthrough(self):
        assert normalize_language("Klingon") == "Klingon"
        assert normalize_language("  Elvish  ") == "Elvish"


class TestSplitAtParagraphs:
    def test_simple_split(self):
        content = "Paragraph one.\n\nParagraph two.\n\nParagraph three."
        fragments = split_at_paragraphs(content, max_size=30)
        assert len(fragments) >= 2
        assert all(len(f) <= 30 or f.count("\n\n") == 0 for f in fragments)

    def test_no_split_needed(self):
        content = "Short text."
        fragments = split_at_paragraphs(content, max_size=1000)
        assert len(fragments) == 1
        assert fragments[0] == "Short text."

    def test_preserves_content(self):
        content = "Para one.\n\nPara two.\n\nPara three."
        fragments = split_at_paragraphs(content, max_size=20)
        rejoined = "\n\n".join(fragments)
        # Content should be preserved (allowing for whitespace normalization)
        assert "Para one" in rejoined
        assert "Para two" in rejoined
        assert "Para three" in rejoined


class TestSplitIntoFragments:
    def test_respects_section_boundaries(self):
        content = r"""
\section{First Section}
Content of first section.

\section{Second Section}
Content of second section.
"""
        fragments = split_into_fragments(content, max_size=100)
        # Should split at section boundaries
        assert len(fragments) >= 1
        # Each fragment should be under max_size or be a single section
        for f in fragments:
            assert len(f) <= 100 or r"\section" in f

    def test_handles_subsections(self):
        content = r"""
\subsection{Sub One}
Text one.

\subsection{Sub Two}
Text two.
"""
        fragments = split_into_fragments(content, max_size=50)
        assert len(fragments) >= 1

    def test_a_header_stays_with_its_label_and_text(self):
        first = "\\section{One}\\label{sec:one}\n" + "a" * 50
        second = "\\subsection{Two}\\label{subsec:two}\n" + "b" * 60
        assert split_into_fragments(f"{first}\n\n{second}", max_size=100) == [first, second]

    def test_the_fragments_join_into_the_words_of_the_source(self):
        content = "a" * 60 + "\n\n" + "b" * 60 + "\n\n\\section{One}\\label{sec:one}\n" + "c" * 20
        assert "\n\n".join(split_into_fragments(content, max_size=100)).split() == content.split()

    def test_empty_content(self):
        fragments = split_into_fragments("", max_size=100)
        assert fragments == []

    def test_whitespace_only(self):
        fragments = split_into_fragments("   \n\n   ", max_size=100)
        assert fragments == []


class TestCreateTranslationPrompt:
    def test_polish_prompt_is_in_polish(self):
        prompt = create_translation_prompt("Test content", "Polish", 1, 5)
        assert "Przetłumacz" in prompt  # Polish word for "translate"
        assert "ZASADY" in prompt  # Polish word for "rules"
        assert "Fragment 1/5" in prompt

    def test_other_language_prompt_is_in_english(self):
        prompt = create_translation_prompt("Test content", "German", 2, 10)
        assert "Translate" in prompt
        assert "RULES" in prompt
        assert "Fragment 2/10" in prompt

    def test_content_included(self):
        content = "This is the LaTeX content to translate."
        prompt = create_translation_prompt(content, "Polish", 1, 1)
        assert content in prompt

    @pytest.mark.parametrize("language", ["Polish", "German"])
    @pytest.mark.parametrize("command", [
        "\\label{}", "\\ref{}", "\\hyperref[]", "\\cite{}", "\\href{}", "\\includegraphics{}"])
    def test_the_prompt_names_what_the_reply_is_refused_for(self, language, command):
        assert command in create_translation_prompt("Text", language, 1, 1)

    @pytest.mark.parametrize("language, alphabets", [
        ("Polish", ["greckim", "hebrajskim", "koptyjskim", "ormiańskim", "gruzińskim"]),
        ("German", ["Greek", "Hebrew", "Coptic", "Armenian", "Georgian"]),
    ])
    def test_the_prompt_names_every_alphabet_whose_words_are_kept(self, language, alphabets):
        prompt = create_translation_prompt("Text", language, 1, 1)
        assert [alphabet for alphabet in alphabets if alphabet not in prompt] == []


class TestValidateFingerprints:
    ENGLISH = "The map of the ἐκκλησίαι. The ἐκκλησίαι were Greek (πόλις)."
    CITING = "Text \\cite[line 3]{key:a}, again \\cite[line 3]{key:a} and \\cite[12.4]{key:a, key:b}."

    def _errors(self, polish, english=ENGLISH):
        return validate_fingerprints(extract_fingerprints(english), extract_fingerprints(polish))[1]

    def test_a_greek_word_that_opens_the_translated_sentence_takes_a_capital(self):
        assert self._errors("Mapa ἐκκλησίαι. Ἐκκλησίαι były greckie (πόλις).") == []

    def test_a_greek_word_the_translation_dropped_is_refused(self):
        assert self._errors("Mapa ἐκκλησίαι. Ἐκκλησίαι były greckie.") == [
            "foreign words: missing ['πόλις'], added []"]

    def test_a_greek_word_put_in_place_of_another_is_refused(self):
        assert self._errors("Mapa ἐκκλησίαι. Ἐκκλησίαι były greckie (πόλεμος).") == [
            "foreign words: missing ['πόλις'], added ['πόλεμος']"]

    @pytest.mark.parametrize("english, translated, errors", [
        ("\\begin{quote}Text\\end{quote}", "\\begin{quote}Tekst", ["end{quote}: 1→0"]),
        ("\\end{quote}", "\\end{cytat}", ["end{cytat}: 0→1", "end{quote}: 1→0"]),
        ("\\paragraph{One} Text", "Tekst", ["paragraph: 1→0"]),
        ("Text\\\\Second", "Tekst\\\\Druga", []),
    ])
    def test_every_command_stands_as_often_as_in_the_english(self, english, translated, errors):
        assert validate_fingerprints(extract_fingerprints(english), extract_fingerprints(translated))[1] == errors

    @pytest.mark.parametrize("header", [
        "\\section{One}",
        "\\subsection{\\texorpdfstring{After \\ldots{} (Mark 13:24)}{After}}",
    ])
    def test_a_label_on_a_line_of_its_own_goes_back_to_its_header(self, header):
        assert fix_section_label_formatting(f"{header}\n\n\\label{{sec:one}}") == f"{header}\\label{{sec:one}}"

    def test_a_reference_that_points_elsewhere_is_refused(self):
        english, translated = "\\ref{sec:a}, \\ref{sec:a}, \\ref{sec:b}", "\\ref{sec:a}, \\ref{sec:b}, \\ref{sec:b}"
        assert validate_fingerprints(extract_fingerprints(english), extract_fingerprints(translated))[1] == [
            "refs: missing ['sec:a'], added ['sec:b']"]

    def test_a_link_to_another_label_is_refused(self):
        english = "\\hyperref[par:the-tomb]{the tomb}"
        assert self._errors("\\hyperref[par:grób]{grób}", english) == [
            "refs: missing ['par:the-tomb'], added ['par:grób']"]

    def test_a_greek_word_that_stands_twice_is_kept_twice(self):
        assert self._errors("Mapa ἐκκλησίαι. Były greckie (πόλις).") == [
            "foreign words: missing ['ἐκκλησίαι'], added []"]

    @pytest.mark.parametrize("english, translated, errors", [
        ("opens on \\coptic{ⲁ}", "zaczyna się od \\coptic{a}", ["foreign words: missing ['ⲁ'], added []"]),
        ("Armenian շինարար", "ormiańskie szinarar", ["foreign words: missing ['շինարար'], added []"]),
        ("Georgian მშენებელი", "gruzińskie მშენებელ", [
            "foreign words: missing ['მშენებელი'], added ['მშენებელ']"]),
        ("the letter Χ and שלום", "litera X i שלום", ["foreign words: missing ['χ'], added []"]),
        ("\\emph{xšāyaθiya}", "\\emph{xszajathija}", []),
        ("The carpenter", "Плотник", []),
    ])
    def test_words_in_other_letters_are_kept_and_transliterations_may_change(self, english, translated, errors):
        assert self._errors(translated, english) == errors

    def test_the_words_around_a_cited_passage_may_be_translated(self):
        polish = self.CITING.replace("line 3", "wiersz 3")
        assert self._errors(polish, self.CITING) == []

    @pytest.mark.parametrize("kept, translated, error", [
        (", again \\cite[line 3]{key:a}", "", "cites: missing ['key:a [3]'], added []"),
        ("[12.4]{key:a, key:b}", "[12.4]{key:a}", "cites: missing ['key:b [12 4]'], added []"),
        ("[12.4]{key:a, key:b}", "[12.5]{key:a, key:b}",
         "cites: missing ['key:a [12 4]', 'key:b [12 4]'], added ['key:a [12 5]', 'key:b [12 5]']"),
        ("[12.4]{key:a, key:b}", "{key:a, key:b}",
         "cites: missing ['key:a [12 4]', 'key:b [12 4]'], added ['key:a []', 'key:b []']"),
        ("Text", "Text \\cite[7]{key:b}", "cites: missing [], added ['key:b [7]']"),
    ])
    def test_a_citation_the_translation_dropped_changed_or_added_is_refused(self, kept, translated, error):
        assert self._errors(self.CITING.replace(kept, translated), self.CITING) == [error]


class TestOutputDirectoryLogic:
    """Test the output directory path construction logic."""

    def test_no_double_language_suffix(self):
        """When output_dir already ends with language, don't append again."""
        # This tests the bug that was fixed
        output_dir = "translations/polish"
        target_lang = "polish"

        # Simulate the fixed logic from translate_book.py line 304-307
        from pathlib import Path
        result = Path(output_dir)
        if not output_dir.lower().endswith(target_lang.lower()):
            result = result / target_lang.lower()

        # Should NOT be translations/polish/polish
        assert str(result) == "translations/polish"
        assert "polish/polish" not in str(result)

    def test_appends_language_when_needed(self):
        """When output_dir doesn't end with language, append it."""
        output_dir = "translations"
        target_lang = "polish"

        from pathlib import Path
        result = Path(output_dir)
        if not output_dir.lower().endswith(target_lang.lower()):
            result = result / target_lang.lower()

        assert str(result) == "translations/polish"

    def test_case_insensitive_check(self):
        """Language suffix check should be case insensitive."""
        output_dir = "translations/Polish"
        target_lang = "polish"

        from pathlib import Path
        result = Path(output_dir)
        if not output_dir.lower().endswith(target_lang.lower()):
            result = result / target_lang.lower()

        # Should recognize Polish == polish
        assert str(result) == "translations/Polish"


GITATTRIBUTES = (
    "translations/*/preface_*.tex linguist-generated=true\n"
    "translations/*/chapter*_*.tex linguist-generated=true\n"
    "translations/*/epilogue_*.tex linguist-generated=true\n"
)
SOURCE = "\\section{One}\\label{sec:one}\nText \\cite{key:a} and \\ref{sec:two}.\n"
TRANSLATION = "\\section{Jeden}\\label{sec:one}\nTekst \\cite{key:a} i \\ref{sec:two}.\n"


def _repo(tmp_path):
    (tmp_path / ".gitattributes").write_text(GITATTRIBUTES, encoding="utf-8")
    (tmp_path / "chapter1.tex").write_text(SOURCE, encoding="utf-8")
    out = tmp_path / "translations" / "polish"
    out.mkdir(parents=True)
    (out / "manuscript_po.tex").write_text("hand authored master\n", encoding="utf-8")
    return tmp_path, out


def _written_by_the_script(tmp_path, text=TRANSLATION):
    root, out = _repo(tmp_path)
    target = out / "chapter1_po.tex"
    source = root / "chapter1.tex"
    write_generated_translation(target, text, source, sha256_of(source))
    return root, out, target


class TestGeneratedTranslationsAreHeldToTheirManifest:
    def test_the_committed_generated_translations_match_their_manifest(self):
        result = check_generated_translations(REPO_ROOT)
        assert result.problems == []
        for line in result.unverified:
            warnings.warn(line)

    def test_the_gitattributes_patterns_select_the_generated_files_and_leave_the_master_out(self):
        rel = [p.relative_to(REPO_ROOT).as_posix() for p in generated_translation_files(REPO_ROOT)]
        assert "translations/polish/chapter4_po.tex" in rel
        assert "translations/polish/preface_po.tex" in rel
        assert "translations/polish/epilogue_po.tex" in rel
        assert "translations/polish/manuscript_po.tex" not in rel
        assert "translations/README.md" not in rel
        assert "translations/polish/" + GENERATED_MANIFEST not in rel

    def test_a_file_the_script_wrote_passes(self, tmp_path):
        root, out, target = _written_by_the_script(tmp_path)
        entry = json.loads((out / GENERATED_MANIFEST).read_text(encoding="utf-8"))["chapter1_po.tex"]
        assert entry["source"] == "chapter1.tex"
        assert entry["written_by"] == "scripts/translate_book.py"
        assert check_generated_translations(root) == ([], [])

    def test_a_line_changed_by_hand_after_the_script_wrote_the_file_fails(self, tmp_path):
        root, out, target = _written_by_the_script(tmp_path)
        target.write_text(TRANSLATION.replace("Tekst", "Inny tekst"), encoding="utf-8")
        problems = check_generated_translations(root).problems
        assert len(problems) == 1
        assert problems[0].startswith("translations/polish/chapter1_po.tex: sha256 ")
        assert "rerun the script instead of editing the file" in problems[0]

    def test_a_generated_file_with_no_manifest_entry_fails(self, tmp_path):
        root, out = _repo(tmp_path)
        (out / "chapter1_po.tex").write_text(TRANSLATION, encoding="utf-8")
        problems = check_generated_translations(root).problems
        assert problems == [
            "translations/polish/chapter1_po.tex: no entry in translations/polish/" + GENERATED_MANIFEST
            + "; a generated translation is written by scripts/translate_book.py, which records it"
        ]

    def test_a_manifest_entry_whose_file_is_gone_fails(self, tmp_path):
        root, out, target = _written_by_the_script(tmp_path)
        target.unlink()
        assert check_generated_translations(root).problems == [
            "translations/polish/chapter1_po.tex: recorded in " + GENERATED_MANIFEST + " but not present"
        ]

    def test_a_translation_missing_a_cite_of_its_unchanged_source_fails(self, tmp_path):
        root, out, target = _written_by_the_script(tmp_path, TRANSLATION.replace(" \\cite{key:a}", ""))
        assert check_generated_translations(root).problems == [
            "translations/polish/chapter1_po.tex: cites: missing ['key:a'] against chapter1.tex"
        ]

    def test_a_source_changed_after_the_translation_was_written_is_reported_unverified(self, tmp_path):
        root, out, target = _written_by_the_script(tmp_path)
        (root / "chapter1.tex").write_text(SOURCE + "New sentence \\cite{key:b}.\n", encoding="utf-8")
        assert check_generated_translations(root) == ([], [
            "translations/polish/chapter1_po.tex: identifiers against chapter1.tex unverified; the source changed "
            "after the translation was written, so the comparison waits for a rerun of scripts/translate_book.py"
        ])

    def test_an_entry_with_no_source_sha256_is_reported_unverified(self, tmp_path):
        root, out, target = _written_by_the_script(tmp_path, TRANSLATION.replace(" \\cite{key:a}", ""))
        manifest = json.loads((out / GENERATED_MANIFEST).read_text(encoding="utf-8"))
        manifest["chapter1_po.tex"]["source_sha256"] = None
        (out / GENERATED_MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
        assert check_generated_translations(root) == ([], [
            "translations/polish/chapter1_po.tex: identifiers against chapter1.tex unverified; the entry in "
            "translations/polish/" + GENERATED_MANIFEST + " records no source sha256, so a rerun of "
            "scripts/translate_book.py makes the comparison possible"
        ])

    def test_the_hand_authored_master_is_outside_the_check(self, tmp_path):
        root, out, target = _written_by_the_script(tmp_path)
        (out / "manuscript_po.tex").write_text("edited master\n", encoding="utf-8")
        assert check_generated_translations(root) == ([], [])


CHAPTER = (
    "\\section{One}\\label{sec:one}\nText \\cite{key:a} of one.\n\n"
    "\\section{Two}\\label{sec:two}\nText of two.\n\n"
    "\\section{Three}\\label{sec:three}\nText of three.\n\n"
    "\\includegraphics[width=1cm]{assets/map}\n"
)
FRAGMENT_SIZE = 95  # one section of CHAPTER to a fragment

STAND_IN_CLIENT = r"""#!{python}
import re, sys
from pathlib import Path
home = Path({home!r})
fragment = re.split(r"Fragment \d+/\d+:\n\n", sys.stdin.read())[1]
section = re.search(r"section{{(\w+)}}", fragment).group(1)
with open(home / "sent", "a") as log:
    print(section, file=log)
if (home / "refuse").exists() and (home / "refuse").read_text() == section:
    sys.exit("usage limit reached")
print("```latex\n" + fragment.replace("Text", "Tekst") + "\n```")
"""


@pytest.fixture
def book(tmp_path, monkeypatch):
    """A book of one chapter, on a machine whose only client is the stand-in, installed as `claude`."""
    monkeypatch.setattr("translate_book.time.sleep", lambda seconds: None)
    (tmp_path / ".gitattributes").write_text(GITATTRIBUTES, encoding="utf-8")
    (tmp_path / "chapter1.tex").write_text(CHAPTER, encoding="utf-8")
    client = tmp_path / "bin" / "claude"
    client.parent.mkdir()
    client.write_text(STAND_IN_CLIENT.format(python=sys.executable, home=str(tmp_path)), encoding="utf-8")
    client.chmod(0o755)
    monkeypatch.setenv("PATH", str(client.parent))
    return tmp_path


def _translate(book, **options):
    return Path(translate_chapter(str(book / "chapter1.tex"), "Polish", str(book / "translations" / "polish"),
                                  FRAGMENT_SIZE, **options))


def _sent(book):
    """The sections the client was sent since the last call."""
    log = book / "sent"
    sections = log.read_text().split() if log.exists() else []
    log.unlink(missing_ok=True)
    return sections


def _at_the_same_moment(action, items):
    """Call `action` on every item, each in a thread that waits until all of them are ready."""
    together = threading.Barrier(len(items))

    def act(item):
        together.wait()
        action(item)

    with ThreadPoolExecutor(len(items)) as pool:
        list(pool.map(act, items))


def test_a_write_that_fails_leaves_the_old_file_and_nothing_else(tmp_path):
    target = tmp_path / "chapter1_po.tex"
    write_whole(target, "Tekst.")
    with pytest.raises(UnicodeEncodeError):
        write_whole(target, "Nowy tekst \udc80")
    assert [(path, path.read_text(encoding="utf-8")) for path in tmp_path.iterdir()] == [(target, "Tekst.")]


class TestRunsAtTheSameMoment:
    ROUNDS = 20

    def test_fragments_saved_together_are_all_kept(self, tmp_path):
        sources = [f"Text {i}." for i in range(8)]
        for attempt in range(self.ROUNDS):
            cache = tmp_path / str(attempt)
            _at_the_same_moment(lambda i: save_fragment_to_cache(cache, i + 1, sources[i], sources[i]), range(8))
            assert load_cached_fragments(cache, sources) == sources

    def test_chapters_written_together_all_keep_their_entries(self, tmp_path):
        for attempt in range(self.ROUNDS):
            out = tmp_path / str(attempt)
            out.mkdir()
            names = [f"chapter{i}_po.tex" for i in range(8)]
            _at_the_same_moment(lambda name: write_generated_translation(out / name, "Tekst.", "chapter.tex", ""),
                                names)
            assert sorted(load_manifest(out)) == names

    def test_a_chapter_written_twice_together_keeps_the_entry_of_the_text_that_stays(self, tmp_path):
        target = tmp_path / "chapter1_po.tex"
        for attempt in range(self.ROUNDS):
            _at_the_same_moment(lambda text: write_generated_translation(target, text, "chapter1.tex", text),
                                [f"Tekst {i}." for i in range(8)])
            entry = load_manifest(tmp_path)[target.name]
            assert entry["source_sha256"] == target.read_text(encoding="utf-8")
            assert entry["sha256"] == sha256_of(target)


class TestTranslateChapter:
    def test_a_run_sends_each_fragment_and_writes_a_file_that_passes_the_check(self, book):
        written = _translate(book)
        assert _sent(book) == ["One", "Two", "Three"]
        assert written.name == "chapter1_po.tex"
        assert written.read_text(encoding="utf-8").count("Tekst") == 3
        assert check_generated_translations(book) == ([], [])

    @pytest.mark.parametrize("usual, unusual, opening", [
        ("```latex", "Tak:\\n```tex", "Tekst"),
        ("Tekst", "```Tekst' of'", "```Tekst' of'"),
    ])
    def test_the_whole_text_between_the_marks_is_kept_and_nothing_else(self, book, usual, unusual, opening):
        client = book / "bin" / "claude"
        client.write_text(client.read_text(encoding="utf-8").replace(usual, unusual), encoding="utf-8")
        text = _translate(book).read_text(encoding="utf-8")
        assert text.startswith("\\section{One}\\label{sec:one}\n" + opening + " \\cite{key:a} of one.\n")

    def test_an_image_path_reaches_the_image_from_the_translations_directory(self, book):
        text = _translate(book).read_text(encoding="utf-8")
        assert "\\includegraphics[width=1cm]{../../assets/map}" in text

    def test_another_client_can_be_named(self, book, monkeypatch):
        client = shlex.join([sys.executable, str(book / "bin" / "claude")])
        monkeypatch.setenv("PATH", "")
        _translate(book, client=client)
        assert _sent(book) == ["One", "Two", "Three"]

    @pytest.mark.parametrize("client, reason", [
        ("no-such-client", "No such file or directory"),
        ("{book}/chapter1.tex", "Permission denied"),
    ])
    def test_a_client_that_does_not_start_is_named_with_the_reason_and_the_remedy(self, book, capsys,
                                                                                 client, reason):
        client = client.format(book=book)
        with pytest.raises(SystemExit) as stopped:
            _translate(book, client=f"{client} -p")
        assert stopped.value.code == 1
        assert (f"`{client}` did not start ({reason}); install it, give its full path, or name another client "
                "with --client") in capsys.readouterr().err

    @pytest.mark.parametrize("program, reason", [
        ("import time; time.sleep(60)", "gave no reply within 0.1 seconds"),
        ("", "printed an empty reply"),
        ("print('```latex\\nTekst')", "so it was cut off or is no translation"),
        ("print('You have reached your limit.')", "so it was cut off or is no translation"),
        ("print('```latex Tekst.\\nTekst\\n```')", "so it was cut off or is no translation"),
        ("import sys; sys.stdout.buffer.write(b'Tre\\xb6\\xe6')", "printed a reply that is not UTF-8 text"),
    ])
    def test_a_client_that_gives_no_reply_stops_the_run_with_the_reason(self, book, monkeypatch, capsys,
                                                                       program, reason):
        monkeypatch.setattr("translate_book.SEND_TIMEOUT_SECONDS", 0.1 if "sleep" in program else 60)
        with pytest.raises(SystemExit) as stopped:
            _translate(book, client=shlex.join([sys.executable, "-c", program]))
        assert stopped.value.code == 1
        assert reason in capsys.readouterr().err
        assert not (book / "translations" / "polish" / "chapter1_po.tex").exists()

    def test_a_run_the_client_stopped_goes_on_from_the_fragments_it_finished(self, book, capsys):
        (book / "refuse").write_text("Two")
        with pytest.raises(SystemExit) as stopped:
            _translate(book)
        assert stopped.value.code == 1
        assert "usage limit reached" in capsys.readouterr().err
        assert not (book / "translations" / "polish" / "chapter1_po.tex").exists()
        assert _sent(book) == ["One", "Two"]

        (book / "refuse").unlink()
        _translate(book, recover=True)
        assert _sent(book) == ["Two", "Three"]
        assert check_generated_translations(book) == ([], [])

    def test_a_finished_fragment_whose_english_changed_by_a_word_is_sent_again(self, book, capsys):
        (book / "refuse").write_text("Three")
        with pytest.raises(SystemExit):
            _translate(book)
        assert _sent(book) == ["One", "Two", "Three"]

        (book / "refuse").unlink()
        (book / "chapter1.tex").write_text(CHAPTER.replace("of two", "of 2"), encoding="utf-8")
        show_cache_status(str(book / "chapter1.tex"), str(book / "translations" / "polish"), FRAGMENT_SIZE)
        assert "Summary: 1 OK, 0 invalid, 2 missing" in capsys.readouterr().err
        assert "of 2" in _translate(book, recover=True).read_text(encoding="utf-8")
        assert _sent(book) == ["Two", "Three"]

    def test_the_status_of_english_with_windows_line_ends_counts_what_a_run_finished(self, book, capsys):
        (book / "chapter1.tex").write_bytes(CHAPTER.replace("\n", "\r\n").encode())
        (book / "refuse").write_text("Three")
        with pytest.raises(SystemExit):
            _translate(book)
        show_cache_status(str(book / "chapter1.tex"), str(book / "translations" / "polish"), FRAGMENT_SIZE)
        assert "Summary: 2 OK, 0 invalid, 1 missing" in capsys.readouterr().err

    def test_a_finished_fragment_is_kept_when_a_new_section_moves_it(self, book):
        (book / "refuse").write_text("Three")
        with pytest.raises(SystemExit):
            _translate(book)
        assert _sent(book) == ["One", "Two", "Three"]

        (book / "refuse").unlink()
        new = "\\section{New}\\label{sec:new}\nText of a section that takes a fragment for itself.\n\n"
        (book / "chapter1.tex").write_text(new + CHAPTER, encoding="utf-8")
        _translate(book, recover=True)
        assert _sent(book) == ["New", "Three"]

    def test_a_translation_of_english_that_was_edited_during_the_run_is_reported_unverified(self, book, monkeypatch):
        def edit_the_english_then_send(prompt, client):
            (book / "chapter1.tex").write_text(CHAPTER + "\nA later sentence.\n", encoding="utf-8")
            return send_prompt(prompt, client)

        monkeypatch.setattr("translate_book.send_prompt", edit_the_english_then_send)
        _translate(book)
        problems, unverified = check_generated_translations(book)
        assert problems == []
        assert len(unverified) == 1 and "the source changed after the translation was written" in unverified[0]

    def test_a_run_kept_from_writing_stops_and_recover_writes_what_it_finished(self, book, monkeypatch, capsys):
        monkeypatch.setattr("translate_book.LOCK_TIMEOUT_SECONDS", 0.1)
        out = book / "translations" / "polish"
        out.mkdir(parents=True)
        with locked(out), pytest.raises(SystemExit) as stopped:
            _translate(book)
        assert stopped.value.code == 1
        assert f"another run has held {out} for more than 0.1 seconds" in capsys.readouterr().err
        assert not (out / "chapter1_po.tex").exists()
        assert _sent(book) == ["One", "Two", "Three"]

        _translate(book, recover=True)
        assert _sent(book) == []
        assert check_generated_translations(book) == ([], [])

    @pytest.mark.parametrize("option, said", [
        ("--status", "Summary: 1 OK, 0 invalid, 2 missing"),
        ("--clear-cache", "Cache cleared."),
    ])
    def test_asking_about_the_cache_of_all_chapters_translates_none(self, book, monkeypatch, capsys, option, said):
        written = _translate(book)
        before = written.read_text(encoding="utf-8")
        (book / "refuse").write_text("Two")
        with pytest.raises(SystemExit):
            _translate(book)
        (book / "refuse").unlink()
        _sent(book)

        monkeypatch.setattr("translate_book.__file__", str(book / "scripts" / "translate_book.py"))
        monkeypatch.setattr(sys, "argv", ["translate_book.py", "--all", "--lang", "polish", option,
                                          "--fragment-size", str(FRAGMENT_SIZE)])
        with pytest.raises(SystemExit) as stopped:
            main()
        assert stopped.value.code == 0
        assert said in capsys.readouterr().err
        assert _sent(book) == []
        assert written.read_text(encoding="utf-8") == before
        assert (book / "translations" / "polish" / ".fragments" / "chapter1").exists() == (option == "--status")

    @pytest.mark.parametrize("options", [["chapter1.tex"], ["--all"], ["--all", "--clear-cache"]])
    def test_a_second_run_of_a_chapter_leaves_the_fragments_of_the_first(self, book, monkeypatch, capsys, options):
        (book / "refuse").write_text("Two")
        with pytest.raises(SystemExit):
            _translate(book)
        (book / "refuse").unlink()
        _sent(book)
        finished = book / "translations" / "polish" / ".fragments" / "chapter1"
        before = sorted(finished.iterdir())

        monkeypatch.setattr("translate_book.LOCK_TIMEOUT_SECONDS", 0.1)
        monkeypatch.setattr("translate_book.__file__", str(book / "scripts" / "translate_book.py"))
        monkeypatch.setattr(sys, "argv", ["translate_book.py", "--lang", "polish", *options])
        with only_run_of(finished), pytest.raises(SystemExit) as stopped:
            main()
        assert stopped.value.code == 1
        assert "Another run is translating chapter1 into" in capsys.readouterr().err
        assert _sent(book) == []
        assert sorted(finished.iterdir()) == before != []

    @pytest.mark.parametrize("options, advice", [
        ([], "with --start-from chapter2.tex --recover at its end."),
        (["--clear-cache", "--recover"],
         "with --start-from chapter2.tex --recover at its end and without --clear-cache."),
    ])
    def test_a_run_of_all_chapters_that_stops_names_the_chapter_to_start_from(self, book, monkeypatch, capsys,
                                                                              options, advice):
        (book / "chapter2.tex").write_text(CHAPTER.replace("{Two}", "{Second}"), encoding="utf-8")
        (book / "refuse").write_text("Second")
        monkeypatch.setattr("translate_book.__file__", str(book / "scripts" / "translate_book.py"))
        monkeypatch.setattr(sys, "argv", ["translate_book.py", "--all", "--lang", "polish",
                                          "--fragment-size", str(FRAGMENT_SIZE), *options])
        with pytest.raises(SystemExit) as stopped:
            main()
        assert stopped.value.code == 1
        assert f"run the same command {advice}" in capsys.readouterr().err

    @pytest.mark.parametrize("options, status, reason", [
        (["--all", "--client", ""], 2, "--client names no command"),
        (["--all", "--client", "claude -p 'open"], 2, "--client cannot be read as a command: No closing quotation"),
        (["--all", "--start-from", "chaptr5"], 2, "--start-from names no chapter: chaptr5"),
        (["chaptr1.tex"], 1, "ERROR: File not found: "),
    ])
    def test_a_mistyped_option_or_file_is_refused_before_anything_is_written_or_cleared(
            self, book, monkeypatch, capsys, options, status, reason):
        finished = book / "translations" / "polish" / ".fragments" / "chapter1" / "fragment.tex"
        finished.parent.mkdir(parents=True)
        finished.touch()
        monkeypatch.setattr("translate_book.__file__", str(book / "scripts" / "translate_book.py"))
        monkeypatch.setattr(sys, "argv", ["translate_book.py", "--lang", "polish", "--clear-cache", *options])
        with pytest.raises(SystemExit) as stopped:
            main()
        assert stopped.value.code == status
        assert reason in capsys.readouterr().err
        assert [path for path in (book / "translations").rglob("*") if path.is_file()] == [finished]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
