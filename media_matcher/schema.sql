-- Persistence schema for runs, candidates, review states, and overrides.
-- Designed to keep every decision auditable and reconstructable.

CREATE TABLE IF NOT EXISTS catalog (
    id              BIGSERIAL PRIMARY KEY,
    category        TEXT NOT NULL,
    title           TEXT NOT NULL,
    attributes      JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS catalog_category_idx ON catalog(category);
CREATE INDEX IF NOT EXISTS catalog_title_trgm_idx ON catalog USING gin (title gin_trgm_ops);

CREATE TABLE IF NOT EXISTS runs (
    id              BIGSERIAL PRIMARY KEY,
    submitted_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at    TIMESTAMPTZ,
    status          TEXT NOT NULL DEFAULT 'pending',
    total_rows      INTEGER NOT NULL DEFAULT 0,
    source          TEXT
);

CREATE TABLE IF NOT EXISTS run_rows (
    id              BIGSERIAL PRIMARY KEY,
    run_id          BIGINT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    row_index       INTEGER NOT NULL,
    input           JSONB NOT NULL,
    top_match_id    BIGINT REFERENCES catalog(id),
    top_score       NUMERIC(6,4),
    route           TEXT,
    override_applied BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS run_rows_run_idx ON run_rows(run_id);

CREATE TABLE IF NOT EXISTS run_candidates (
    id              BIGSERIAL PRIMARY KEY,
    run_row_id      BIGINT NOT NULL REFERENCES run_rows(id) ON DELETE CASCADE,
    catalog_id      BIGINT NOT NULL REFERENCES catalog(id),
    rank            INTEGER NOT NULL,
    combined_score  NUMERIC(6,4) NOT NULL,
    feature_scores  JSONB NOT NULL
);

CREATE INDEX IF NOT EXISTS run_candidates_row_idx ON run_candidates(run_row_id);

CREATE TABLE IF NOT EXISTS review_state (
    run_row_id      BIGINT PRIMARY KEY REFERENCES run_rows(id) ON DELETE CASCADE,
    state           TEXT NOT NULL DEFAULT 'pending',
    decided_catalog_id BIGINT REFERENCES catalog(id),
    decided_by      TEXT,
    decided_at      TIMESTAMPTZ,
    notes           TEXT
);

CREATE TABLE IF NOT EXISTS overrides (
    id              BIGSERIAL PRIMARY KEY,
    category        TEXT NOT NULL,
    fingerprint     TEXT NOT NULL,
    catalog_id      BIGINT NOT NULL REFERENCES catalog(id),
    decided_by      TEXT NOT NULL,
    decided_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (category, fingerprint)
);

CREATE INDEX IF NOT EXISTS overrides_lookup_idx ON overrides(category, fingerprint);
