"""Tests for the manuscript prose-deletion check."""

from __future__ import annotations

import pathlib
import subprocess
import sys

import pytest

import check_prose_deletions
from check_prose_deletions import (
    normalize,
    parse_declared_moves,
    parse_removals,
    removed_prose_lines,
    unaccounted_lines,
)

SCRIPT = pathlib.Path(__file__).resolve().parent / "check_prose_deletions.py"

PURE_ADDITION = """\
diff --git a/chapter2.tex b/chapter2.tex
--- a/chapter2.tex
+++ b/chapter2.tex
@@ -3,0 +4 @@ context
+Frankincense is the priestly offering.
"""

PLAIN_DELETION = """\
diff --git a/chapter2.tex b/chapter2.tex
--- a/chapter2.tex
+++ b/chapter2.tex
@@ -2 +1,0 @@ context
-The guard carried myrrh.
"""

NET_POSITIVE_REWORK = """\
diff --git a/chapter2.tex b/chapter2.tex
--- a/chapter2.tex
+++ b/chapter2.tex
@@ -2 +2,3 @@ context
-The guard carried myrrh.
+Gold belongs to the treasury.
+Incense belongs to the altar.
+Myrrh anoints the king.
"""

MULTI_FILE = """\
diff --git a/chapter2.tex b/chapter2.tex
--- a/chapter2.tex
+++ b/chapter2.tex
@@ -2 +1,0 @@ context
-The guard carried myrrh.
diff --git a/preface.tex b/preface.tex
--- a/preface.tex
+++ b/preface.tex
@@ -5 +4,0 @@ context
-This book argues for a Greco-Christian reading.
"""

WHITESPACE_ONLY = """\
diff --git a/chapter2.tex b/chapter2.tex
--- a/chapter2.tex
+++ b/chapter2.tex
@@ -2 +1,0 @@ context
-
"""


CITE_ADDED = """\
diff --git a/chapter2.tex b/chapter2.tex
--- a/chapter2.tex
+++ b/chapter2.tex
@@ -2 +2 @@ context
-Demosthenes employed them in political speeches.
+Demosthenes employed them in political speeches \\cite[2.10]{demosthenes:olynthiac2}.
"""

CITE_ADDED_WORD_DROPPED = """\
diff --git a/chapter2.tex b/chapter2.tex
--- a/chapter2.tex
+++ b/chapter2.tex
@@ -2 +2 @@ context
-Demosthenes employed them in political speeches.
+Demosthenes employed them in speeches \\cite[2.10]{demosthenes:olynthiac2}.
"""

SAME_WORDS_IN_ANOTHER_FILE = """\
diff --git a/chapter2.tex b/chapter2.tex
--- a/chapter2.tex
+++ b/chapter2.tex
@@ -2 +1,0 @@ context
-The guard carried myrrh.
diff --git a/chapter3.tex b/chapter3.tex
--- a/chapter3.tex
+++ b/chapter3.tex
@@ -3,0 +4 @@ context
+The guard carried myrrh.
"""

DUPLICATE_DELETED_TWICE = """\
diff --git a/chapter2.tex b/chapter2.tex
--- a/chapter2.tex
+++ b/chapter2.tex
@@ -2,2 +2 @@ context
-The guard carried myrrh.
-The guard carried myrrh.
+The guard carried myrrh \\cite{matthew}.
"""


FILE_DELETED = """\
diff --git a/epilogue.tex b/epilogue.tex
deleted file mode 100644
--- a/epilogue.tex
+++ /dev/null
@@ -1 +0,0 @@
-The guard carried myrrh.
"""

DASH_LEADING_LINES = """\
diff --git a/chapter2.tex b/chapter2.tex
--- a/chapter2.tex
+++ b/chapter2.tex
@@ -2,2 +2 @@ context
--- the guard carried myrrh.
-++ a second line.
+Gold belongs to the treasury.
"""


def test_a_deleted_file_reports_its_lines_under_its_own_name() -> None:
    assert parse_removals(FILE_DELETED) == [("epilogue.tex", "The guard carried myrrh.")]


def test_a_removed_line_starting_with_dashes_is_not_read_as_a_header() -> None:
    assert parse_removals(DASH_LEADING_LINES) == [
        ("chapter2.tex", "-- the guard carried myrrh."),
        ("chapter2.tex", "++ a second line."),
    ]


def test_adding_a_citation_to_a_line_removes_no_prose() -> None:
    assert parse_removals(CITE_ADDED) == []


def test_a_word_dropped_beside_an_added_citation_is_reported() -> None:
    assert parse_removals(CITE_ADDED_WORD_DROPPED) == [
        ("chapter2.tex", "Demosthenes employed them in political speeches.")
    ]


def test_a_line_returning_in_another_file_is_still_reported() -> None:
    assert parse_removals(SAME_WORDS_IN_ANOTHER_FILE) == [
        ("chapter2.tex", "The guard carried myrrh.")
    ]


def test_one_added_line_answers_for_one_removed_line() -> None:
    assert parse_removals(DUPLICATE_DELETED_TWICE) == [
        ("chapter2.tex", "The guard carried myrrh.")
    ]


def test_pure_addition_reports_nothing() -> None:
    assert parse_removals(PURE_ADDITION) == []


def test_deletion_is_reported() -> None:
    assert parse_removals(PLAIN_DELETION) == [
        ("chapter2.tex", "The guard carried myrrh.")
    ]


def test_deletion_hidden_among_insertions_is_still_reported() -> None:
    assert parse_removals(NET_POSITIVE_REWORK) == [
        ("chapter2.tex", "The guard carried myrrh.")
    ]


def test_removals_are_attributed_to_their_own_file() -> None:
    assert parse_removals(MULTI_FILE) == [
        ("chapter2.tex", "The guard carried myrrh."),
        ("preface.tex", "This book argues for a Greco-Christian reading."),
    ]


def test_blank_line_removal_is_not_prose() -> None:
    assert parse_removals(WHITESPACE_ONLY) == []


def test_removed_prose_lines_diffs_the_manuscript_against_base(monkeypatch) -> None:
    captured: dict = {}

    def fake_run(cmd, **kwargs):
        captured["cmd"] = cmd
        captured["kwargs"] = kwargs
        return subprocess.CompletedProcess(cmd, 0, stdout=PLAIN_DELETION, stderr="")

    monkeypatch.setattr(check_prose_deletions.subprocess, "run", fake_run)

    assert removed_prose_lines("origin/main") == [
        ("chapter2.tex", "The guard carried myrrh.")
    ]
    assert captured["cmd"] == [
        "git",
        "diff",
        "--unified=0",
        "origin/main...HEAD",
        "--",
        "chapter*.tex",
        "preface.tex",
        "epilogue.tex",
    ]
    # Without check=True a failed git call yields empty stdout, which would read
    # as "no prose removed" -- the false negative this script exists to prevent.
    assert captured["kwargs"]["check"] is True


def test_removed_prose_lines_surfaces_a_git_failure(monkeypatch) -> None:
    def fake_run(cmd, **kwargs):
        raise subprocess.CalledProcessError(128, cmd, stderr="bad revision")

    monkeypatch.setattr(check_prose_deletions.subprocess, "run", fake_run)

    with pytest.raises(subprocess.CalledProcessError):
        removed_prose_lines("no-such-ref")


def _git(repo: pathlib.Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def test_script_reports_a_removal_from_a_real_repository(tmp_path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    # Name the branch explicitly so the fixture does not depend on whatever
    # init.defaultBranch the surrounding environment happens to configure.
    _git(repo, "init", "-q", "-b", "feat/fixture", ".")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")

    chapter = repo / "chapter2.tex"
    chapter.write_text("The guard carried myrrh.\nGold belongs to the treasury.\n")
    _git(repo, "add", "chapter2.tex")
    _git(repo, "commit", "-qm", "chore: base")
    base = _git(repo, "rev-parse", "HEAD")

    # Net-positive rework: one line removed, two added, so the diffstat grows.
    chapter.write_text(
        "Gold belongs to the treasury.\n"
        "Incense belongs to the altar.\n"
        "Myrrh anoints the king.\n"
    )
    _git(repo, "add", "chapter2.tex")
    _git(repo, "commit", "-qm", "chore: rework")

    result = subprocess.run(
        [sys.executable, str(SCRIPT), base],
        cwd=repo,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 1
    assert "chapter2.tex: The guard carried myrrh." in result.stdout


REMOVED_WITH_CITE = (
    "chapter4.tex",
    "Although the oldest mention of Marcion is from Tertullian "
    "\\cite{tertullian:marcionem}, Tertullian himself gives credible "
    "attestation of Marcion in 140AD.",
)


def test_normalize_drops_citations_punctuation_and_case() -> None:
    assert normalize(REMOVED_WITH_CITE[1]) == (
        "although the oldest mention of marcion is from tertullian tertullian "
        "himself gives credible attestation of marcion in 140ad"
    )


def test_body_quoting_a_line_without_its_citation_accounts_for_it() -> None:
    body = (
        "Removed lines: (3) 'Although the oldest mention of Marcion is from "
        "Tertullian, Tertullian himself gives credible attestation of Marcion "
        "in 140AD.' carried at line 45.\n"
    )
    assert unaccounted_lines([REMOVED_WITH_CITE], body) == []


def test_body_naming_only_the_topic_leaves_the_line_unaccounted() -> None:
    body = "The Marcion sentence was folded into the reference column.\n"
    assert unaccounted_lines([REMOVED_WITH_CITE], body) == [REMOVED_WITH_CITE]


def test_a_quoted_prefix_does_not_account_for_the_whole_line() -> None:
    body = "'Although the oldest mention of Marcion is from Tertullian' went.\n"
    assert unaccounted_lines([REMOVED_WITH_CITE], body) == [REMOVED_WITH_CITE]


def test_script_with_body_file_refuses_only_unquoted_removals(tmp_path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "feat/fixture", ".")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")

    chapter = repo / "chapter2.tex"
    chapter.write_text(
        "The guard carried myrrh.\nGold belongs to the treasury.\n"
        "The king was anointed at Hebron.\n"
    )
    _git(repo, "add", "chapter2.tex")
    _git(repo, "commit", "-qm", "chore: base")
    base = _git(repo, "rev-parse", "HEAD")

    chapter.write_text("Gold belongs to the treasury.\nMyrrh anoints the king.\n")
    _git(repo, "add", "chapter2.tex")
    _git(repo, "commit", "-qm", "chore: rework")

    partial = tmp_path / "partial.md"
    partial.write_text("Removed: 'The guard carried myrrh.' folded into the myrrh line.\n")
    result = subprocess.run(
        [sys.executable, str(SCRIPT), base, "--body-file", str(partial)],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "1 of 2 prose line(s)" in result.stdout
    assert "chapter2.tex: The king was anointed at Hebron." in result.stdout
    assert "The guard carried myrrh." not in result.stdout.split("PR body.")[-1]

    complete = tmp_path / "complete.md"
    complete.write_text(
        "Removed: 'The guard carried myrrh.' folded into the myrrh line; "
        "'The king was anointed at Hebron.' moved to chapter 3 in this PR.\n"
    )
    result = subprocess.run(
        [sys.executable, str(SCRIPT), base, "--body-file", str(complete)],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "2 prose line(s) removed" in result.stdout


CROSS_FILE_CITE_ADDED = """\
diff --git a/chapter5.tex b/chapter5.tex
--- a/chapter5.tex
+++ b/chapter5.tex
@@ -10 +9,0 @@ context
-Demosthenes employed them in political speeches.
diff --git a/chapter3.tex b/chapter3.tex
--- a/chapter3.tex
+++ b/chapter3.tex
@@ -20,0 +21 @@ context
+Demosthenes employed them in political speeches \\cite[2.10]{demosthenes:olynthiac2}.
"""

CROSS_FILE_LOSSY_MOVE = """\
diff --git a/chapter5.tex b/chapter5.tex
--- a/chapter5.tex
+++ b/chapter5.tex
@@ -10 +9,0 @@ context
-Demosthenes employed them in political speeches.
diff --git a/chapter3.tex b/chapter3.tex
--- a/chapter3.tex
+++ b/chapter3.tex
@@ -20,0 +21 @@ context
+Demosthenes employed them in speeches.
"""

CROSS_FILE_DUPLICATE_DROPPED = """\
diff --git a/chapter2.tex b/chapter2.tex
--- a/chapter2.tex
+++ b/chapter2.tex
@@ -2,2 +1,0 @@ context
-The guard carried myrrh.
-The guard carried myrrh.
diff --git a/chapter3.tex b/chapter3.tex
--- a/chapter3.tex
+++ b/chapter3.tex
@@ -3,0 +4 @@ context
+The guard carried myrrh.
"""

SAME_FILE_PRECEDENCE = """\
diff --git a/chapter2.tex b/chapter2.tex
--- a/chapter2.tex
+++ b/chapter2.tex
@@ -2 +1,0 @@ context
-The guard carried myrrh.
diff --git a/chapter3.tex b/chapter3.tex
--- a/chapter3.tex
+++ b/chapter3.tex
@@ -4 +4 @@ context
-The guard carried myrrh.
+The guard carried myrrh \\cite{matthew}.
"""

CROSS_FILE_MULTI_TARGET = """\
diff --git a/chapter5.tex b/chapter5.tex
--- a/chapter5.tex
+++ b/chapter5.tex
@@ -2,2 +1,0 @@ context
-Gold belongs to the treasury.
-Incense belongs to the altar.
diff --git a/chapter2.tex b/chapter2.tex
--- a/chapter2.tex
+++ b/chapter2.tex
@@ -1,0 +2 @@ context
+Gold belongs to the treasury.
diff --git a/chapter3.tex b/chapter3.tex
--- a/chapter3.tex
+++ b/chapter3.tex
@@ -1,0 +2 @@ context
+Incense belongs to the altar.
"""


def test_parse_declared_moves_accepts_explicit_manuscript_declarations() -> None:
    body = (
        "Summary of reorganization:\n"
        "Move: chapter5.tex -> chapter3.tex\n"
        "- Moved: `preface.tex` → `chapter1.tex` — relocate overview\n"
        "* **Move:** chapter2.tex -> epilogue.tex.\n"
        "Move: chapter5.tex -> chapter3.tex (duplicate ignored)\n"
    )
    assert parse_declared_moves(body) == [
        ("chapter5.tex", "chapter3.tex"),
        ("preface.tex", "chapter1.tex"),
        ("chapter2.tex", "epilogue.tex"),
    ]


def test_parse_declared_moves_ignores_prose_self_moves_and_non_manuscript_paths() -> None:
    body = (
        "The king moved from chapter2.tex to chapter3.tex in this PR.\n"
        "Move: chapter2.tex -> chapter2.tex\n"
        "Move: ../chapter2.tex -> chapter3.tex\n"
        "Move: references.bib -> chapter3.tex\n"
        "Move: chapter2.tex -> chapter3.tex.bak\n"
        "Move: translations/polish/chapter2_po.tex -> chapter3.tex\n"
        "Move: notes.tex -> chapter3.tex\n"
    )
    assert parse_declared_moves(body) == []


def test_declared_cross_file_move_accounts_for_verbatim_lines() -> None:
    assert parse_removals(
        SAME_WORDS_IN_ANOTHER_FILE,
        declared_moves=[("chapter2.tex", "chapter3.tex")],
    ) == []
    assert parse_removals(
        CROSS_FILE_CITE_ADDED,
        declared_moves=[("chapter5.tex", "chapter3.tex")],
    ) == []


def test_declared_cross_file_move_rejects_wrong_direction_or_wrong_target() -> None:
    assert parse_removals(
        SAME_WORDS_IN_ANOTHER_FILE,
        declared_moves=[("chapter3.tex", "chapter2.tex")],
    ) == [("chapter2.tex", "The guard carried myrrh.")]
    assert parse_removals(
        SAME_WORDS_IN_ANOTHER_FILE,
        declared_moves=[("chapter2.tex", "chapter4.tex")],
    ) == [("chapter2.tex", "The guard carried myrrh.")]


def test_declared_cross_file_move_rejects_word_dropping_lossy_move() -> None:
    assert parse_removals(
        CROSS_FILE_LOSSY_MOVE,
        declared_moves=[("chapter5.tex", "chapter3.tex")],
    ) == [("chapter5.tex", "Demosthenes employed them in political speeches.")]


def test_declared_cross_file_move_conserves_duplicate_line_counts() -> None:
    assert parse_removals(
        CROSS_FILE_DUPLICATE_DROPPED,
        declared_moves=[("chapter2.tex", "chapter3.tex")],
    ) == [("chapter2.tex", "The guard carried myrrh.")]


def test_same_file_matches_are_deducted_before_cross_file_moves() -> None:
    assert parse_removals(
        SAME_FILE_PRECEDENCE,
        declared_moves=[("chapter2.tex", "chapter3.tex")],
    ) == [("chapter2.tex", "The guard carried myrrh.")]


def test_declared_cross_file_move_supports_multiple_targets_from_one_source() -> None:
    assert parse_removals(
        CROSS_FILE_MULTI_TARGET,
        declared_moves=[
            ("chapter5.tex", "chapter2.tex"),
            ("chapter5.tex", "chapter3.tex"),
        ],
    ) == []


def test_script_with_body_file_verifies_declared_cross_file_moves_end_to_end(
    tmp_path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "feat/fixture", ".")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")

    ch5 = repo / "chapter5.tex"
    ch3 = repo / "chapter3.tex"
    ch5.write_text(
        "The court chart belongs in the earlier discussion.\n"
        "Seven letters pass on succession and church administration.\n"
        "Paul remains in chapter five.\n"
    )
    ch3.write_text("Chapter three opens with royal vocabulary.\n")
    _git(repo, "add", "chapter5.tex", "chapter3.tex")
    _git(repo, "commit", "-qm", "chore: base")
    base = _git(repo, "rev-parse", "HEAD")

    ch5.write_text("Paul remains in chapter five.\n")
    ch3.write_text(
        "Chapter three opens with royal vocabulary.\n"
        "The court chart belongs in the earlier discussion.\n"
        "Seven letters pass on succession and church administration.\n"
    )
    _git(repo, "add", "chapter5.tex", "chapter3.tex")
    _git(repo, "commit", "-qm", "refactor: relocate court chart")

    no_body = subprocess.run(
        [sys.executable, str(SCRIPT), base],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    assert no_body.returncode == 1
    assert "Move: <source> -> <target>" in no_body.stdout

    undeclared = tmp_path / "undeclared.md"
    undeclared.write_text("Relocated the court-chart lines into chapter 3.\n")
    undeclared_res = subprocess.run(
        [sys.executable, str(SCRIPT), base, "--body-file", str(undeclared)],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    assert undeclared_res.returncode == 1
    assert "2 of 2 prose line(s)" in undeclared_res.stdout

    declared = tmp_path / "declared.md"
    declared.write_text(
        "Move: chapter5.tex -> chapter3.tex — relocate court-chart passage.\n"
    )
    declared_res = subprocess.run(
        [sys.executable, str(SCRIPT), base, "--body-file", str(declared)],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    assert declared_res.returncode == 0
    assert "each moved verbatim across files" in declared_res.stdout

    ch3.write_text(
        "Chapter three opens with royal vocabulary.\n"
        "The court chart belongs in the earlier discussion.\n"
        "Seven letters pass on church administration.\n"
    )
    _git(repo, "add", "chapter3.tex")
    _git(repo, "commit", "-qm", "refactor: shorten second moved line")

    lossy_res = subprocess.run(
        [sys.executable, str(SCRIPT), base, "--body-file", str(declared)],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    assert lossy_res.returncode == 1
    assert "1 of 2 prose line(s)" in lossy_res.stdout
    assert "Seven letters pass on succession and church administration." in lossy_res.stdout
    assert "The court chart belongs in the earlier discussion." not in lossy_res.stdout.split("PR body.")[-1]

    mixed = tmp_path / "mixed.md"
    mixed.write_text(
        "Move: chapter5.tex -> chapter3.tex — relocate court-chart passage.\n"
        "Removed: 'Seven letters pass on succession and church administration.' "
        "shortened by author agreement.\n"
    )
    mixed_res = subprocess.run(
        [sys.executable, str(SCRIPT), base, "--body-file", str(mixed)],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    assert mixed_res.returncode == 0
    assert "1 moved verbatim across files and 1 quoted in the PR body." in mixed_res.stdout

