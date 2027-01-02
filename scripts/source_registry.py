"""Hands scripts/source_registry.toml to the Python scripts that read it.

Add or change a source in the TOML file. scripts/source-registry (Go) checks and lists it.
"""

import tomllib
from pathlib import Path

ANCIENT = "ancient"
PATRISTIC = "patristic"
MODERN = "modern"

SOURCES = tomllib.loads(Path(__file__).with_suffix(".toml").read_text(encoding="utf-8"))
for _source in SOURCES.values():
    if "passage_hints" in _source:
        _source["passage_hints"] = {h["passage"]: h["patterns"] for h in _source["passage_hints"]}


def get_sources_by_category(category):
    """Return all sources matching the given category."""
    return {k: v for k, v in SOURCES.items() if v["category"] == category}


def get_downloadable_sources():
    """Return all sources that have URLs."""
    return {k: v for k, v in SOURCES.items() if v.get("urls")}
