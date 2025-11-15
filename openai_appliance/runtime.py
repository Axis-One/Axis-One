"""llama.cpp runtime wrapper for chat completions."""

from __future__ import annotations

import threading
from typing import Dict, Iterable, Iterator, List, Mapping, Optional, Union

try:
    from llama_cpp import Llama
except ImportError as exc:  # pragma: no cover - import-time guard
    raise RuntimeError(
        "llama-cpp-python is required to run the OpenAI appliance. Install it via pip install llama-cpp-python."
    ) from exc

from .config import ModelConfig
from .metrics import set_model_loaded


_ALLOWED_COMPLETION_PARAMS = {
    "max_tokens",
    "temperature",
    "top_p",
    "top_k",
    "repeat_penalty",
    "presence_penalty",
    "frequency_penalty",
}


class LlamaRuntime:
    """Thin wrapper around :class:`llama_cpp.Llama` with thread-safety."""

    def __init__(self, config: ModelConfig) -> None:
        self._config = config
        self._llama = Llama(
            model_path=str(config.path),
            n_threads=config.num_threads,
            n_ctx=config.context_window,
            verbose=False,
        )
        self._lock = threading.Lock()
        self._closed = False

    @property
    def model_id(self) -> str:
        return self._config.id

    @property
    def default_max_tokens(self) -> int:
        return self._config.max_tokens

    @property
    def is_closed(self) -> bool:
        return self._closed

    def _build_params(self, overrides: Optional[Mapping[str, object]] = None) -> Dict[str, object]:
        params: Dict[str, object] = {"max_tokens": self._config.max_tokens}
        if overrides:
            for key, value in overrides.items():
                if key in _ALLOWED_COMPLETION_PARAMS and value is not None:
                    params[key] = value
        return params

    def generate_chat_completion(
        self,
        messages: List[Mapping[str, str]],
        params: Optional[Mapping[str, object]] = None,
        stream: bool = False,
    ) -> Union[Iterable[Dict[str, object]], Dict[str, object]]:
        """Generate a chat completion response."""

        if self._closed:
            raise RuntimeError(f"Runtime for model '{self._config.id}' has been closed.")

        llama_params = self._build_params(params)

        if stream:
            def _generator() -> Iterator[Dict[str, object]]:
                with self._lock:
                    if self._closed:
                        raise RuntimeError(
                            f"Runtime for model '{self._config.id}' has been closed."
                        )
                    for chunk in self._llama.create_chat_completion(
                        messages=messages,
                        stream=True,
                        **llama_params,
                    ):
                        yield chunk

            return _generator()

        with self._lock:
            if self._closed:
                raise RuntimeError(f"Runtime for model '{self._config.id}' has been closed.")
            return self._llama.create_chat_completion(
                messages=messages,
                stream=False,
                **llama_params,
            )

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            llama = self._llama
            self._llama = None  # type: ignore[assignment]

        if llama is not None and hasattr(llama, "close"):
            try:
                llama.close()  # type: ignore[attr-defined]
            except Exception:  # pragma: no cover - best-effort cleanup
                pass


class RuntimeCache:
    """Cache of instantiated runtimes keyed by model identifier."""

    def __init__(self) -> None:
        self._runtimes: Dict[str, LlamaRuntime] = {}
        self._lock = threading.Lock()

    def get_or_create(self, config: ModelConfig) -> LlamaRuntime:
        with self._lock:
            runtime = self._runtimes.get(config.id)
            if runtime is None or runtime.is_closed:
                runtime = LlamaRuntime(config)
                self._runtimes[config.id] = runtime
                set_model_loaded(config.id, True)
            return runtime

    def unload(self, model_id: str) -> None:
        with self._lock:
            runtime = self._runtimes.pop(model_id, None)

        if runtime is not None:
            runtime.close()
            set_model_loaded(model_id, False)

    def loaded_model_ids(self) -> List[str]:
        with self._lock:
            return [model_id for model_id, runtime in self._runtimes.items() if runtime and not runtime.is_closed]
