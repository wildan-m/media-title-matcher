# media-title-matcher

A category-aware title matching engine that resolves incoming media title strings (movies, TV shows, documentaries, shorts) against a canonical catalog. Built for cases where messy incoming data needs to be matched with ranked candidates, confidence scores, and human-in-the-loop overrides that feed back into future matches.

## What it does

Given a normalized row such as:

```
{
  "title": "The Lord of the Rings - Fellowship (Extended Ed.)",
  "year": 2001,
  "runtime_minutes": 228,
  "source": "supplier-a"
}
```

The engine returns a top match plus ranked candidates against an internal catalog, with confidence scores and per-feature explainability so reviewers can see *why* a candidate ranked where it did.

## Architecture

The design separates three concerns so new categories can be added without rewriting the core:

1. **Category profiles** - declarative YAML files per category (`movie`, `tv_series`, `documentary`, `short`) describing which fields matter, how they should be normalized, and how they should be weighted. Adding a new category is a config change, not a code change.
2. **Candidate generation** - pluggable blockers (token-prefix, phonetic, n-gram) narrow the catalog to a manageable shortlist before scoring.
3. **Scoring and ranking** - per-feature scorers produce sub-scores; the category profile combines them into a final confidence with full explainability.

Runs, candidates, review states, and approved overrides are persisted so override memory can influence future matches for the same title family.

## Layout

```
media_matcher/
  profiles/          # category YAML files
  normalize.py       # title cleanup / tokenization
  generate.py        # candidate generation (blocking)
  score.py           # feature scorers + combiner
  pipeline.py        # end-to-end run orchestration
  overrides.py       # review decisions + learned signal
  schema.sql         # runs, candidates, review_state, overrides
  api.py             # REST endpoints (FastAPI)
tests/
```

## API

```
POST /runs                    # submit a batch of rows, get a run_id
GET  /runs/{run_id}           # status + summary
GET  /runs/{run_id}/results   # per-row top match + candidates + scores
POST /runs/{run_id}/reviews   # submit review decision (accept/override)
```

## Running locally

```
pip install -r requirements.txt
createdb media_matcher
psql media_matcher < media_matcher/schema.sql
uvicorn media_matcher.api:app --reload
```

## Design notes

- Category profile is the single extension point. A new category only needs a profile file plus catalog rows tagged with that category.
- Scores are never black-box. Every result carries per-feature sub-scores so reviewers can audit decisions.
- Override memory is explicit: accepted overrides are stored with the source title fingerprint so near-duplicate future rows inherit the resolution automatically, with a decaying confidence.
- Review state is persisted per-candidate so partial human-in-the-loop progress survives restarts.
