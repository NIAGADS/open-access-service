"""Half-precision embedding storage and model-specific indexes for GenomicsDB.

Defines reusable ORM fields and index utilities for storing and searching vector embeddings
using pgvector and HNSW indexes. Includes embedding metadata, model tracking, and ETL run linkage.

Attributes:
    EMBEDDING_INDEX_MODELS: Maps each model indexed through ORM metadata to
        its output dimension. Variant partitions use separate tuning scripts.
"""

from collections.abc import Iterator
from datetime import datetime

from niagads.common.nlp.llm_types import LLM
from niagads.database.genomicsdb.schema.admin.helpers import etlrun_fk_column
from niagads.database.helpers import datetime_column
from pgvector.sqlalchemy import BIT, HALFVEC
from sqlalchemy import Index, String, cast, column, func
from sqlalchemy.orm import Mapped, mapped_column

EMBEDDING_INDEX_MODELS: dict[LLM, int] = {LLM.BGE_M3: 1024}


class EmbeddingMixin:
    """Store embeddings of different dimensions alongside their provenance.

    Attributes:
        embedding: Half-precision vector with no fixed column dimension.
        embedding_model: Canonical identifier of the model that produced the vector.
        embedding_date: Date and time the embedding was generated.
        embedding_run_id: ETL run that generated the embedding.
    """

    __abstract__ = True

    embedding: Mapped[list[float]] = mapped_column(HALFVEC(), nullable=True)
    embedding_model: Mapped[str] = mapped_column(String(250), nullable=True, index=True)
    embedding_date: Mapped[datetime] = datetime_column(nullable=True)
    embedding_run_id: Mapped[int] = etlrun_fk_column(nullable=True)

    @classmethod
    def get_indexes(cls, schema: str, table: str) -> Iterator[Index]:
        """Generate one partial HNSW index per entry in EMBEDDING_INDEX_MODELS.

        Each index covers non-null embeddings for one model. Its binary
        expression uses one bit per dimension for Hamming distance searches.
        The stored vector remains available for cosine reranking.

        Args:
            schema: Schema name used in the index name.
            table: Unqualified table name used in the index name.

        Returns:
            An iterator of SQLAlchemy indexes to expand into __table_args__.
        """
        embedding_col = column("embedding")
        return (
            Index(
                f"ix_{schema}_{table}_embedding_{model.name.lower()}",
                cast(func.binary_quantize(embedding_col), BIT(dimensions)).label(
                    "bits"
                ),
                postgresql_using="hnsw",
                postgresql_ops={"bits": "bit_hamming_ops"},
                postgresql_where=(column("embedding_model") == str(model))
                & embedding_col.is_not(None),
            )
            for model, dimensions in EMBEDDING_INDEX_MODELS.items()
        )
