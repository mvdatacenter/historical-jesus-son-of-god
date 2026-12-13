#!/usr/bin/env python3
"""Tests for verify_modern_works.py."""

import verify_modern_works


def test_get_manuscript_claims_resolves_tex_paths_outside_repo_root(tmp_path, monkeypatch):
    """get_manuscript_claims must resolve manuscript files via PROJECT_ROOT so
    it does not raise FileNotFoundError when invoked outside the repository root."""
    book_root = tmp_path / "book"
    book_root.mkdir()
    (book_root / "chapter1.tex").write_text(
        "Modern scholars discuss this inscription \\cite{example:modern}.\n",
        encoding="utf-8",
    )

    elsewhere = tmp_path / "other_cwd"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    monkeypatch.setattr(verify_modern_works, "PROJECT_ROOT", book_root)
    monkeypatch.setitem(
        verify_modern_works.SOURCES,
        "example:modern",
        {
            "category": verify_modern_works.MODERN,
            "title": "Example Modern Study",
            "author": "A. Scholar",
            "year": "2020",
        },
    )

    claims = verify_modern_works.get_manuscript_claims()

    assert "example:modern" in claims
    assert len(claims["example:modern"]["citations"]) == 1
    entry = claims["example:modern"]["citations"][0]
    assert entry["file"] == "chapter1.tex"
    assert entry["line"] == 1
    assert "Modern scholars discuss this inscription" in entry["claim"]
