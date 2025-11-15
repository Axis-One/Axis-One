"""Tests for the in-memory model registry."""

from __future__ import annotations

from pathlib import Path

import pytest

from openai_appliance.config import ModelConfig
from openai_appliance.registry import ModelRegistry


def _model(model_id: str) -> ModelConfig:
    return ModelConfig(
        id=model_id,
        path=Path(f"/models/{model_id}.gguf"),
        num_threads=2,
        max_tokens=128,
        context_window=2048,
    )


def test_get_model_returns_default_when_unspecified():
    registry = ModelRegistry([_model("alpha"), _model("beta")], default_model_id="alpha")

    default_model = registry.get_model()

    assert default_model.id == "alpha"


def test_set_default_switches_active_model():
    registry = ModelRegistry([_model("alpha"), _model("beta")], default_model_id="alpha")

    registry.set_default("beta")
    selected = registry.get_model()

    assert selected.id == "beta"


def test_remove_default_model_raises_error():
    registry = ModelRegistry([_model("alpha"), _model("beta")], default_model_id="alpha")

    with pytest.raises(ValueError):
        registry.remove_model("alpha")


def test_add_duplicate_model_is_rejected():
    registry = ModelRegistry([_model("alpha")], default_model_id="alpha")

    with pytest.raises(ValueError):
        registry.add_model(_model("alpha"))
