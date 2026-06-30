"""
Utility functions for LLM providers.
"""

import logging
import json
import os
import re
from typing import Any, Dict, Optional
from models import ModelProvider, OllamaProvider, GeminiProvider
from prompt import MODEL_PROVIDER_MAPPING, GEMINI_API_KEY

logger = logging.getLogger(__name__)


def extract_json_from_response(response_text: str) -> str:
    """
    Extract JSON content from markdown code blocks.

    Args:
        response_text: Text that may contain JSON wrapped in markdown code blocks

    Returns:
        Text with markdown code block syntax removed
    """

    response_text = re.sub(
        r"<think>.*?</think>", "", response_text.strip(), flags=re.IGNORECASE | re.DOTALL
    ).strip()

    fence = re.search(
        r"```(?:json)?\s*(.*?)```", response_text, re.IGNORECASE | re.DOTALL
    )
    if fence:
        response_text = fence.group(1).strip()

    decoder = json.JSONDecoder()
    for index, char in enumerate(response_text):
        if char not in "{[":
            continue
        try:
            _, end = decoder.raw_decode(response_text[index:])
            return response_text[index : index + end]
        except json.JSONDecodeError:
            continue

    return response_text


def initialize_llm_provider(model_name: str) -> Any:
    """
    Initialize the appropriate LLM provider based on the model name.

    Args:
        model_name: The name of the model to use

    Returns:
        An initialized LLM provider (either OllamaProvider or GeminiProvider)
    """
    provider_name = os.getenv("LLM_PROVIDER", "").lower()
    if provider_name in {provider.value for provider in ModelProvider}:
        model_provider = ModelProvider(provider_name)
    else:
        model_provider = MODEL_PROVIDER_MAPPING.get(model_name, ModelProvider.OLLAMA)

    if model_provider == ModelProvider.GEMINI:
        if not GEMINI_API_KEY:
            logger.warning("⚠️ Gemini API key not found. Falling back to Ollama.")
        else:
            logger.info(f"🔄 Using Google Gemini API provider with model {model_name}")
            return GeminiProvider(api_key=GEMINI_API_KEY)
    else:
        logger.info(f"🔄 Using Ollama provider with model {model_name}")
    return OllamaProvider()
