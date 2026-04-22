from dataclasses import dataclass

from .generate import CatalogEntry


@dataclass
class OverrideRecord:
    category: str
    normalized_fingerprint: str
    catalog_entry: CatalogEntry
    decided_by: str
    decided_at: str


class InMemoryOverrideStore:
    """Toy store for demonstration. Production should back this with Postgres.

    The fingerprint used for lookup is the normalized, cleaned title. Future
    rows that normalize to the same fingerprint inherit the override. Real
    deployments should decay the signal over time so stale overrides lose
    weight, and should track the decider for audit.
    """

    def __init__(self) -> None:
        self._by_key: dict[tuple[str, str], OverrideRecord] = {}

    def record(self, rec: OverrideRecord) -> None:
        self._by_key[(rec.category, rec.normalized_fingerprint)] = rec

    def lookup(self, category: str, normalized_fingerprint: str) -> CatalogEntry | None:
        rec = self._by_key.get((category, normalized_fingerprint))
        return rec.catalog_entry if rec else None
