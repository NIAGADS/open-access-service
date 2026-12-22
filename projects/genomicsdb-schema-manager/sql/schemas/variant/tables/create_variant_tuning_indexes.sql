-- Run after bulk loading. Build HNSW indexes separately for each model with
-- ./create_partition_embedding_indexes.sh INDEX_NAME MODEL_NAME DIMENSIONS [RESUME_FROM]

SET maintenance_work_mem="16GB";
SET max_parallel_maintenance_workers TO 3;
SET max_parallel_workers TO 3;

CREATE INDEX ix_variant_variant_embedding_model ON Variant.Variant(EMBEDDING_MODEL);
CREATE INDEX IX_VARIANT_VARIANT__EMBEDDING_RUN_ID ON Variant.Variant(EMBEDDING_RUN_ID) WHERE EMBEDDING_RUN_ID IS NOT NULL;
CREATE INDEX IX_VARIANT_VARIANT__RUN_ID ON Variant.Variant(RUN_ID);
CREATE INDEX IX_VARIANT_VARIANT__EXTERNAL_DATABASE_ID ON Variant.Variant(EXTERNAL_DATABASE_ID);
/* TODO: gist index on span for SVs, but probably need to do same way did bin_index index
CREATE INDEX ix_variant_variant__span_gist
ON Variant.Variant
USING GIST (span);
*/