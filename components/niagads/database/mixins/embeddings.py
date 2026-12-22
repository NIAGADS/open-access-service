"""
EmbeddingMixin for vector search tables in GenomicsDB.

Defines reusable ORM fields and index utilities for storing and searching vector embeddings
using pgvector and HNSW indexes. Includes embedding metadata, model tracking, and ETL run linkage.
"""

import re
from datetime import datetime
from hashlib import sha256

from niagads.common.nlp.llm_types import LLM
from niagads.database.genomicsdb.schema.admin.helpers import etlrun_fk_column
from niagads.database.helpers import datetime_column
from pgvector.sqlalchemy import BIT, HALFVEC
from sqlalchemy import Index, String, cast, column, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.expression import Grouping

EMBEDDING_INDEX_MODELS: dict[LLM, int] = {LLM.BGE_M3: 1024}


class EmbeddingMixin:
    __abstract__ = True

    embedding: Mapped[list[float]] = mapped_column(HALFVEC(), nullable=True)
    embedding_model: Mapped[str] = mapped_column(String(250), nullable=True, index=True)
    embedding_date: Mapped[datetime] = datetime_column(nullable=True)
    embedding_run_id: Mapped[int] = etlrun_fk_column(nullable=True)

    @classmethod
    def configured_indexes(cls, schema: str, table: str) -> tuple[Index, ...]:
        """Declare the configured model indexes in an ORM table's metadata."""
        return tuple(
            index
            for model, dimensions in EMBEDDING_INDEX_MODELS.items()
            for index in cls.get_indexes(schema, table, str(model), dimensions)
        )

    @classmethod
    def get_indexes(
        cls, schema: str, table: str, model_name: str, dimensions: int
    ) -> tuple[Index, ...]:
        """Build a partial binary HNSW index for one embedding model."""
        if not model_name.strip() or len(model_name) > 250:
            raise ValueError("Expected an embedding model name of 1 to 250 characters")
        if type(dimensions) is not int or not 1 <= dimensions <= 16000:
            raise ValueError("halfvec dimensions must be between 1 and 16000")

        # Keep a readable prefix and distinguish names after normalization or truncation.
        identity = f"{schema}.{table}.{model_name}.{dimensions}"
        prefix = re.sub(r"[^a-z0-9]+", "_", f"ix_{schema}_{table}_{model_name}".lower())
        digest = sha256(identity.encode()).hexdigest()[:12]
        embedding = column("embedding", HALFVEC())
        bits = Grouping(cast(func.binary_quantize(embedding), BIT(dimensions))).label(
            "bits"
        )
        return (
            Index(
                f"{prefix[:50]}_{digest}",
                bits,
                postgresql_using="hnsw",
                postgresql_ops={"bits": "bit_hamming_ops"},
                postgresql_where=(column("embedding_model") == model_name)
                & embedding.is_not(None),
            ),
        )
