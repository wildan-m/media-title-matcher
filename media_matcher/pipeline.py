from dataclasses import dataclass
from typing import Iterable

from .generate import CatalogEntry, token_prefix_block
from .normalize import normalize_title
from .profiles import load_profile
from .score import CandidateScore, route_by_threshold, score_candidate


@dataclass
class MatchResult:
    row: dict
    category: str
    top: CandidateScore | None
    candidates: list[CandidateScore]
    route: str
    override_applied: bool = False


def match_row(
    row: dict,
    catalog: Iterable[CatalogEntry],
    top_k: int = 5,
    override_lookup=None,
) -> MatchResult:
    category = row.get("category") or "movie"
    profile = load_profile(category)

    normalized = normalize_title(row["title"], profile.get("normalize", {}))

    if override_lookup is not None:
        prior = override_lookup(category, normalized.cleaned)
        if prior is not None:
            top = CandidateScore(entry=prior, combined=1.0)
            return MatchResult(
                row=row,
                category=category,
                top=top,
                candidates=[top],
                route="auto_accept",
                override_applied=True,
            )

    shortlist = token_prefix_block(normalized, catalog)
    scored = [
        score_candidate(normalized, row, e, profile["features"]) for e in shortlist
    ]
    scored.sort(key=lambda c: c.combined, reverse=True)
    top = scored[0] if scored else None
    route = route_by_threshold(top.combined, profile["thresholds"]) if top else "reject"

    return MatchResult(
        row=row,
        category=category,
        top=top,
        candidates=scored[:top_k],
        route=route,
    )
