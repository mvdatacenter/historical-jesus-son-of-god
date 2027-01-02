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
