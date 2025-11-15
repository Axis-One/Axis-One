"""Embedding runtime backed by Hugging Face Transformers."""

from __future__ import annotations

import threading
from typing import List, Sequence, Tuple

import torch
from transformers import AutoModel, AutoTokenizer

from .config import EmbeddingConfig


class EmbeddingRuntime:
    """Generate text embeddings using a Transformer encoder."""

    def __init__(self, config: EmbeddingConfig) -> None:
        self._config = config
        self._device = torch.device(config.device)
        self._tokenizer = AutoTokenizer.from_pretrained(config.model_name)
        self._model = AutoModel.from_pretrained(config.model_name).to(self._device)
        self._model.eval()
        self._lock = threading.Lock()

    @property
    def model_id(self) -> str:
        return self._config.id

    def embed(self, inputs: Sequence[str]) -> Tuple[List[List[float]], int]:
        """Return embeddings and total token count for the provided inputs."""

        text_inputs = list(inputs)
        if not text_inputs:
            return [], 0

        with self._lock:
            encoded = self._tokenizer(
                text_inputs,
                padding=True,
                truncation=True,
                return_tensors="pt",
            )
            encoded = {key: tensor.to(self._device) for key, tensor in encoded.items()}

            with torch.no_grad():
                model_output = self._model(**encoded)
                last_hidden = model_output.last_hidden_state
                pooled = last_hidden.mean(dim=1)
                if self._config.normalize:
                    pooled = torch.nn.functional.normalize(pooled, p=2, dim=1)

            embeddings = pooled.cpu().tolist()

        total_tokens = int(sum(int(length) for length in encoded["attention_mask"].sum(dim=1)))

        return embeddings, total_tokens


def ensure_iterable_text(input_data: str | Sequence[str]) -> List[str]:
    if isinstance(input_data, str):
        return [input_data]

    values = list(input_data)
    if not all(isinstance(item, str) for item in values):
        raise TypeError("All embedding inputs must be strings")
    return values

