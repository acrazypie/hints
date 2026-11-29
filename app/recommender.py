"""Pure scoring logic for recommendations.

No network and no database access here, so everything can be unit-tested.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass


def normalise(name: str) -> str:
    """Key used to compare artist names: trimmed, single spaces, case-folded."""
    return " ".join(str(name).split()).casefold()


def source_weight(tracks: int) -> float:
    """More tracks means a stronger taste signal, with diminishing returns."""
    return math.log(1 + max(int(tracks), 0))


@dataclass(frozen=True)
class Source:
    key: str
    name: str
    weight: float


def top_sources(library: list[dict], top_n: int) -> list[Source]:
    """Top N library artists by track count, as scoring sources."""
    ranked = sorted(library, key=lambda a: (-a["tracks"], a["name"].casefold()))
    return [
        Source(a["key"], a["name"], source_weight(a["tracks"]))
        for a in ranked[:top_n]
    ]


def add_liked_sources(sources: list[Source], liked: list[dict]) -> list[Source]:
    """Liked recommendations become extra sources, weighted at the median source weight.

    If there are no library sources there is no median to use, so nothing is added.
    """
    if not sources:
        return list(sources)
    boost = statistics.median(s.weight for s in sources)
    known = {s.key for s in sources}
    extra = [
        Source(item["key"], item["name"], boost)
        for item in liked
        if item["key"] not in known
    ]
    return list(sources) + extra


def score_candidates(
    sources: list[Source],
    similar_by_source: dict[str, list[dict]],
    library_keys: set[str],
    excluded_keys: set[str],
) -> list[dict]:
    """Score every candidate artist that is not already known.

    similar_by_source maps a source key to its Last.fm similar artists, each a
    dict with "name" and "match" (0-1). Candidates in the library or in
    excluded_keys (dismissed artists) are skipped. Returns candidates sorted by
    score, highest first. Each candidate is a dict with key, name, score and
    reasons (the source artists that suggested it).
    """
    scores: dict[str, dict] = {}
    for src in sources:
        for item in similar_by_source.get(src.key, []):
            key = normalise(item.get("name", ""))
            if not key or key == src.key:
                continue
            if key in library_keys or key in excluded_keys:
                continue
            entry = scores.setdefault(
                key, {"key": key, "name": item["name"], "score": 0.0, "reasons": []}
            )
            entry["score"] += src.weight * float(item.get("match", 0.0))
            if src.name not in entry["reasons"]:
                entry["reasons"].append(src.name)

    ranked = sorted(scores.values(), key=lambda e: (-e["score"], e["name"].casefold()))
    for entry in ranked:
        entry["score"] = round(entry["score"], 4)
    return ranked
