from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from .generate import CatalogEntry
from .normalize import normalize_title
from .overrides import InMemoryOverrideStore, OverrideRecord
from .pipeline import match_row
from .profiles import load_profile, list_profiles

app = FastAPI(title="media-title-matcher")

# In-memory catalog + override store for local demo. Production wires these
# to the Postgres schema in schema.sql.
_catalog: list[CatalogEntry] = []
_overrides = InMemoryOverrideStore()
_runs: dict[int, dict] = {}
_next_run_id = 1


class CatalogIn(BaseModel):
    category: str
    title: str
    attributes: dict = {}


class RunIn(BaseModel):
    rows: list[dict]
    source: str | None = None


class ReviewIn(BaseModel):
    row_index: int
    decision: str
    catalog_id: int | None = None
    decided_by: str


@app.get("/profiles")
def get_profiles() -> dict:
    return {"categories": list_profiles()}


@app.post("/catalog")
def add_catalog_entry(entry: CatalogIn) -> dict:
    profile = load_profile(entry.category)
    normalized = normalize_title(entry.title, profile.get("normalize", {}))
    cat_entry = CatalogEntry(
        id=len(_catalog) + 1,
        category=entry.category,
        title=entry.title,
        normalized=normalized,
        attributes=entry.attributes,
    )
    _catalog.append(cat_entry)
    return {"id": cat_entry.id}


@app.post("/runs")
def submit_run(payload: RunIn) -> dict:
    global _next_run_id
    run_id = _next_run_id
    _next_run_id += 1

    results = []
    for idx, row in enumerate(payload.rows):
        relevant = [c for c in _catalog if c.category == (row.get("category") or "movie")]
        result = match_row(row, relevant, override_lookup=_overrides.lookup)
        results.append({
            "row_index": idx,
            "route": result.route,
            "override_applied": result.override_applied,
            "top": result.top.explain() if result.top else None,
            "candidates": [c.explain() for c in result.candidates],
        })

    _runs[run_id] = {
        "id": run_id,
        "status": "completed",
        "source": payload.source,
        "results": results,
    }
    return {"run_id": run_id, "rows": len(results)}


@app.get("/runs/{run_id}")
def get_run(run_id: int) -> dict:
    run = _runs.get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    return {"id": run["id"], "status": run["status"], "rows": len(run["results"])}


@app.get("/runs/{run_id}/results")
def get_run_results(run_id: int) -> dict:
    run = _runs.get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    return {"run_id": run_id, "results": run["results"]}


@app.post("/runs/{run_id}/reviews")
def submit_review(run_id: int, review: ReviewIn) -> dict:
    run = _runs.get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    if review.row_index >= len(run["results"]):
        raise HTTPException(status_code=400, detail="row_index out of range")

    result = run["results"][review.row_index]
    result["review"] = {"decision": review.decision, "decided_by": review.decided_by}

    if review.decision == "override" and review.catalog_id is not None:
        original_row = next((r for r in _catalog if r.id == review.catalog_id), None)
        if original_row is None:
            raise HTTPException(status_code=400, detail="unknown catalog_id")

        profile = load_profile(original_row.category)
        fingerprint_source = result.get("top", {}).get("title") or ""
        fingerprint = normalize_title(fingerprint_source, profile.get("normalize", {})).cleaned

        _overrides.record(OverrideRecord(
            category=original_row.category,
            normalized_fingerprint=fingerprint,
            catalog_entry=original_row,
            decided_by=review.decided_by,
            decided_at="now",
        ))

    return {"ok": True}
