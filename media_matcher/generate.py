from dataclasses import dataclass
from typing import Iterable

from .normalize import NormalizedTitle


@dataclass(frozen=True)
class CatalogEntry:
    id: int
    category: str
    title: str
    normalized: NormalizedTitle
    attributes: dict


def token_prefix_block(
    query: NormalizedTitle,
    catalog: Iterable[CatalogEntry],
    prefix_len: int = 3,
    max_candidates: int = 50,
) -> list[CatalogEntry]:
    """Narrow the catalog to entries sharing at least one token prefix with the query.

    Blocking keeps scoring tractable on large catalogs. A candidate must share
    at least one token whose first `prefix_len` characters match a query token;
    this is cheap and recall-safe for most media titles.
    """
    if not query.tokens:
        return []

    query_prefixes = {t[:prefix_len] for t in query.tokens if len(t) >= prefix_len}
    if not query_prefixes:
        query_prefixes = set(query.tokens)

    candidates: list[CatalogEntry] = []
    for entry in catalog:
        entry_prefixes = {t[:prefix_len] for t in entry.normalized.tokens if len(t) >= prefix_len}
        if query_prefixes & entry_prefixes:
            candidates.append(entry)
            if len(candidates) >= max_candidates:
                break
    return candidates
