# BGE-M3 dense embeddings and shared model storage

**Goal** — Make dense BGE-M3 usage explicit and verifiable across loaders while retaining the current default and output contract.

**Architecture** — The registry in components/niagads/nlp/llm_types.py already maps LLM.BGE_M3 to BAAI/bge-m3. The ETL mixin constructs TextEmbeddingGenerator, whose SentenceTransformer.encode returns dense sentence embeddings. Keep this backend and the two-entry in-process LRU. No sparse or multi-vector output, schema migration or model switch for existing datasets. Never mix embeddings from different models in one retrieval space.

## Cache decision

A. Recommended. Require HF_HUB_CACHE for ETL embedding runs, pointing to an absolute persistent shared directory such as /srv/niagads/models. Pass the resolved path as cache_folder in the generator and include it in the LRU key. Preserve standalone callers' library defaults when unset. Validate configuration before loading and surface access failures. Provision a trusted writer group with inherited permissions and filesystem locking across hosts. Keep credentials private. Configure HF_MODULES_CACHE separately for remote code if required. A warm run may check metadata and download changed revisions.

B. Preload approved pinned snapshots with one deployment job. Mount them read-only and load local paths offline. This prevents runtime network checks and untrusted writes but requires explicit refreshes and fails on missing snapshots.

C. For hosts without shared storage, distribute versioned snapshots from an artifact store to persistent per-host volumes. This duplicates storage and requires synchronization.

## Steps after approval

- [x] In test/components/niagads/nlp/test_embeddings.py mock SentenceTransformer. Verify model ID, CPU, single and batch shapes, normalization, list and array modes, and unchanged LFM behavior. Test cache path forwarding, reuse and isolation. Run targeted pytest and identify existing passes and missing behavior.
- [x] In components/niagads/nlp/embeddings.py document BGE-M3 selection and use the existing dense encode path. Correct any demonstrated incompatibility. Implement the approved cache option. For A enforce ETL configuration in components/niagads/etl/plugins/mixins.py and cover missing and invalid paths in pytest. Check direct loader callers.
- [x] Document setup and migration in bases/niagads/genomicsdb_etl/README.md. Verify vector column compatibility before recommending a loader switch.
- [x] Run poetry run pytest -q test/components/niagads/nlp/test_embeddings.py from the Python 3.12 monorepo root. With weights available run an opt-in CPU smoke test for finite normalized 1024-dimensional vectors, then reload in a fresh offline process using the same cache. Report skips separately.
- [x] Check formatting, git diff --check and review the diff. Commit and push feature/bge-m3 to origin for review.

Approved revision — use HF_HUB_CACHE in option A and omit named prompts for BGE-M3. Keep HF_HOME private.
