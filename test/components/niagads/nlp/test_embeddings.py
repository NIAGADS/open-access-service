import asyncio
import os
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pytest
from niagads.etl.plugins.mixins import EmbeddingGeneratorContextMixin
from niagads.nlp.embeddings import TextEmbeddingGenerator
from niagads.nlp.llm_types import LLM


@pytest.fixture
def transformer(monkeypatch, tmp_path):
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path))
    monkeypatch.setenv("SENTENCE_TRANSFORMERS_HOME", str(tmp_path / "other"))
    initialize = TextEmbeddingGenerator._TextEmbeddingGenerator__initialize_model
    initialize.cache_clear()
    with patch("niagads.nlp.embeddings.SentenceTransformer") as constructor:
        yield constructor
    initialize.cache_clear()


@pytest.mark.parametrize("role", [None, "query", "document"])
def test_dense_bge_m3(transformer, tmp_path, role):
    generator = TextEmbeddingGenerator(LLM.BGE_M3, force_cpu=True)
    transformer.assert_called_once_with(
        "BAAI/bge-m3", device="cpu", cache_folder=str(tmp_path)
    )
    encode = transformer.return_value.encode
    vector = np.ones(1024)
    encode.return_value = vector
    assert generator.generate("APOE", prompt_name=role) == vector.tolist()
    encode.assert_called_once_with("APOE", normalize_embeddings=True)

    texts = ["APOE", "APP"]
    encode.return_value = np.ones((2, 1024))
    assert (
        generator.generate(texts, normalize=False, as_list=False) is encode.return_value
    )
    encode.assert_called_with(texts, normalize_embeddings=False)
    assert generator.generate(texts) == encode.return_value.tolist()


def test_default_model_and_cache_identity(transformer, monkeypatch, tmp_path):
    TextEmbeddingGenerator()
    TextEmbeddingGenerator().generate("APOE", prompt_name="document")
    transformer.assert_called_once_with(
        "LiquidAI/LFM2.5-Embedding-350M",
        trust_remote_code=True,
        cache_folder=str(tmp_path),
    )
    transformer.return_value.encode.assert_called_once_with(
        "APOE", normalize_embeddings=True, prompt_name="document"
    )
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "new"))
    TextEmbeddingGenerator()
    assert transformer.call_count == 2
    assert transformer.call_args.kwargs["cache_folder"] == str(tmp_path / "new")


@pytest.mark.parametrize("path", [None, "", "relative"])
def test_etl_optional_cache(transformer, monkeypatch, path):
    if path is None:
        monkeypatch.delenv("HF_HUB_CACHE")
    else:
        monkeypatch.setenv("HF_HUB_CACHE", path)
    transformer.return_value.max_seq_length = 8192
    loader = EmbeddingGeneratorContextMixin()
    loader._params = SimpleNamespace(
        embedding_model=LLM.BGE_M3, embedding_force_cpu=True, embedding_batch_size=16
    )
    asyncio.run(loader.on_run_start(None))
    kwargs = {"cache_folder": path} if path else {}
    transformer.assert_called_once_with("BAAI/bge-m3", device="cpu", **kwargs)


@pytest.mark.skipif(
    os.getenv("RUN_BGE_M3") != "1", reason="requires cached BGE-M3 weights"
)
def test_cached_bge_m3_cpu():
    generator = TextEmbeddingGenerator(LLM.BGE_M3, force_cpu=True)
    vectors = generator.generate(["APOE", "APP"], as_list=False)
    assert vectors.shape == (2, 1024)
    assert np.isfinite(vectors).all()
    np.testing.assert_allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-5)


def test_etl_loaders_share_cache_across_memory_resets(transformer, tmp_path):
    transformer.return_value.max_seq_length = 8192
    for _ in range(2):
        TextEmbeddingGenerator._TextEmbeddingGenerator__initialize_model.cache_clear()
        loader = EmbeddingGeneratorContextMixin()
        loader._params = SimpleNamespace(
            embedding_model=LLM.BGE_M3,
            embedding_force_cpu=True,
            embedding_batch_size=16,
        )
        asyncio.run(loader.on_run_start(None))
        transformer.assert_called_with(
            "BAAI/bge-m3", device="cpu", cache_folder=str(tmp_path)
        )
    assert transformer.call_count == 2
