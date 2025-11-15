"""FastAPI application implementing the minimal OpenAI-compatible endpoints."""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, AsyncIterable, Dict, List

from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .auth import (
    authenticate_admin,
    create_admin_token,
    get_admin_session,
    get_api_key,
    init_auth,
)
from .config import Settings, load_settings
from .embeddings import EmbeddingRuntime, ensure_iterable_text
from .metrics import (
    CONTENT_TYPE_LATEST,
    export_metrics,
    initialize_model_metrics,
    record_chat_completion_metrics,
    record_embedding_metrics,
)
from .ota import OTAStatus, OTAUnavailableError, OTAUpdater
from .registry import ModelRegistry
from .runtime import RuntimeCache
from .schemas import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    DashboardLogResponse,
    DashboardLoginRequest,
    DashboardLoginResponse,
    DashboardModelActionResponse,
    DashboardModelInfo,
    DashboardModelsResponse,
    DashboardOTAActionResponse,
    DashboardOTAStatus,
    DashboardOTAStatusResponse,
    EmbeddingData,
    EmbeddingRequest,
    EmbeddingResponse,
    EmbeddingUsage,
)

logger = logging.getLogger(__name__)

_LOG_MAX_BYTES = 10 * 1024 * 1024  # 10 MB
_LOG_BACKUP_COUNT = 5


def _configure_logging() -> None:
    log_level = logging.INFO
    logging.basicConfig(level=log_level, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    file_handler = RotatingFileHandler(
        "app.log",
        maxBytes=_LOG_MAX_BYTES,
        backupCount=_LOG_BACKUP_COUNT,
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
    root_logger = logging.getLogger()
    if not any(
        isinstance(handler, logging.FileHandler) and getattr(handler, "baseFilename", None) == file_handler.baseFilename
        for handler in root_logger.handlers
    ):
        root_logger.addHandler(file_handler)


_SETTINGS: Settings = load_settings()
_REGISTRY = ModelRegistry(_SETTINGS.models, _SETTINGS.default_model_id)
_RUNTIME_CACHE = RuntimeCache()
_EMBEDDING_RUNTIME = EmbeddingRuntime(_SETTINGS.embedding)
_OTA_UPDATER: OTAUpdater | None
if _SETTINGS.ota and _SETTINGS.ota.enabled:
    _OTA_UPDATER = OTAUpdater(_SETTINGS.ota)
else:
    _OTA_UPDATER = None
init_auth(_SETTINGS)
_configure_logging()
initialize_model_metrics(model.id for model in _REGISTRY.list_models())

app = FastAPI(title="OpenAI Appliance", version="0.1.0")

_STATIC_ROOT = Path(__file__).resolve().parent / "static"
_ADMIN_STATIC_DIR = _STATIC_ROOT / "admin"
if _ADMIN_STATIC_DIR.exists():
    app.mount("/admin/static", StaticFiles(directory=_ADMIN_STATIC_DIR), name="admin-static")


def _serialize_model_info() -> List[DashboardModelInfo]:
    loaded_models = _RUNTIME_CACHE.loaded_model_ids()
    items: List[DashboardModelInfo] = []
    for model in _REGISTRY.list_models():
        items.append(
            DashboardModelInfo(
                id=model.id,
                path=str(model.path),
                is_default=model.id == _REGISTRY.default_model_id,
                is_loaded=model.id in loaded_models,
                num_threads=model.num_threads,
                max_tokens=model.max_tokens,
            )
        )
    return items


def _serialize_ota_status(status: OTAStatus | None = None) -> DashboardOTAStatus:
    if _OTA_UPDATER is None:
        return DashboardOTAStatus(
            enabled=False,
            current_version=None,
            available_version=None,
            last_checked_at=None,
            release_notes=None,
            downloaded=False,
            image=None,
            status="OTA updates are disabled",
        )

    ota_status = status or _OTA_UPDATER.get_status()
    return DashboardOTAStatus(
        enabled=True,
        current_version=ota_status.current_version,
        available_version=ota_status.available_version,
        last_checked_at=ota_status.last_checked_at.isoformat() if ota_status.last_checked_at else None,
        release_notes=ota_status.release_notes,
        downloaded=ota_status.downloaded,
        image=ota_status.image,
        status=ota_status.status,
    )


@app.get("/v1/models", dependencies=[Depends(get_api_key)])
def list_models() -> Dict[str, Any]:
    """Return all configured models."""

    models = _REGISTRY.list_models()
    return {
        "data": [
            {
                "id": model.id,
                "object": "model",
                "owned_by": "local",
            }
            for model in models
        ],
        "object": "list",
    }


@app.post("/v1/chat/completions")
async def chat_completions(
    request: ChatCompletionRequest,
    _: str = Depends(get_api_key),
) -> Response:
    """Handle chat completion requests using the llama runtime."""

    try:
        model_config = _REGISTRY.get_model(request.model)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")

    runtime = await asyncio.to_thread(_RUNTIME_CACHE.get_or_create, model_config)
    model_id = model_config.id

    created_ts = int(datetime.utcnow().timestamp())
    request_id = f"chatcmpl-{uuid.uuid4().hex}"

    llama_params = {
        "max_tokens": request.max_tokens,
        "temperature": request.temperature,
        "top_p": request.top_p,
        "presence_penalty": request.presence_penalty,
        "frequency_penalty": request.frequency_penalty,
    }

    start_time = time.perf_counter()

    if request.stream:
        llama_stream = runtime.generate_chat_completion(
            [message.dict() for message in request.messages],
            params=llama_params,
            stream=True,
        )
        llama_iterator = iter(llama_stream)

        async def event_publisher() -> AsyncIterable[bytes]:
            prompt_tokens: int | None = None
            completion_tokens: int | None = None
            try:
                while True:
                    try:
                        chunk = await asyncio.to_thread(next, llama_iterator)
                    except StopIteration:
                        break

                    # ``chunk`` already aligns with OpenAI's streaming schema.
                    chunk.setdefault("model", model_id)
                    chunk.setdefault("id", request_id)
                    chunk.setdefault("created", created_ts)
                    chunk.setdefault("object", "chat.completion.chunk")

                    usage = chunk.get("usage")
                    if usage:
                        prompt_tokens = usage.get("prompt_tokens")
                        completion_tokens = usage.get("completion_tokens")

                    yield f"data: {json.dumps(chunk)}\n\n".encode("utf-8")
            finally:
                elapsed = time.perf_counter() - start_time
                record_chat_completion_metrics(
                    model_id,
                    duration_seconds=elapsed,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                )
                logger.info(
                    "chat request completed (stream). model=%s prompt_tokens=%s completion_tokens=%s elapsed=%.2fs",
                    model_id,
                    prompt_tokens,
                    completion_tokens,
                    elapsed,
                )

            yield b"data: [DONE]\n\n"

        return StreamingResponse(event_publisher(), media_type="text/event-stream")

    result = await asyncio.to_thread(
        runtime.generate_chat_completion,
        [message.dict() for message in request.messages],
        llama_params,
        False,
    )

    if not isinstance(result, dict):
        raise RuntimeError("Unexpected runtime response for non-streaming request.")

    response_payload = ChatCompletionResponse.from_llama(
        result,
        model_id=model_id,
        request_id=request_id,
        created=created_ts,
    )

    elapsed = time.perf_counter() - start_time
    record_chat_completion_metrics(
        model_id,
        duration_seconds=elapsed,
        prompt_tokens=response_payload.usage.prompt_tokens,
        completion_tokens=response_payload.usage.completion_tokens,
    )
    logger.info(
        "chat request completed. model=%s prompt_tokens=%s completion_tokens=%s elapsed=%.2fs",
        model_id,
        response_payload.usage.prompt_tokens,
        response_payload.usage.completion_tokens,
        elapsed,
    )

    return JSONResponse(content=response_payload.dict())


@app.post("/v1/embeddings")
async def create_embeddings(request: EmbeddingRequest, _: str = Depends(get_api_key)) -> Response:
    """Generate embeddings for the provided input text."""

    if request.model != _EMBEDDING_RUNTIME.model_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")

    try:
        inputs = ensure_iterable_text(request.input)
    except TypeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    start_time = time.perf_counter()
    embeddings, total_tokens = await asyncio.to_thread(_EMBEDDING_RUNTIME.embed, inputs)

    data = [
        EmbeddingData(index=index, embedding=vector)
        for index, vector in enumerate(embeddings)
    ]
    usage = EmbeddingUsage(prompt_tokens=total_tokens, total_tokens=total_tokens)

    response = EmbeddingResponse(model=_EMBEDDING_RUNTIME.model_id, data=data, usage=usage)
    elapsed = time.perf_counter() - start_time
    record_embedding_metrics(
        _EMBEDDING_RUNTIME.model_id,
        duration_seconds=elapsed,
        input_count=len(data),
        total_tokens=total_tokens,
    )
    return JSONResponse(content=response.dict())


@app.post("/admin/api/login", response_model=DashboardLoginResponse, include_in_schema=False)
def admin_login(payload: DashboardLoginRequest) -> DashboardLoginResponse:
    if not authenticate_admin(payload.username, payload.password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    token = create_admin_token(payload.username)
    return DashboardLoginResponse(username=payload.username, token=token)


@app.get("/admin/api/models", response_model=DashboardModelsResponse, include_in_schema=False)
def admin_list_models(_: str = Depends(get_admin_session)) -> DashboardModelsResponse:
    models = _serialize_model_info()
    return DashboardModelsResponse(models=models)


@app.post(
    "/admin/api/models/{model_id}/load",
    response_model=DashboardModelActionResponse,
    include_in_schema=False,
)
def admin_load_model(model_id: str, _: str = Depends(get_admin_session)) -> DashboardModelActionResponse:
    try:
        model_config = _REGISTRY.get_model(model_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    _RUNTIME_CACHE.get_or_create(model_config)
    models = _serialize_model_info()
    return DashboardModelActionResponse(action="load", models=models)


@app.post(
    "/admin/api/models/{model_id}/unload",
    response_model=DashboardModelActionResponse,
    include_in_schema=False,
)
def admin_unload_model(model_id: str, _: str = Depends(get_admin_session)) -> DashboardModelActionResponse:
    _RUNTIME_CACHE.unload(model_id)
    models = _serialize_model_info()
    return DashboardModelActionResponse(action="unload", models=models)


@app.get("/admin/api/logs", response_model=DashboardLogResponse, include_in_schema=False)
def admin_logs(_: str = Depends(get_admin_session)) -> DashboardLogResponse:
    log_path = Path("app.log")
    if not log_path.exists():
        return DashboardLogResponse(log="")

    try:
        with log_path.open("r", encoding="utf-8") as log_file:
            lines = log_file.readlines()
    except OSError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    tail = "".join(lines[-200:])
    return DashboardLogResponse(log=tail)


@app.get("/admin", response_class=HTMLResponse, include_in_schema=False)
def admin_page(_: Request) -> HTMLResponse:
    index_path = _ADMIN_STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admin interface unavailable")

    html = index_path.read_text(encoding="utf-8")
    return HTMLResponse(content=html)


@app.get("/admin/api/ota/status", response_model=DashboardOTAStatusResponse, include_in_schema=False)
def admin_ota_status(_: str = Depends(get_admin_session)) -> DashboardOTAStatusResponse:
    status = _serialize_ota_status()
    return DashboardOTAStatusResponse(status=status)


@app.post("/admin/api/ota/check", response_model=DashboardOTAActionResponse, include_in_schema=False)
def admin_ota_check(_: str = Depends(get_admin_session)) -> DashboardOTAActionResponse:
    if _OTA_UPDATER is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OTA updates are disabled")

    try:
        ota_status, message = _OTA_UPDATER.check_for_updates()
    except (OTAUnavailableError, RuntimeError) as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    return DashboardOTAActionResponse(status=_serialize_ota_status(ota_status), message=message)


@app.post("/admin/api/ota/apply", response_model=DashboardOTAActionResponse, include_in_schema=False)
def admin_ota_apply(_: str = Depends(get_admin_session)) -> DashboardOTAActionResponse:
    if _OTA_UPDATER is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OTA updates are disabled")

    try:
        ota_status, message = _OTA_UPDATER.apply_update()
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except OTAUnavailableError as exc:  # pragma: no cover - defensive guard
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    return DashboardOTAActionResponse(status=_serialize_ota_status(ota_status), message=message)


@app.get("/metrics", include_in_schema=False)
def metrics_endpoint() -> Response:
    return Response(content=export_metrics(), media_type=CONTENT_TYPE_LATEST)


@app.get("/health", include_in_schema=False)
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.exception_handler(Exception)
async def global_exception_handler(_: Request, exc: Exception) -> Response:
    logger.exception("Unhandled error", exc_info=exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": "Internal server error"},
    )


@app.get("/", include_in_schema=False)
def root() -> PlainTextResponse:
    return PlainTextResponse("OpenAI appliance is running.")
