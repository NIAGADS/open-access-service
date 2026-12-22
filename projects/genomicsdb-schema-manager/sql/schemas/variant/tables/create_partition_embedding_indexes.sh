#!/usr/bin/env bash
# Create one partial HNSW index per chromosome after bulk loading.
# INDEX_NAME is a base name. Each index gets a _<partition> suffix.
set -euo pipefail

if (( $# < 3 || $# > 4 )); then
    echo "Usage: $0 INDEX_NAME MODEL_NAME DIMENSIONS [RESUME_FROM]" >&2
    exit 2
fi

index_base=$1
model=$2
dimensions=$3
resume_from=${4:-}
if [[ ! $index_base =~ ^[a-zA-Z_][a-zA-Z_0-9]*$ ||
      ! $model =~ [^[:space:]] || ${#model} -gt 250 ||
      ! $dimensions =~ ^[1-9][0-9]{0,4}$ ]] || (( dimensions > 16000 )); then
    echo "Expected a simple index name, a model identifier and 1–16000 dimensions" >&2
    exit 2
fi

: "${DATABASE_URI:?Set DATABASE_URI to the target GenomicsDB connection URI}"
uri=${DATABASE_URI/localhost/host.docker.internal}
uri=${uri/127.0.0.1/host.docker.internal}
pool_size=6
error_log=variant_embedding_index_build_errors.log

docker_psql() {
    docker run --rm -i --add-host=host.docker.internal:host-gateway postgres:18 \
        psql "$uri" -X -qAt -v ON_ERROR_STOP=1 "$@"
}

# Capture the exit status of discovery before scheduling any builds.
partitions=$(docker_psql <<'SQL'
SELECT n.nspname || '.' || c.relname
FROM pg_inherits i
JOIN pg_class c ON c.oid = i.inhrelid
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE i.inhparent = 'variant.variant'::regclass
ORDER BY c.relname;
SQL
)
if [[ -z $partitions ]]; then
    echo "No partitions found for variant.variant" >&2
    exit 1
fi

targets=()
while IFS= read -r target; do
    table=${target##*.}
    if [[ ! $target =~ ^[a-zA-Z_][a-zA-Z_0-9]*\.[a-zA-Z_][a-zA-Z_0-9]*$ ]] ||
        (( ${#index_base} + 1 + ${#table} > 63 )); then
        echo "Unsupported partition name or index name too long for $target" >&2
        exit 1
    fi
    if [[ -n $resume_from && $resume_from != "$target" && $resume_from != "$table" ]]; then
        continue
    fi
    resume_from=
    targets+=("$target")
done <<< "$partitions"
if [[ -n $resume_from ]]; then
    echo "Unknown resume partition: $resume_from" >&2
    exit 1
fi

build_index() {
    local target=$1 table=${1##*.} schema=${1%.*}
    local idx=${index_base}_${table}
    echo "Checking $schema.$idx on $target"
    docker_psql -v schema="$schema" -v table="$table" -v idx="$idx" \
        -v model="$model" -v dimensions="$dimensions" <<'SQL'
SELECT to_regclass(format('%I.%I', :'schema', :'idx')) IS NOT NULL AS present
\gset
SELECT format('USING hnsw ((binary_quantize(embedding)::bit(%s)) bit_hamming_ops)
               WHERE embedding_model = %L AND embedding IS NOT NULL',
               :dimensions, :'model') AS definition
\gset
\if :present
    -- Compare server-normalized expressions on an empty temporary table.
    CREATE TEMP TABLE expected_embedding (embedding halfvec, embedding_model varchar(250));
    CREATE INDEX expected_hnsw ON expected_embedding :definition;
    SELECT EXISTS (
        SELECT FROM pg_index actual
        JOIN pg_index expected ON expected.indexrelid = 'pg_temp.expected_hnsw'::regclass
        WHERE actual.indexrelid = format('%I.%I', :'schema', :'idx')::regclass
          AND actual.indrelid = format('%I.%I', :'schema', :'table')::regclass
          AND actual.indisvalid AND actual.indisready
          AND actual.indclass = expected.indclass
          AND pg_get_expr(actual.indexprs, actual.indrelid) = pg_get_expr(expected.indexprs, expected.indrelid)
          AND pg_get_expr(actual.indpred, actual.indrelid) = pg_get_expr(expected.indpred, expected.indrelid)
    ) AS matches
    \gset
    \if :matches
        \echo Skipping matching index :idx
    \else
        DO $$ BEGIN RAISE EXCEPTION 'Existing index is invalid or conflicts with requested definition'; END $$;
    \endif
\else
    SET maintenance_work_mem = '8GB';
    SET max_parallel_maintenance_workers = 3;
    SET max_parallel_workers = 3;
    CREATE INDEX :"idx" ON :"schema".:"table" :definition;
    \echo Created :idx
\endif
SQL
}

failed=0
pids=()
for target in "${targets[@]}"; do
    (
        if ! build_index "$target" 2>>"$error_log"; then
            echo "Failed: $target ($index_base)" | tee -a "$error_log" >&2
            exit 1
        fi
    ) &
    pids+=("$!")
    if (( ${#pids[@]} == pool_size )); then
        wait "${pids[0]}" || failed=1
        pids=("${pids[@]:1}")
    fi
done
for pid in "${pids[@]}"; do
    wait "$pid" || failed=1
done
if (( failed )); then
    echo "Partition build failed. See $error_log" >&2
    exit 1
fi
