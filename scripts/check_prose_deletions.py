#!/usr/bin/env python3
"""Report prose removed from manuscript files so deletions cannot pass unnoticed.

A manuscript claim the author cannot confirm stays in the book and becomes a
research question. The failure that motivated this check was
not a deliberate removal but a concealed one: deletions interleaved with
insertions inside a large rework left the diffstat reading as growth while a
section's thesis paragraph was gone. This prints every removed prose line so the
author must account for each one in the PR body. A line whose words return in
an added line of the same file, as when a citation is added to it, lost no prose
and is not printed. A line whose words move verbatim to another manuscript file
is accepted when the PR body declares the move (`Move: <source> -> <target>`)
and the target file carries a matching net-added line one-for-one.

Usage:
    python3 scripts/check_prose_deletions.py [base] [--body-file PATH]

Without --body-file: exits 1 when prose was removed, 0 otherwise, so the
author sees the list before writing the body. With --body-file: exits 1 only
for a removed line neither conserved by a declared cross-file move nor quoted
in the PR body, so a rework or reorganization that accounts for every removed
line passes and one that drops a line silently is refused. The tests workflow
runs the second form on every pull request with the pull request's body.
`base` defaults to origin/main.
"""

from __future__ import annotations

import argparse
from collections import Counter
from fnmatch import fnmatchcase
import re
import subprocess
import sys

MANUSCRIPT_GLOBS = ["chapter*.tex", "preface.tex", "epilogue.tex"]

_CITE = re.compile(r"\\cite[a-z]*(?:\[[^\]]*\])*\{[^}]*\}")
_NON_WORD = re.compile(r"[^0-9a-z]+")
_MOVE_LINE = re.compile(
    r"^\s*(?:[-*+>]\s+)*(?:\*\*)?move(?:d|s)?:(?:\*\*)?\s*"
    r"`?([A-Za-z0-9_.-]+\.tex)`?\s*(?:->|→)\s*`?([A-Za-z0-9_.-]+\.tex)`?"
    r"(?:\.(?:\s|$)|\s|$|[:;(,\u2014\u2013-])",
    re.IGNORECASE,
)


def normalize(text: str) -> str:
    """Reduce prose to lowercase words so a quotation matches its source.

    Citations, quotation marks, LaTeX escapes and punctuation differ between a
    manuscript line and the way a body quotes it; the words do not.
    """
    text = _CITE.sub(" ", text)
    return _NON_WORD.sub(" ", text.lower()).strip()


def _is_manuscript_path(path: str) -> bool:
    """Return True when `path` is a plain manuscript filename matching MANUSCRIPT_GLOBS."""
    if not path or "/" in path or "\\" in path or ".." in path:
        return False
    return any(fnmatchcase(path, pattern) for pattern in MANUSCRIPT_GLOBS)


def parse_declared_moves(body: str) -> list[tuple[str, str]]:
    """Return unique declared `(source, target)` manuscript moves from a PR body.

    Recognizes explicit line-anchored declarations such as
    `Move: chapter5.tex -> chapter3.tex` (also accepting `Moved:`, Markdown list
    or quote prefixes, backticks, and `→`). Ignores self-moves and paths outside
    `MANUSCRIPT_GLOBS`.
    """
    moves: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for line in body.splitlines():
        match = _MOVE_LINE.match(line)
        if not match:
            continue
        source, target = match.group(1), match.group(2)
        if source == target:
            continue
        if not (_is_manuscript_path(source) and _is_manuscript_path(target)):
            continue
        pair = (source, target)
        if pair not in seen:
            seen.add(pair)
            moves.append(pair)
    return moves


def unaccounted_lines(
    removals: list[tuple[str, str]], body: str
) -> list[tuple[str, str]]:
    """Return the removed lines whose words the body does not quote."""
    haystack = " " + normalize(body) + " "
    return [
        (path, text)
        for path, text in removals
        if " " + normalize(text) + " " not in haystack
    ]


def _parse_diff(
    diff: str,
) -> tuple[list[tuple[str, str]], dict[str, Counter[str]]]:
    """Parse `diff` into same-file unmatched removals and remaining net-added lines.

    Same-file matches are deducted first so a destination file's own in-place
    rewrites cannot be consumed to cover an unrelated deletion from another file.
    """
    removals: list[tuple[str, str]] = []
    added: dict[str, Counter[str]] = {}
    current = ""
    in_header = False
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            in_header = True
            current = ""
        elif line.startswith("@@"):
            in_header = False
        elif in_header:
            if line.startswith("--- a/") or line.startswith("+++ b/"):
                current = line[6:]
        elif line.startswith("+"):
            words = normalize(line[1:])
            if words:
                added.setdefault(current, Counter())[words] += 1
        elif line.startswith("-"):
            text = line[1:].strip()
            if text:
                removals.append((current, text))
    kept: list[tuple[str, str]] = []
    for path, text in removals:
        words = normalize(text)
        returned = added.get(path)
        if words and returned is not None and returned[words] > 0:
            returned[words] -= 1
        else:
            kept.append((path, text))
    return kept, added


def apply_declared_moves(
    removals: list[tuple[str, str]],
    net_added: dict[str, Counter[str]],
    declared_moves: list[tuple[str, str]],
) -> tuple[list[tuple[str, str]], list[tuple[str, str, str]]]:
    """Match removed lines one-for-one against net-added lines in declared target files.

    Returns `(remaining_removals, moved_lines)` where each moved entry is
    `(source, target, text)`. Each net-added line in a target file answers for
    at most one removed line, preserving duplicate counts and rejecting altered
    lines or undeclared cross-file moves.
    """
    targets_by_source: dict[str, list[str]] = {}
    for source, target in declared_moves:
        if source == target:
            continue
        if not (_is_manuscript_path(source) and _is_manuscript_path(target)):
            continue
        targets = targets_by_source.setdefault(source, [])
        if target not in targets:
            targets.append(target)

    if not targets_by_source:
        return list(removals), []

    pool = {path: Counter(counts) for path, counts in net_added.items()}
    remaining: list[tuple[str, str]] = []
    moved: list[tuple[str, str, str]] = []
    for source, text in removals:
        words = normalize(text)
        matched_target: str | None = None
        if words:
            for target in targets_by_source.get(source, ()):
                counts = pool.get(target)
                if counts is not None and counts[words] > 0:
                    counts[words] -= 1
                    matched_target = target
                    break
        if matched_target is not None:
            moved.append((source, matched_target, text))
        else:
            remaining.append((source, text))
    return remaining, moved


def parse_removals(
    diff: str,
    declared_moves: list[tuple[str, str]] | None = None,
) -> list[tuple[str, str]]:
    """Return (file, text) for each removed line in `diff` that carries prose.

    A removed line whose words come back unchanged in an added line of the same
    file lost no prose: only a citation, punctuation or case changed. Each added
    line answers for one removed line, so a sentence that is duplicated and then
    deleted once is still reported. When `declared_moves` names `(source, target)`
    manuscript pairs, lines removed from `source` that match net-added lines in
    `target` one-for-one are likewise treated as verbatim moves rather than
    deletions.

    The `---`/`+++` file names are read only in a file's header, before its
    first hunk, so a prose line starting with dashes is not taken for one. A
    deleted file keeps the name from its `--- a/` line.
    """
    kept, net_added = _parse_diff(diff)
    if declared_moves:
        kept, _ = apply_declared_moves(kept, net_added, declared_moves)
    return kept


def diff_manuscript(base: str) -> str:
    """Return the unified=0 git diff of manuscript files against `base`."""
    return subprocess.run(
        ["git", "diff", "--unified=0", f"{base}...HEAD", "--", *MANUSCRIPT_GLOBS],
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def removed_prose_lines(
    base: str,
    declared_moves: list[tuple[str, str]] | None = None,
) -> list[tuple[str, str]]:
    """Return (file, text) for each prose line removed against `base`."""
    return parse_removals(diff_manuscript(base), declared_moves=declared_moves)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("base", nargs="?", default="origin/main")
    parser.add_argument(
        "--body-file",
        help="PR body to check; every removed line must be quoted or covered by a declared Move:",
    )
    args = parser.parse_args(argv)
    removals, net_added = _parse_diff(diff_manuscript(args.base))
    if not removals:
        print(f"No manuscript prose removed against {args.base}.")
        return 0

    if args.body_file is None:
        print(f"{len(removals)} prose line(s) removed against {args.base}.")
        print("Enumerate each in the PR body with the reason it was removed, and")
        print("confirm the book's author agreed to the removal of that specific passage.")
        print(
            "For verbatim cross-file moves, declare 'Move: <source> -> <target>' "
            "in the PR body."
        )
        print()
        for path, text in removals:
            print(f"  {path}: {text}")
        return 1

    with open(args.body_file, encoding="utf-8") as handle:
        body = handle.read()
    declared_moves = parse_declared_moves(body)
    remaining, moved = apply_declared_moves(removals, net_added, declared_moves)
    missing = unaccounted_lines(remaining, body)
    if not missing:
        if moved and remaining:
            print(
                f"{len(removals)} prose line(s) removed against {args.base}: "
                f"{len(moved)} moved verbatim across files and "
                f"{len(remaining)} quoted in the PR body."
            )
        elif moved:
            print(
                f"{len(removals)} prose line(s) removed against {args.base}, "
                "each moved verbatim across files."
            )
        else:
            print(
                f"{len(removals)} prose line(s) removed against {args.base}, "
                "each quoted in the PR body."
            )
        return 0

    print(
        f"{len(missing)} of {len(removals)} prose line(s) removed against "
        f"{args.base} are not quoted in the PR body."
    )
    if moved:
        print(
            f"({len(moved)} other removed line(s) matched declared verbatim "
            "cross-file moves.)"
        )
    print("Quote each removed line in the body with the reason it was removed,")
    print("or declare verbatim cross-file moves as 'Move: <source> -> <target>';")
    print("a removed claim the body does not name is a deletion nobody agreed to.")
    print()
    for path, text in missing:
        print(f"  {path}: {text}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
