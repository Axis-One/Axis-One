"""pytest configuration and utilities for the OpenAI appliance tests."""

from __future__ import annotations

import os
import sys
import types
from typing import Any, Iterable, List


# Ensure the application sees deterministic credentials during tests.
os.environ.setdefault("OPENAI_APPLIANCE_API_KEY", "test-api-key")
os.environ.setdefault("OPENAI_APPLIANCE_ADMIN_PASSWORD", "test-admin-password")


# Provide a lightweight llama.cpp stub so importing runtime modules does not require
# the native dependency to be installed in the test environment.
if "llama_cpp" not in sys.modules:
    llama_stub = types.ModuleType("llama_cpp")

    class _StubLlama:
        def __init__(self, *args: Any, **kwargs: Any) -> None:  # noqa: D401 - simple stub
            self._responses: Iterable[dict[str, Any]] | dict[str, Any] = {}

        def create_chat_completion(self, *args: Any, **kwargs: Any) -> Any:  # noqa: D401 - simple stub
            return self._responses

        def close(self) -> None:  # noqa: D401 - simple stub
            return None

    llama_stub.Llama = _StubLlama  # type: ignore[attr-defined]
    sys.modules["llama_cpp"] = llama_stub


# Stub out the embeddings module to avoid importing torch/transformers during tests.
if "openai_appliance.embeddings" not in sys.modules:
    embeddings_stub = types.ModuleType("openai_appliance.embeddings")

    class _StubEmbeddingRuntime:
        def __init__(self, config: Any) -> None:
            self.model_id = getattr(config, "id", "test-embedding")
            self._config = config

        def embed(self, inputs: Iterable[str]) -> tuple[List[List[float]], int]:
            values = list(inputs)
            return [[0.0] * 4 for _ in values], len(values)

    def _ensure_iterable_text(input_data: str | Iterable[str]) -> List[str]:
        if isinstance(input_data, str):
            return [input_data]
        values = list(input_data)
        if not all(isinstance(item, str) for item in values):
            raise TypeError("All embedding inputs must be strings")
        return values

    embeddings_stub.EmbeddingRuntime = _StubEmbeddingRuntime  # type: ignore[attr-defined]
    embeddings_stub.ensure_iterable_text = _ensure_iterable_text  # type: ignore[attr-defined]
    sys.modules["openai_appliance.embeddings"] = embeddings_stub


import importlib


import pytest


@pytest.fixture
def api_module(monkeypatch: pytest.MonkeyPatch):
    """Reload the API module with the stubbed dependencies."""

    import openai_appliance.api as api

    return importlib.reload(api)
