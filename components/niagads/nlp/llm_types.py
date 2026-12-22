"""Validate model selections, including external Hugging Face identifiers."""

import warnings

from niagads.common.nlp.llm_types import LLM, NLPModelType
from transformers import AutoConfig

__all__ = ["LLM", "NLPModelType", "validate_model"]


def validate_model(model: LLM | str, model_type: NLPModelType) -> LLM | str:
    """Check registered model types locally and resolve unknown IDs on Hugging Face."""
    try:
        registered = LLM(model)
    except ValueError:
        registered = next((item for item in LLM if str(item) == model), None)

    if registered is not None:
        return LLM.validate(registered, model_type)

    try:
        AutoConfig.from_pretrained(model)
    except (OSError, ValueError) as err:
        raise ValueError(
            f"Could not load the Hugging Face configuration for '{model}'."
        ) from err

    warnings.warn(
        f"Unregistered Hugging Face model '{model}'. Verify that it supports "
        f"{model_type.name.lower()} before use.",
        stacklevel=2,
    )
    return model
