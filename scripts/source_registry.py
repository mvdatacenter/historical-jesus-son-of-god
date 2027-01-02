#!/usr/bin/env python3
"""Compatibility loader shim reading scripts/source_registry.json for remaining Python callers."""

import json
from pathlib import Path

ANCIENT = "ancient"
PATRISTIC = "patristic"
MODERN = "modern"

REGISTRY_PATH = Path(__file__).resolve().with_name("source_registry.json")


def _load_sources():
    raw = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    sources = {}
    for key, entry in raw.items():
        rec = dict(entry)
        hints = {}
        if "passage_hints" in rec:
            hints.update(rec.pop("passage_hints"))
        if "section_hints" in rec:
            for section_key, patterns in rec.pop("section_hints").items():
                hints[int(section_key)] = patterns
        if hints:
            rec["passage_hints"] = hints
        if "first_and_last_paragraph_by_page" in rec:
            rec["first_and_last_paragraph_by_page"] = {
                page: (pair[0], pair[1])
                for page, pair in rec["first_and_last_paragraph_by_page"].items()
            }
        sources[key] = rec
    return sources


SOURCES = _load_sources()


def get_sources_by_category(category):
    """Return all sources matching the given category."""
    return {k: v for k, v in SOURCES.items() if v["category"] == category}


def get_downloadable_sources():
    """Return all sources that have URLs (any category with urls)."""
    return {k: v for k, v in SOURCES.items() if v.get("urls")}


def get_all_keys():
    """Return all bibliography keys."""
    return list(SOURCES.keys())
