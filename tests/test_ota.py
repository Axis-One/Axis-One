"""Tests for OTA updater logic."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from pathlib import Path
from typing import Dict, Tuple

import pytest

from openai_appliance.config import OTAConfig
from openai_appliance.ota import OTAUpdater


def _signed_manifest(secret: str, **fields: str) -> Dict[str, str]:
    payload = {key: value for key, value in fields.items()}
    payload_bytes = json.dumps(payload, sort_keys=True).encode("utf-8")
    signature = base64.b64encode(hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).digest()).decode(
        "ascii"
    )
    payload["signature"] = signature
    return payload


def _make_config(tmp_path: Path, apply: Tuple[str, ...] | None = None) -> OTAConfig:
    return OTAConfig(
        enabled=True,
        current_version="0.1.0",
        manifest_url="https://updates.example.com/manifest.json",
        download_dir=tmp_path / "ota",
        signature_secret="super-secret",
        apply_command=list(apply) if apply else None,
        rollback_command=None,
    )


def test_check_for_updates_downloads_newer_version(tmp_path, monkeypatch: pytest.MonkeyPatch):
    config = _make_config(tmp_path)
    updater = OTAUpdater(config)

    artifact_path = config.download_dir / "update-0.2.0.bin"

    manifest = _signed_manifest(
        config.signature_secret or "",
        version="0.2.0",
        artifact_url="https://updates.example.com/artifact.bin",
        sha256="abc123",
        image="registry.example.com/app:0.2.0",
        release_notes="- improvements",
    )

    monkeypatch.setattr(updater, "_fetch_manifest", lambda: manifest)
    monkeypatch.setattr(updater, "_download_artifact", lambda url, checksum, version: artifact_path)

    status, message = updater.check_for_updates()

    assert message == "Update 0.2.0 downloaded."
    assert status.available_version == "0.2.0"
    assert status.downloaded is True
    assert status.download_path == artifact_path
    assert status.image == "registry.example.com/app:0.2.0"


def test_apply_update_runs_command_and_updates_state(tmp_path, monkeypatch: pytest.MonkeyPatch):
    config = _make_config(tmp_path, apply=("echo", "apply"))
    updater = OTAUpdater(config)

    artifact_path = config.download_dir / "update-0.2.0.bin"
    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    artifact_path.write_bytes(b"binary")

    manifest = _signed_manifest(
        config.signature_secret or "",
        version="0.2.0",
        artifact_url="https://updates.example.com/artifact.bin",
        sha256="abc123",
        image="registry.example.com/app:0.2.0",
        release_notes="- improvements",
    )

    updater._state.update(  # type: ignore[attr-defined]
        {
            "manifest": manifest,
            "download_path": artifact_path,
            "available_version": "0.2.0",
            "image": "registry.example.com/app:0.2.0",
        }
    )

    executed = []

    def _fake_run(cmd, env):
        executed.append((cmd, env["UPDATE_VERSION"], env["UPDATE_FILE"]))

    monkeypatch.setattr(updater, "_run_command", _fake_run)

    status, message = updater.apply_update()

    assert message == "Update applied successfully."
    assert executed == [(["echo", "apply"], "0.2.0", str(artifact_path))]
    assert status.current_version == "0.2.0"
    assert status.available_version is None
    assert status.download_path is None
