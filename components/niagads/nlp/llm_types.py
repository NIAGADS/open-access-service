"""Validate model selections, including external Hugging Face identifiers."""

import warnings

from niagads.common.nlp.llm_types import LLM, NLPModelType
from transformers import AutoConfig

__all__ = ["LLM", "NLPModelType", "validate_model"]


def validate_model(model: LLM | str, model_type: NLPModelType) -> LLM | str:
    """Validate a registered model or look up an external Hugging Face model.

    Args:
        model: Enum member, member name, or Hugging Face model identifier.
        model_type: Required task for a registered model.

    Returns:
        The registered enum member or the external identifier. For external
        models, loading the configuration alone cannot verify task support.

    Raises:
        ValueError: The registered model has the wrong type or the external
            configuration could not be loaded.
    """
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
