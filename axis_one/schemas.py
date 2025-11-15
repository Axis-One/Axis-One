"""Pydantic schemas for API payloads."""

from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Optional, Sequence, Union

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class ChatCompletionRequest(BaseModel):
    model: Optional[str] = Field(default=None)
    messages: List[ChatMessage]
    max_tokens: Optional[int] = None
    temperature: Optional[float] = None
    top_p: Optional[float] = None
    stream: bool = False
    presence_penalty: Optional[float] = None
    frequency_penalty: Optional[float] = None


class ChatCompletionChoice(BaseModel):
    index: int
    message: ChatMessage
    finish_reason: Optional[str] = None


class UsageInfo(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class ChatCompletionResponse(BaseModel):
    id: str
    object: Literal["chat.completion"] = "chat.completion"
    created: int
    model: str
    choices: List[ChatCompletionChoice]
    usage: UsageInfo

    @classmethod
    def from_llama(
        cls, result: dict, *, model_id: str, request_id: str, created: Optional[int] = None
    ) -> "ChatCompletionResponse":
        created_ts = created or int(datetime.utcnow().timestamp())
        # llama.cpp already follows OpenAI-style shape for non-streaming responses.
        choices_raw = result.get("choices", [])
        choices = [
            ChatCompletionChoice(
                index=choice.get("index", idx),
                message=ChatMessage(**choice["message"]),
                finish_reason=choice.get("finish_reason"),
            )
            for idx, choice in enumerate(choices_raw)
            if "message" in choice
        ]

        usage_raw = result.get("usage") or {}
        usage = UsageInfo(
            prompt_tokens=usage_raw.get("prompt_tokens", 0),
            completion_tokens=usage_raw.get("completion_tokens", 0),
            total_tokens=usage_raw.get("total_tokens", 0),
        )

        return cls(
            id=request_id,
            created=created_ts,
            model=model_id,
            choices=choices,
            usage=usage,
        )


class EmbeddingRequest(BaseModel):
    model: str
    input: Union[str, Sequence[str]]
    user: Optional[str] = None


class EmbeddingData(BaseModel):
    object: Literal["embedding"] = "embedding"
    embedding: List[float]
    index: int


class EmbeddingUsage(BaseModel):
    prompt_tokens: int
    total_tokens: int


class EmbeddingResponse(BaseModel):
    object: Literal["list"] = "list"
    data: List[EmbeddingData]
    model: str
    usage: EmbeddingUsage


class DashboardLoginRequest(BaseModel):
    username: str
    password: str


class DashboardLoginResponse(BaseModel):
    username: str
    token: str


class DashboardModelInfo(BaseModel):
    id: str
    path: str
    is_default: bool
    is_loaded: bool
    num_threads: int
    max_tokens: int


class DashboardModelsResponse(BaseModel):
    models: List[DashboardModelInfo]


class DashboardModelActionResponse(BaseModel):
    action: Literal["load", "unload"]
    models: List[DashboardModelInfo]


class DashboardLogResponse(BaseModel):
    log: str


class DashboardOTAStatus(BaseModel):
    enabled: bool
    current_version: Optional[str]
    available_version: Optional[str]
    last_checked_at: Optional[str]
    release_notes: Optional[str]
    downloaded: bool = False
    image: Optional[str]
    status: str


class DashboardOTAStatusResponse(BaseModel):
    status: DashboardOTAStatus


class DashboardOTAActionResponse(BaseModel):
    status: DashboardOTAStatus
    message: str
