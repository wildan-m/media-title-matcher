from dataclasses import dataclass, field
from typing import Any

from rapidfuzz import fuzz

from .generate import CatalogEntry
from .normalize import NormalizedTitle


@dataclass
class FeatureScore:
    name: str
    value: float
    weight: float
    notes: str = ""


@dataclass
class CandidateScore:
    entry: CatalogEntry
    features: list[FeatureScore] = field(default_factory=list)
    combined: float = 0.0

    def explain(self) -> dict[str, Any]:
        return {
            "catalog_id": self.entry.id,
            "title": self.entry.title,
            "combined_score": round(self.combined, 4),
            "features": [
                {"name": f.name, "score": round(f.value, 4), "weight": f.weight, "notes": f.notes}
                for f in self.features
            ],
        }


def _score_token_set_ratio(query: NormalizedTitle, entry: CatalogEntry) -> float:
    return fuzz.token_set_ratio(query.cleaned, entry.normalized.cleaned) / 100.0


def _score_year_window(query_row: dict, entry: CatalogEntry, field_name: str, window: int) -> FeatureScore:
    q_year = query_row.get(field_name)
    e_year = entry.attributes.get(field_name)
    if q_year is None or e_year is None:
        return FeatureScore(field_name, 0.5, 0.0, notes="missing year data")
    delta = abs(int(q_year) - int(e_year))
    if delta == 0:
        return FeatureScore(field_name, 1.0, 0.0, notes="exact year")
    if delta <= window:
        return FeatureScore(field_name, 1.0 - (delta / (window + 1)), 0.0, notes=f"delta={delta}")
    return FeatureScore(field_name, 0.0, 0.0, notes=f"delta={delta} outside window")


def _score_runtime(query_row: dict, entry: CatalogEntry, tolerance: int) -> FeatureScore:
    q_rt = query_row.get("runtime_minutes")
    e_rt = entry.attributes.get("runtime_minutes")
    if q_rt is None or e_rt is None:
        return FeatureScore("runtime_match", 0.5, 0.0, notes="missing runtime")
    delta = abs(int(q_rt) - int(e_rt))
    if delta <= tolerance:
        return FeatureScore("runtime_match", 1.0 - (delta / (tolerance * 2)), 0.0, notes=f"delta={delta}m")
    return FeatureScore("runtime_match", 0.0, 0.0, notes=f"delta={delta}m outside tolerance")


def _score_exact_ignore_case(query_row: dict, entry: CatalogEntry, field_name: str) -> FeatureScore:
    q = (query_row.get(field_name) or "").strip().lower()
    e = (entry.attributes.get(field_name) or "").strip().lower()
    if not q or not e:
        return FeatureScore(field_name, 0.5, 0.0, notes="missing value")
    return FeatureScore(field_name, 1.0 if q == e else 0.0, 0.0)


def score_candidate(
    query: NormalizedTitle,
    query_row: dict,
    entry: CatalogEntry,
    features_config: dict,
) -> CandidateScore:
    scores: list[FeatureScore] = []

    for name, cfg in features_config.items():
        scorer = cfg["scorer"]
        weight = float(cfg.get("weight", 0.0))

        if scorer == "token_set_ratio":
            value = _score_token_set_ratio(query, entry)
            scores.append(FeatureScore(name, value, weight))
        elif scorer == "year_window":
            field_name = "year" if "year" in name else ("first_air_year" if "first_air" in name else "year")
            fs = _score_year_window(query_row, entry, field_name, int(cfg.get("window", 1)))
            fs.name, fs.weight = name, weight
            scores.append(fs)
        elif scorer == "runtime_tolerance":
            fs = _score_runtime(query_row, entry, int(cfg.get("tolerance_minutes", 15)))
            fs.name, fs.weight = name, weight
            scores.append(fs)
        elif scorer == "exact_ignore_case":
            field_name = name.replace("_match", "")
            fs = _score_exact_ignore_case(query_row, entry, field_name)
            fs.name, fs.weight = name, weight
            scores.append(fs)
        else:
            scores.append(FeatureScore(name, 0.0, weight, notes=f"unknown scorer {scorer}"))

    total_weight = sum(f.weight for f in scores) or 1.0
    combined = sum(f.value * f.weight for f in scores) / total_weight
    return CandidateScore(entry=entry, features=scores, combined=combined)


def route_by_threshold(combined: float, thresholds: dict) -> str:
    if combined >= thresholds.get("auto_accept", 0.9):
        return "auto_accept"
    if combined >= thresholds.get("needs_review", 0.6):
        return "needs_review"
    if combined >= thresholds.get("reject", 0.4):
        return "low_confidence"
    return "reject"
