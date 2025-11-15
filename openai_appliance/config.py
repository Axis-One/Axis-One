"""Configuration loading for the OpenAI appliance."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from dotenv import load_dotenv
from pydantic import AnyHttpUrl, BaseModel, Field, ValidationError, validator


class ModelConfig(BaseModel):
    """Configuration for the language model runtime."""

    id: str = Field(default="local-llama", description="Model identifier exposed via the API.")
    path: Path = Field(description="Filesystem path to the GGUF model file.")
    num_threads: int = Field(default=6, ge=1, description="Number of CPU threads for inference.")
    max_tokens: int = Field(default=256, ge=1, description="Default token limit for responses.")
    context_window: int = Field(
        default=4096,
        ge=512,
        description="Number of context tokens allocated when loading the llama.cpp model.",
    )

    @validator("path", pre=True)
    def _expand_path(cls, value: Any) -> Path:
        if isinstance(value, Path):
            return value.expanduser()
        if isinstance(value, str):
            return Path(value).expanduser()
        raise TypeError("model.path must be a filesystem path")

    class Config:
        json_encoders = {Path: str}


class EmbeddingConfig(BaseModel):
    """Configuration for the embedding model runtime."""

    id: str = Field(default="local-embedding", description="Embedding model identifier exposed via the API.")
    model_name: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2",
        description="Hugging Face model name or local path for the embedding model.",
    )
    device: str = Field(
        default="cpu",
        description="Device identifier understood by PyTorch (e.g. 'cpu', 'cuda', 'cuda:0').",
    )
    normalize: bool = Field(
        default=True,
        description="Whether to L2-normalize embedding vectors before returning them.",
    )


class AdminConfig(BaseModel):
    """Configuration for the embedded admin dashboard."""

    username: str = Field(default="admin", description="Username required for dashboard login.")
    password: str = Field(description="Password required for dashboard login (from OPENAI_APPLIANCE_ADMIN_PASSWORD).")
    token_secret: str | None = Field(
        default=None,
        description="Secret key used to sign admin session tokens. Defaults to the API key when omitted.",
    )
    session_timeout_seconds: int = Field(
        default=86_400,
        ge=300,
        description="Number of seconds before an admin session token expires.",
    )


class OTAConfig(BaseModel):
    """Configuration for the OTA updater."""

    enabled: bool = Field(default=False, description="Whether OTA updates are enabled.")
    current_version: str = Field(default="0.0.0", description="Currently running software version.")
    manifest_url: AnyHttpUrl | None = Field(
        default=None,
        description="URL of the signed update manifest provided by the update server.",
    )
    download_dir: Path = Field(
        default=Path("./updates"),
        description="Directory used to store downloaded update artifacts before applying them.",
    )
    signature_secret: str | None = Field(
        default=None,
        description="Shared secret used to verify manifest signatures (HMAC-SHA256).",
    )
    apply_command: List[str] | None = Field(
        default=None,
        description="Command executed to apply the downloaded update (for example docker load/run).",
    )
    rollback_command: List[str] | None = Field(
        default=None,
        description="Command executed to roll back when an update fails.",
    )

    @validator("download_dir", pre=True)
    def _expand_download_dir(cls, value: Any) -> Path:
        if isinstance(value, Path):
            return value.expanduser()
        if isinstance(value, str):
            return Path(value).expanduser()
        raise TypeError("ota.download_dir must be a filesystem path")

    @validator("manifest_url")
    def _require_manifest_url(cls, value: AnyHttpUrl | None, values: Dict[str, Any]) -> AnyHttpUrl | None:
        if values.get("enabled") and value is None:
            raise ValueError("ota.manifest_url must be provided when OTA updates are enabled")
        return value

    @validator("signature_secret")
    def _require_signature_secret(cls, value: Optional[str], values: Dict[str, Any]) -> Optional[str]:
        if values.get("enabled") and not value:
            raise ValueError("ota.signature_secret must be provided when OTA updates are enabled")
        return value


class Settings(BaseModel):
    """Application configuration settings."""

    api_key: str = Field(description="API key required for all external requests.")
    models: list[ModelConfig]
    default_model_id: str = Field(description="Identifier of the default model to serve.")
    embedding: EmbeddingConfig = Field(
        default_factory=EmbeddingConfig,
        description="Configuration for the embeddings endpoint runtime.",
    )
    admin: AdminConfig = Field(description="Configuration for the embedded admin dashboard.")
    ota: OTAConfig | None = Field(
        default=None,
        description="Configuration for the OTA updater. Leave unset or disabled to turn the feature off.",
    )

    @validator("models")
    def _ensure_models(cls, value: list[ModelConfig]) -> list[ModelConfig]:
        if not value:
            raise ValueError("At least one model must be configured.")

        seen: set[str] = set()
        duplicates = {model.id for model in value if model.id in seen or seen.add(model.id)}
        if duplicates:
            dup_list = ", ".join(sorted(duplicates))
            raise ValueError(f"Duplicate model identifiers configured: {dup_list}")

        return value

    @validator("default_model_id")
    def _validate_default_model(cls, value: str, values: Dict[str, Any]) -> str:
        models: list[ModelConfig] | None = values.get("models")
        if models and value not in {model.id for model in models}:
            raise ValueError(f"Default model '{value}' is not present in the configured models.")
        return value

    @property
    def default_model(self) -> ModelConfig:
        for model in self.models:
            if model.id == self.default_model_id:
                return model
        raise KeyError(f"Default model '{self.default_model_id}' is not configured.")


DEFAULT_CONFIG_PATH = Path("config.yaml")


def _load_yaml_config(path: Path) -> Dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found at {path}")

    with path.open("r", encoding="utf-8") as config_file:
        data = yaml.safe_load(config_file) or {}

    if not isinstance(data, dict):
        raise ValueError("Configuration file must contain a mapping at the top level.")

    return data


def load_settings(config_path: Path | None = None) -> Settings:
    """Load application settings from YAML configuration and environment variables."""

    load_dotenv()
    config_path = config_path or DEFAULT_CONFIG_PATH
    config_data = _load_yaml_config(config_path)

    api_key = os.getenv("OPENAI_APPLIANCE_API_KEY")
    if not api_key:
        raise RuntimeError(
            "OPENAI_APPLIANCE_API_KEY environment variable is required for authentication."
        )

    models_raw = config_data.get("models")
    if models_raw is None:
        single_model = config_data.get("model")
        if single_model is None:
            raise KeyError("`models` (or legacy `model`) section is required in the configuration file.")
        models_raw = [single_model]

    if not isinstance(models_raw, list):
        raise ValueError("`models` configuration must be a list of model definitions.")

    models: list[ModelConfig] = []
    for index, model_data in enumerate(models_raw):
        if not isinstance(model_data, dict):
            raise ValueError(f"Model entry at index {index} must be a mapping.")
        try:
            models.append(ModelConfig(**model_data))
        except ValidationError as exc:
            raise ValueError(f"Invalid model configuration at index {index}: {exc}") from exc

    default_model_id = config_data.get("default_model")
    if default_model_id is None:
        default_model_id = models[0].id

    embedding_config = config_data.get("embedding") or {}

    admin_config_raw = config_data.get("admin") or {}
    if not isinstance(admin_config_raw, dict):
        raise ValueError("`admin` configuration must be a mapping when provided.")

    if "password" in admin_config_raw:
        raise ValueError(
            "Admin password must be supplied via the OPENAI_APPLIANCE_ADMIN_PASSWORD environment variable."
        )

    admin_config = dict(admin_config_raw)
    env_password = os.getenv("OPENAI_APPLIANCE_ADMIN_PASSWORD")
    if not env_password:
        raise RuntimeError(
            "OPENAI_APPLIANCE_ADMIN_PASSWORD environment variable is required for admin authentication."
        )
    admin_config["password"] = env_password
    if "username" not in admin_config:
        admin_config["username"] = "admin"

    ota_config_raw = config_data.get("ota")
    ota_config: Dict[str, Any] | None
    if ota_config_raw is not None:
        if not isinstance(ota_config_raw, dict):
            raise ValueError("`ota` configuration must be a mapping when provided.")
        ota_config = dict(ota_config_raw)
        if "signature_secret" not in ota_config:
            env_secret = os.getenv("OPENAI_APPLIANCE_OTA_SECRET")
            if env_secret:
                ota_config.setdefault("signature_secret", env_secret)
    else:
        ota_config = None
    try:
        settings = Settings(
            api_key=api_key,
            models=models,
            default_model_id=default_model_id,
            embedding=EmbeddingConfig(**embedding_config),
            admin=AdminConfig(**admin_config),
            ota=OTAConfig(**ota_config) if ota_config else None,
        )
    except ValidationError as exc:
        raise ValueError(f"Invalid configuration: {exc}") from exc

    return settings
