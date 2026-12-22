# Half-precision embeddings implementation plan

**Status** Approved for implementation. This revision supersedes the provisional draft after review of all 16 pages of niagads-embedding-strategy.pdf and confirmation that variant.embedding_model must be restored.

**Goal** Store embeddings of different dimensions in the same column and build independent binary HNSW indexes after bulk loading.

**Architecture** Follow pages 8–9 and Appendix A.1–A.3 and A.5. Keep half-precision values for cosine reranking. Quantize only in index expressions. Use the existing embedding_model string as the model identifier in place of the numeric example in Appendix A. Declare non-variant indexes in ORM metadata for reversible Alembic migrations. Only the partitioned variant table uses runtime index parameters. Column definitions remain model-independent.

**Stack** SQLAlchemy, pgvector Python package ^0.4.2, PostgreSQL with pgvector extension >= 0.7.0, Bash and psql.

## Scope and constraints

- Use Superpowers executing-plans after approval in the feature/halfvec-embeddings worktree of NIAGADS/open-access-service.
- Limit ETL changes to approved model parameter validation and imports. Leave query methods, migrations and live databases untouched. Do not run Alembic or pytest.
- The loader remains responsible for dimension validation and model attribution. Each identifier must designate one output dimension, including reduced-dimensional configurations. Do not infer labels for historical rows.
- Existing cosine searches do not use the binary index or automatically isolate compatible models. Appendix A.4 retrieval and model filtering require separate query work before mixed-model searches.

## Review focus

- Verify column DDL has no dimension and no binary storage column.
- Confirm model predicates exclude other models, missing labels and null embeddings.
- Preserve model strings containing punctuation, slashes and quotes.
- Keep index identifiers distinct within PostgreSQL’s 63-byte limit for long names and different partitions.
- Surface discovery and worker failures and support restarting interrupted partition builds.

## 1. ORM storage and model-specific index factory

Paths relative to components/niagads/database/.

- [ ] In mixins/embeddings.py replace Vector(1024) with HALFVEC() and retain nullable metadata.
- [ ] In genomicsdb/schema/variant/documents.py remove the embedding_model override so Variant inherits the indexed nullable String(250) field. Preserve the embedding_date override.
- [ ] In genomicsdb/schema/ragdoc/chunks.py replace the generic cosine index in __table_args__ with factory-generated indexes for each EMBEDDING_INDEX_MODELS entry. Preserve the uniqueness constraint, hash, metadata and ordinary model indexes.
- [ ] Follow GenomicRegionMixin.get_indexes in mixins/ranges.py. Implement EmbeddingMixin.get_indexes(schema: str, table: str, model_name: str, dimensions: int) -> tuple[Index, ...]. Pass schema and unqualified table separately for naming. Require a nonempty model name and valid halfvec dimension. Return a fresh SQLAlchemy Index in a tuple for __table_args__. Define EMBEDDING_INDEX_MODELS = {LLM.BGE_M3: 1024} and pass str(model) to the factory at module scope in mixins/embeddings.py. This matches the stored ETL identifier without importing NLP dependencies. Keep this collection out of variant tuning.
- [ ] Use a safely bound model literal and a deterministic bounded index name derived from schema, table, model and dimension. Compile to the following shape, shown for a caller-selected model and dimension.

```sql
CREATE INDEX <index_name> ON <schema>.<table>
USING hnsw ((binary_quantize(embedding)::bit(<dimensions>)) bit_hamming_ops)
WHERE embedding_model = '<model_name>' AND embedding IS NOT NULL;
```

- [ ] Use root Poetry tooling to inspect offline PostgreSQL table and index DDL for 768 and 1024 dimensions, long identifiers and quoted model names. Check operator class, filters, preserved constraints and only the BGE-M3 partial HNSW on ChunkEmbedding and no parent variant HNSW. Commit ORM changes.

## 2. Partitioned variant schema and tuning

Paths relative to projects/genomicsdb-schema-manager/sql/schemas/variant/tables/.

- [ ] In create_variant_table.sql change EMBEDDING VECTOR(384) to EMBEDDING HALFVEC and add nullable EMBEDDING_MODEL VARCHAR(250). Preserve partitioning, hash and run metadata.
- [ ] In create_variant_tuning_indexes.sql align the ordinary model index with ORM metadata and retain unrelated indexes. Document separate post-load HNSW builds without creating a recursive parent HNSW index.
- [ ] Add `create_partition_embedding_indexes.sh INDEX_NAME MODEL_NAME DIMENSIONS [RESUME_FROM]`. Follow create_partition_bin_index_indexes.sh for catalog discovery, ordered resume, bounded parallel workers, Docker psql and maintenance settings. Accept one model configuration per invocation.
- [ ] Validate inputs, quote identifiers and model literals separately, and match the ORM expression and predicate on each child. Require INDEX_NAME as a base name independent of MODEL_NAME. Append the partition table name for schema-wide uniqueness. Reject generated names exceeding 63 bytes before starting any builds. Report discovery errors, unknown resume points and failed builds with a nonzero exit status. On restart, skip only valid matching indexes. Report conflicting names instead of silently skipping a different model or dimension.
- [ ] Run bash -n and inspect the SQL template against compiled ORM DDL. Review failure handling and resume logic without connecting to a database. Commit schema-manager changes.

## 3. Review and delivery

- [ ] Review the full branch diff and run git diff --check against the updated main commit 05580bc0. Confirm scope and report any unavailable checks.
- [ ] Push feature/halfvec-embeddings to origin, verify the remote commit and provide the GitHub review link. No deployment or data conversion.

## Prerequisite to step 1 — shared enums and validation

This supersedes the original string-keyed configuration. The scope includes the approved ETL validation changes and incorporates PR #99. Paths below are relative to components/niagads unless specified.

- [ ] Move LLM and NLPModelType to common/nlp/llm_types.py. Retain registered-model validation, is_valid, list, model_type and canonical string conversion. Inherit CaseInsensitiveEnum._missing_ for local lookup. Keep Transformers and Hugging Face calls entirely in NLP.
- [ ] Re-export both enums from nlp/llm_types.py for existing callers, including the package initializer and development/genomicsdb-etl/patch-embeddings.py (constant only). Add validate_model(model: LLM | str, model_type: NLPModelType) -> LLM | str. Resolve enum names and known canonical identifiers locally. Run LLM.validate for registered models. Only unknown identifiers reach AutoConfig.from_pretrained with a warning on success. A registered model of the wrong type must fail locally. Configuration availability alone does not verify task compatibility.
- [ ] In nlp/embeddings.py constructor consume the normalized return before model-specific options and loading. In nlp/summarization.py:32,52 replace early enum construction and later validation with a single validation in the constructor. Accept LLM or str at both NLP entry points.
- [ ] Verify imports and canonical strings offline, check database dependencies, review all validation paths and confirm old and new imports resolve to the same enum. No model downloads.
- [ ] Update ETL parameter validation only. etl/plugins/parameters.py:156,178–181 and bases/niagads/genomicsdb_etl/plugins/variant/vep.py:67–72,92–95,137 use Pydantic enum conversion before field validators, direct validation and repeated enum construction. Re-exports preserve registered model imports. Accept LLM or str, validate by task and remove redundant enum conversion. VEP's summarization validator uses the inherited embedding validator's method name. Separate those names. The shared mixin also affects dataset/base.py, dataset/collections.py, gene/document_embeddings.py and reference/ontology/base.py under the ETL plugins directory.
