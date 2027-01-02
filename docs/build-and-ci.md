# Build, Scripts and CI

How the manuscript is built, what `scripts/` holds, and what the GitHub workflows run. Read this before building the book, touching `scripts/`, or changing a workflow.

## Build System

```bash
latexmk -lualatex manuscript.tex   # PDF → out/manuscript.pdf (LuaLaTeX or XeLaTeX only)
pandoc manuscript.tex -s --mathjax -o public/index.html   # HTML
```

Fonts: EB Garamond (main/Greek), SBL Hebrew, FreeSerif (Arabic via `\textarabic{}`; Coptic via `\coptic{}`, defined in `manuscript.tex` only), Garamond-Math; languages via `polyglossia`; LaTeX aux files go to `out/` (per `.latexmkrc`). Preserve Greek/Hebrew/Arabic text formatting when editing.

`manuscript.tex` includes `preface.tex`, `chapter1.tex`–`chapter6.tex`, and `epilogue.tex`; images live in `assets/`, fonts in `fonts/`.

## Scripts

The public-domain source downloader and registry test suite run in Go (`go run ./cmd/download-sources`, `internal/sources/`, backed by `scripts/source_registry.json`).

Python dependencies are managed with `uv` (`pyproject.toml`, `uv.lock`); run remaining Python scripts with `uv run python scripts/<name>.py`.

`scripts/` holds `source_registry.json` (the canonical source registry), `source_registry.py` (a compatibility JSON loader for the remaining Python tools), the remaining citation scripts (`download_ia_authenticated.py`, `verify_citations.py`, `verify_modern_works.py`, `check_prose_deletions.py`), and the translation pipeline (`translate_book.py`, output under `translations/`).

Generated reports: `sources/citation_review.html` (gitignored) and `sources/verification_report.md`.

## CI/CD

Build and publish (`.github/workflows/ci.yml`), on `main`/`html` branches:
1. Build PDF (LuaLaTeX)
2. Build HTML (Pandoc + MathJax)
3. Deploy to GitHub Pages
4. Create release with PDF

Tests (`.github/workflows/tests.yml`), on `main`/`html` and on pull requests:
runs `go test -v ./...` and `pytest` over `scripts/`. It triggers on changes to
`cmd/`, `internal/`, `go.mod`, `go.sum`, `scripts/`, the files the citation
invariants scan (`preface.tex`, `chapter*.tex`, `epilogue.tex`, `translations/`),
`references.bib`, `pyproject.toml`, `uv.lock`, and the workflow itself, so it
runs when its result can change. It installs Go from `go.mod` plus pytest,
`requests`, and `beautifulsoup4` directly (omitting optional `pymupdf`, which
the test suite does not import) and holds read-only permissions, since it runs
on pull requests from forks.
