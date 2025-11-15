# OpenAI Appliance MVP

This repository contains a minimal viable implementation of a local OpenAI-compatible
inference server backed by [`llama.cpp`](https://github.com/ggerganov/llama.cpp).

## Features

- FastAPI server exposing `/v1/chat/completions`, `/v1/embeddings`, and `/v1/models`
- Streaming or non-streaming chat completions compatible with the OpenAI API
- Authentication via a static API key supplied through environment variables
- Configurable model registry with per-model GGUF path, thread count, and token limit
- Request logging to `app.log`
- Embedded admin dashboard for listing models, loading/unloading runtimes, and tailing logs
- Prometheus metrics exported via `/metrics`
- OTA updater with signed manifest verification and optional automatic deployment commands

## Getting Started

1. **Install dependencies**

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Provide configuration**

   - Copy `.env.example` to `.env` and set both `OPENAI_APPLIANCE_API_KEY` (API access) and `OPENAI_APPLIANCE_ADMIN_PASSWORD` (dashboard login). The admin password is only accepted via environment variables to avoid committing secrets.
   - Update `config.yaml` with the GGUF model entries you want to expose and configure the embedding model and admin username.

     ```yaml
     default_model: local-llama
     models:
       - id: local-llama
         path: /models/llama-7b.q4_0.gguf
         num_threads: 6
         max_tokens: 256
     embedding:
       id: local-embedding
       model_name: sentence-transformers/all-MiniLM-L6-v2
       device: cpu
    admin:
      username: admin
    ota:
      enabled: true
      current_version: 0.1.0
      manifest_url: https://updates.example.com/appliance/manifest.json
      download_dir: /data/updates
      signature_secret: change-me
      # apply_command and rollback_command are optional and allow you to orchestrate
      # container replacements when an update is downloaded.
      # apply_command:
      #   - /usr/bin/docker
      #   - compose
      #   - up
      #   - --detach
      # rollback_command:
      #   - /usr/bin/docker
      #   - compose
      #   - down
     ```

3. **Run the server**

   ```bash
   uvicorn openai_appliance.api:app --host 0.0.0.0 --port 8000
   ```

4. **Test with the OpenAI Python client**

   ```python
   import openai

   openai.api_base = "http://localhost:8000/v1"
   openai.api_key = "<your-api-key>"

   response = openai.ChatCompletion.create(
       model="local-llama",  # omit to use the configured default model
       messages=[{"role": "user", "content": "Hello!"}],
   )
   print(response)

   embedding_response = openai.Embedding.create(
       model="local-embedding",
       input="Describe the appliance in one sentence.",
   )
   print(embedding_response["data"][0]["embedding"][:8])
   ```

5. **Access the admin dashboard**

   - Navigate to `http://localhost:8000/admin` in your browser.
   - Sign in with the admin username from `config.yaml` and the password supplied via `OPENAI_APPLIANCE_ADMIN_PASSWORD`.
   - Use the dashboard to load or unload models, initiate OTA checks, apply downloaded
     updates, and tail the latest application logs.

## OTA updates

The appliance supports over-the-air updates through a signed manifest fetched from a
remote server. When enabled, administrators can click **Check for updates** in the
dashboard to retrieve the manifest, verify its HMAC-SHA256 signature, download the
referenced container artifact, and optionally execute a deployment command.

### Manifest format

The update server must publish a JSON document similar to the following:

```json
{
  "version": "0.1.1",
  "image": "registry.example.com/openai-appliance:0.1.1",
  "artifact_url": "https://updates.example.com/appliance/openai-appliance-0.1.1.tar",
  "sha256": "<hex-encoded checksum of the artifact>",
  "release_notes": "- bug fixes\n- performance improvements",
  "signature": "<base64 hmac-sha256 of the JSON payload above>"
}
```

The `signature` field must be computed by sorting the manifest keys (excluding the
`signature` itself), serializing them to JSON, and generating an HMAC-SHA256 digest
using the shared secret configured via `ota.signature_secret` or the
`OPENAI_APPLIANCE_OTA_SECRET` environment variable.

### Applying updates

- When an update is available, the dashboard will stage the artifact inside the
  configured `download_dir` and display the release notes.
- Configure `ota.apply_command` with the command needed to load and restart the
  appliance container. Environment variables `UPDATE_VERSION`, `UPDATE_IMAGE`, and
  `UPDATE_FILE` are injected for convenience.
- Optionally provide `ota.rollback_command` to automatically revert when the apply
  command fails.
- If no apply command is configured, the update remains staged so operators can deploy
  it manually.

## Health & Metrics

- `GET /health` returns a simple readiness payload.
- `GET /metrics` exposes Prometheus-formatted metrics including request counts, latency
  histograms, token totals, and model load state gauges. Scrape this endpoint with your
  preferred Prometheus server to collect appliance telemetry.

## License

MIT
