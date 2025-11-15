"""Unit tests for FastAPI endpoints using lightweight runtime stubs."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List

import pytest
from fastapi.testclient import TestClient


class DummyRuntime:
    def __init__(self) -> None:
        self.calls: List[Dict[str, Any]] = []
        self.response: Dict[str, Any] = {
            "choices": [
                {"index": 0, "message": {"role": "assistant", "content": "stub"}, "finish_reason": "stop"}
            ],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        }

    def generate_chat_completion(
        self,
        messages: List[Dict[str, str]],
        params: Dict[str, Any] | None = None,
        stream: bool = False,
    ) -> Dict[str, Any] | Iterable[Dict[str, Any]]:
        call = {"messages": messages, "params": params or {}, "stream": stream}
        self.calls.append(call)
        if stream:
            return iter([self.response])
        return self.response


class DummyRuntimeCache:
    def __init__(self, runtime: DummyRuntime) -> None:
        self.runtime = runtime

    def get_or_create(self, config: Any) -> DummyRuntime:  # noqa: D401 - simple stub
        return self.runtime

    def unload(self, model_id: str) -> None:  # noqa: D401 - unused in tests
        return None

    def loaded_model_ids(self) -> List[str]:
        return []


class DummyEmbeddingRuntime:
    def __init__(self) -> None:
        self.model_id = "local-embedding"
        self.calls: List[List[str]] = []
        self.embeddings: List[List[float]] = [[0.1, 0.2, 0.3]]
        self.total_tokens: int = 3

    def embed(self, inputs: List[str]) -> tuple[List[List[float]], int]:
        self.calls.append(inputs)
        return self.embeddings, self.total_tokens


@pytest.fixture
def api_test_client(api_module, monkeypatch: pytest.MonkeyPatch):
    runtime = DummyRuntime()
    runtime_cache = DummyRuntimeCache(runtime)
    embedding_runtime = DummyEmbeddingRuntime()

    monkeypatch.setattr(api_module, "_RUNTIME_CACHE", runtime_cache)
    monkeypatch.setattr(api_module, "_EMBEDDING_RUNTIME", embedding_runtime)

    client = TestClient(api_module.app)
    headers = {"Authorization": "Bearer test-api-key"}
    return client, headers, runtime, embedding_runtime


def test_chat_completions_returns_response(api_test_client):
    client, headers, runtime, _ = api_test_client
    runtime.response = {
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "pong"},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 4, "completion_tokens": 2, "total_tokens": 6},
    }
    payload = {
        "model": "local-llama",
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 5,
        "temperature": 0.1,
    }

    response = client.post("/v1/chat/completions", json=payload, headers=headers)

    assert response.status_code == 200
    data = response.json()
    assert data["choices"][0]["message"]["content"] == "pong"
    assert data["usage"]["total_tokens"] == 6
    assert runtime.calls[0]["params"]["max_tokens"] == 5


def test_embeddings_endpoint_returns_vectors(api_test_client):
    client, headers, _, embedding_runtime = api_test_client
    embedding_runtime.embeddings = [[0.5, 0.5]]
    embedding_runtime.total_tokens = 7

    response = client.post(
        "/v1/embeddings",
        json={"model": embedding_runtime.model_id, "input": "describe"},
        headers=headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["data"][0]["embedding"] == [0.5, 0.5]
    assert embedding_runtime.calls == [["describe"]]
    assert data["usage"]["total_tokens"] == 7
