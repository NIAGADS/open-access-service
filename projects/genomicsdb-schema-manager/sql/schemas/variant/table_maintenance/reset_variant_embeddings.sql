\set ON_ERROR_STOP on
\timing on

SET statement_timeout = 0;
SET lock_timeout = '30s';

-- ============================================================
-- Reset embedding columns across all chromosome partitions.
-- All existing embedding data will be discarded.
-- ============================================================

BEGIN;

ALTER TABLE Variant.Variant
    DROP COLUMN embedding,
    DROP COLUMN embedding_run_id,
    --DROP COLUMN embedding_model,
    DROP COLUMN embedding_hash;

ALTER TABLE Variant.Variant
    ADD COLUMN embedding_hash BYTEA,
    ADD COLUMN embedding HALFVEC,
    ADD COLUMN embedding_model VARCHAR(250),
    ADD COLUMN embedding_run_id INTEGER;

COMMIT;

-- ============================================================
-- Recreate embedding-related tuning indexes.
-- ============================================================

SET maintenance_work_mem = '16GB';
SET max_parallel_maintenance_workers = 3;
SET max_parallel_workers = 3;

CREATE INDEX ix_variant_variant_embedding_run_id
    ON Variant.Variant (embedding_run_id)
    WHERE embedding_run_id IS NOT NULL;

CREATE INDEX ix_variant_variant_embedding_model
    ON Variant.Variant (embedding_model);

