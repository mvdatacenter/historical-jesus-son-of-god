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

Python dependencies are managed with `uv` (`pyproject.toml`, `uv.lock`); run scripts with `uv run python scripts/<name>.py`.

`scripts/` holds the citation pipeline (`source_registry.toml`, `source_registry.py`, `download_sources.py`, `download_ia_authenticated.py`, `verify_citations.py`, `verify_modern_works.py`, `check_prose_deletions.py`) and the translation pipeline (`translate_book.py`, output under `translations/`).

`source_registry.toml` lists every cited work and where its text is found; add or change a source there. `source_registry.py` only loads it for the Python scripts. The Go program in `scripts/source-registry/` checks it and prints it:

```bash
go run ./scripts/source-registry          # totals, or every fault found
go run ./scripts/source-registry --list   # every source
go test ./...                             # the same check, and the program's own tests
```

Generated reports: `sources/citation_review.html` (gitignored) and `sources/verification_report.md`.

## CI/CD

Build and publish (`.github/workflows/ci.yml`), on `main`/`html` branches:
1. Build PDF (LuaLaTeX)
2. Build HTML (Pandoc + MathJax)
3. Deploy to GitHub Pages
4. Create release with PDF

Tests (`.github/workflows/tests.yml`), on `main`/`html` and on pull requests:
runs `pytest` over `scripts/` and `go test ./...`, which checks the source registry.
Each is skipped when the change cannot affect it: `go test` runs only when `source_registry.toml`,
`scripts/source-registry/`, `go.mod`, `go.sum` or the workflow changes, and `pytest` is skipped when
only `scripts/source-registry/`, `go.mod`, `go.sum` or `docs/` change. Both run when the changed files cannot be listed. The workflow triggers on changes to `scripts/`, the files
the citation invariants scan (`preface.tex`, `chapter*.tex`, `epilogue.tex`,
`translations/`), `references.bib`, `pyproject.toml`, `uv.lock`, `go.mod`, `go.sum`, and the
workflow itself, so it runs when its result can change. It installs pytest,
`requests`, and `beautifulsoup4` directly (omitting optional `pymupdf`, which
the test suite does not import) and holds read-only permissions, since it runs
on pull requests from forks.
