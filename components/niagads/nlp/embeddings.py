from functools import lru_cache
from hashlib import sha256
from typing import Union

from niagads.common.core import ComponentBaseMixin
from niagads.common.nlp.llm_types import LLM, NLPModelType
from niagads.nlp.llm_types import validate_model
from sentence_transformers import SentenceTransformer


class TextEmbeddingGenerator(ComponentBaseMixin):
    """Calculate and cache text embeddings using SentenceTransformer."""

    def __init__(
        self,
        model: LLM | str = LLM.LFM2_5_EMBEDDING_350M,
        *,
        force_cpu: bool = False,
        model_cache: str = None,
    ):
        super().__init__()
        self.__model_id = validate_model(model, NLPModelType.EMBEDDING)
        self.__model = self.__initialize_model(self.__model_id, force_cpu, model_cache)

    @property
    def max_sequence_length(self) -> int:
        """Return the model's input token limit."""
        return self.__model.max_seq_length

    @property
    def tokenizer(self):
        """Return the model tokenizer."""
        return self.__model.tokenizer

    def token_count(self, text: str) -> int:
        """Count input tokens, including special tokens, without truncation."""
        return len(self.__model.tokenizer.encode(text, truncation=False))

    @property
    def is_cpu_limited(self):
        return str(self.__model.device).startswith("cpu")

    @staticmethod
    @lru_cache(maxsize=2)
    def __initialize_model(
        model: LLM | str, force_cpu: bool, cache_folder: str | None
    ) -> SentenceTransformer:
        """
        Get or load a cached SentenceTransformer model.

        Args:
            model (LLM | str): The embedding model to load.
            force_cpu: Restrict inference to CPU.
            cache_folder: Shared Hub path or None for library defaults.

        Returns:
            SentenceTransformer: The loaded model instance (cached).
        """
        model_kwargs = {}
        if cache_folder:
            model_kwargs["cache_folder"] = cache_folder
        if force_cpu:
            model_kwargs["device"] = "cpu"

        if model == LLM.LFM2_5_EMBEDDING_350M:
            model_kwargs["trust_remote_code"] = True

        return SentenceTransformer(str(model), **model_kwargs)

    @staticmethod
    def list_registered_models():
        return LLM.list(NLPModelType.EMBEDDING)

    def generate(
        self,
        text: Union[str, list[str]],
        *,
        normalize: bool = True,
        as_list: bool = True,
        prompt_name: str = None,
    ) -> list:
        """
        Calculate a text embedding using SentenceTransformer.

        Args:
            text (str, list[str]): The input text or a list of input texts to embed.
            normalize (bool): Whether to normalize the embedding to unit length. Defaults to True.
                Set to True for cosine similarity operations (e.g., pgvector cosine_distance),
                as normalized vectors ensure fair comparison regardless of text length and enable
                efficient distance computation. Set to False only when using Euclidean distance
                or when magnitude carries semantic meaning.
            prompt_name (Optional, str): Name of the prompt to use when supported.
            as_list (bool): Whether to return the embedding as a Python list. Defaults to True.
                Set to True for database storage and JSON serialization. Set to False to return
                the raw NumPy array for performance-critical operations.

        Returns:
            list[float] or numpy array: The embedding vector as a list of floats (if as_list=True)
                or as a NumPy array (if as_list=False).

        Raises:
            ValueError: If the model is not a valid embedding model.
        """
        if prompt_name and self.__model_id != LLM.BGE_M3:
            embedding = self.__model.encode(
                text, normalize_embeddings=normalize, prompt_name=prompt_name
            )
        else:
            embedding = self.__model.encode(text, normalize_embeddings=normalize)
        if isinstance(text, str):
            return embedding.tolist() if as_list else embedding
        else:
            return [e.tolist() for e in embedding] if as_list else embedding

    @staticmethod
    def hash_text(text: str) -> bytes:
        """
        Generate SHA256 hash of input text.

        Args:
            text (str): The text to hash.

        Returns:
            bytes: SHA256 hash digest (32 bytes).
        """
        return sha256(text.encode("utf-8")).digest()
