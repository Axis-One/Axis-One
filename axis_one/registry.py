"""Simple in-memory model registry backed by configuration."""

from __future__ import annotations

from typing import Dict, Iterable, List, Optional

from .config import ModelConfig


class ModelRegistry:
    """Registry for configured models with default selection."""

    def __init__(self, models: Iterable[ModelConfig], default_model_id: str) -> None:
        self._models: Dict[str, ModelConfig] = {model.id: model for model in models}
        if not self._models:
            raise ValueError("Model registry requires at least one model configuration.")

        if default_model_id not in self._models:
            raise KeyError(f"Default model '{default_model_id}' not found in registry.")

        self._default_model_id = default_model_id

    @property
    def default_model_id(self) -> str:
        return self._default_model_id

    def list_models(self) -> List[ModelConfig]:
        return list(self._models.values())

    def get_model(self, model_id: Optional[str] = None) -> ModelConfig:
        resolved_model_id = model_id or self._default_model_id
        try:
            return self._models[resolved_model_id]
        except KeyError as exc:  # pragma: no cover - simple passthrough guard
            raise KeyError(f"Model '{resolved_model_id}' is not registered.") from exc

    def set_default(self, model_id: str) -> None:
        if model_id not in self._models:
            raise KeyError(f"Model '{model_id}' is not registered.")
        self._default_model_id = model_id

    def add_model(self, model: ModelConfig) -> None:
        if model.id in self._models:
            raise ValueError(f"Model '{model.id}' is already registered.")
        self._models[model.id] = model

    def remove_model(self, model_id: str) -> None:
        if model_id == self._default_model_id:
            raise ValueError("Cannot remove the default model from the registry.")
        self._models.pop(model_id, None)
