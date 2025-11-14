"""OTA updater utilities for the OpenAI appliance."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import subprocess
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Tuple
from urllib import error, request

from packaging import version as pkg_version

from .config import OTAConfig

logger = logging.getLogger(__name__)


class OTAUnavailableError(RuntimeError):
    """Raised when OTA functionality is requested but not configured."""


@dataclass
class OTAStatus:
    """Serializable view of the OTA updater state."""

    enabled: bool
    current_version: str
    available_version: str | None
    release_notes: str | None
    last_checked_at: datetime | None
    downloaded: bool
    download_path: Path | None
    image: str | None
    status: str


class OTAUpdater:
    """Manage OTA update checks, downloads, and application."""

    def __init__(self, config: OTAConfig) -> None:
        if not config.enabled:
            raise ValueError("OTAUpdater requires an enabled OTA configuration.")

        self._config = config
        self._lock = threading.Lock()
        self._state = {
            "current_version": config.current_version,
            "available_version": None,
            "release_notes": None,
            "manifest": None,
            "last_checked_at": None,
            "download_path": None,
            "image": None,
            "status": "OTA updater initialized.",
        }

        download_dir = config.download_dir
        try:
            download_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:  # pragma: no cover - filesystem failure
            raise RuntimeError(f"Unable to create OTA download directory at {download_dir}: {exc}") from exc

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def get_status(self) -> OTAStatus:
        with self._lock:
            return self._snapshot()

    def check_for_updates(self) -> Tuple[OTAStatus, str]:
        """Fetch the manifest, verify it, and download any available update."""

        with self._lock:
            manifest = self._fetch_manifest()
            self._verify_manifest(manifest)

            available_version = manifest.get("version")
            image_ref = manifest.get("image")
            release_notes = manifest.get("release_notes")
            artifact_url = manifest.get("artifact_url")
            checksum = manifest.get("sha256")

            if not available_version or not artifact_url or not checksum:
                raise RuntimeError("Manifest missing required fields: version, artifact_url, sha256")

            current_version = self._state["current_version"]

            try:
                current_semver = pkg_version.parse(current_version)
                available_semver = pkg_version.parse(available_version)
            except Exception as exc:  # pragma: no cover - version parsing should not fail in practice
                raise RuntimeError(f"Failed to parse version numbers: {exc}") from exc

            message = "No updates available."
            download_path = None
            downloaded = False

            if available_semver > current_semver:
                download_path = self._download_artifact(artifact_url, checksum, available_version)
                downloaded = download_path is not None
                if downloaded:
                    message = f"Update {available_version} downloaded."
                else:  # pragma: no cover - defensive
                    message = f"Update {available_version} available but download failed."
            else:
                available_version = None
                image_ref = None
                release_notes = None

            self._state.update(
                {
                    "available_version": available_version,
                    "release_notes": release_notes,
                    "manifest": manifest,
                    "last_checked_at": datetime.utcnow(),
                    "download_path": download_path,
                    "status": message,
                    "image": image_ref,
                }
            )

            status = self._snapshot(downloaded_override=downloaded)
            return status, message

    def apply_update(self) -> Tuple[OTAStatus, str]:
        """Apply the previously downloaded update artifact."""

        with self._lock:
            manifest = self._state.get("manifest")
            download_path: Path | None = self._state.get("download_path")
            available_version = self._state.get("available_version")
            image_ref = self._state.get("image")

            if not manifest or not download_path or not available_version:
                raise RuntimeError("No downloaded update available to apply.")

            apply_command = self._config.apply_command
            rollback_command = self._config.rollback_command

            message = "Update applied successfully."
            env = os.environ.copy()
            env.update(
                {
                    "UPDATE_VERSION": available_version,
                    "UPDATE_IMAGE": image_ref or "",
                    "UPDATE_FILE": str(download_path),
                }
            )

            if apply_command:
                try:
                    self._run_command(apply_command, env)
                except Exception as exc:  # pragma: no cover - external command failure
                    message = f"Update failed during apply: {exc}"
                    if rollback_command:
                        try:
                            self._run_command(rollback_command, env)
                            message = f"Update failed and rollback executed: {exc}"
                        except Exception as rollback_exc:
                            message = (
                                f"Update failed ({exc}) and rollback failed ({rollback_exc}). Manual intervention required."
                            )
                    status = self._snapshot(downloaded_override=True)
                    status.status = message
                    return status, message
            else:
                message = (
                    "Update downloaded and staged. Configure ota.apply_command to enable automatic installation."
                )
                status = self._snapshot(downloaded_override=True)
                status.status = message
                return status, message

            self._state.update(
                {
                    "current_version": available_version,
                    "available_version": None,
                    "release_notes": None,
                    "manifest": None,
                    "download_path": None,
                    "status": message,
                    "image": image_ref,
                }
            )

            # Remove the artifact after a successful update.
            try:
                download_path.unlink(missing_ok=True)
            except OSError:  # pragma: no cover - best effort cleanup
                logger.warning("Failed to remove OTA artifact at %s", download_path)

            status = self._snapshot()
            status.status = message
            return status, message

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _snapshot(self, *, downloaded_override: bool | None = None) -> OTAStatus:
        downloaded = downloaded_override
        if downloaded is None:
            downloaded = self._state.get("download_path") is not None

        return OTAStatus(
            enabled=True,
            current_version=self._state.get("current_version"),
            available_version=self._state.get("available_version"),
            release_notes=self._state.get("release_notes"),
            last_checked_at=self._state.get("last_checked_at"),
            downloaded=bool(downloaded),
            download_path=self._state.get("download_path"),
            image=self._state.get("image"),
            status=self._state.get("status", ""),
        )

    def _fetch_manifest(self) -> Dict[str, Any]:
        manifest_url = self._config.manifest_url
        if not manifest_url:
            raise OTAUnavailableError("OTA manifest URL is not configured.")

        logger.info("Fetching OTA manifest from %s", manifest_url)
        try:
            with request.urlopen(str(manifest_url), timeout=30) as response:
                if response.status != 200:
                    raise RuntimeError(f"Manifest request failed with HTTP {response.status}")
                payload = response.read()
        except error.URLError as exc:
            raise RuntimeError(f"Failed to fetch OTA manifest: {exc}") from exc

        try:
            manifest = json.loads(payload.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"OTA manifest is not valid JSON: {exc}") from exc

        if not isinstance(manifest, dict):
            raise RuntimeError("OTA manifest must contain a JSON object at the top level.")

        return manifest

    def _verify_manifest(self, manifest: Dict[str, Any]) -> None:
        signature = manifest.get("signature")
        if not signature:
            raise RuntimeError("OTA manifest missing signature.")

        secret = self._config.signature_secret
        if not secret:
            raise RuntimeError("OTA signature secret is not configured.")

        signed_payload = {key: manifest[key] for key in manifest.keys() if key != "signature"}
        payload_bytes = json.dumps(signed_payload, sort_keys=True).encode("utf-8")
        expected = hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).digest()
        expected_b64 = base64.b64encode(expected).decode("ascii")

        if not hmac.compare_digest(expected_b64, str(signature)):
            raise RuntimeError("OTA manifest signature verification failed.")

    def _download_artifact(self, url: str, checksum: str, version: str) -> Path:
        target_dir = self._config.download_dir
        target_path = target_dir / f"update-{version}.bin"
        tmp_path = target_path.with_suffix(".tmp")

        logger.info("Downloading OTA artifact from %s", url)
        sha256 = hashlib.sha256()

        try:
            with request.urlopen(url, timeout=120) as response, tmp_path.open("wb") as fh:
                if response.status != 200:
                    raise RuntimeError(f"Artifact download failed with HTTP {response.status}")
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    fh.write(chunk)
                    sha256.update(chunk)
        except error.URLError as exc:
            raise RuntimeError(f"Failed to download OTA artifact: {exc}") from exc
        except OSError as exc:
            raise RuntimeError(f"Failed to write OTA artifact: {exc}") from exc

        digest = sha256.hexdigest().lower()
        if digest != checksum.lower():
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                logger.warning("Failed to clean up invalid OTA artifact at %s", tmp_path)
            raise RuntimeError(
                "OTA artifact checksum mismatch: expected %s but calculated %s" % (checksum, digest)
            )

        tmp_path.replace(target_path)
        return target_path

    def _run_command(self, command: list[str], env: Dict[str, str]) -> None:
        logger.info("Executing OTA command: %s", " ".join(command))
        result = subprocess.run(command, env=env, check=True, capture_output=True, text=True)
        if result.stdout:
            logger.info("OTA command output: %s", result.stdout.strip())
        if result.stderr:
            logger.warning("OTA command stderr: %s", result.stderr.strip())
