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

## Getting Started

1. **Install dependencies**

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Provide configuration**

   - Copy `.env.example` to `.env` and set `OPENAI_APPLIANCE_API_KEY` to your desired key.
   - Update `config.yaml` with the GGUF model entries you want to expose, configure the embedding model, and set the admin dashboard credentials. You can also set `OPENAI_APPLIANCE_ADMIN_PASSWORD` in your `.env` file to avoid storing the password in plain text.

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
       password: change-me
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
   - Sign in with the credentials defined in `config.yaml`.
   - Use the dashboard to load or unload models and tail the latest application logs.

## Health & Metrics

- `GET /health` returns a simple readiness payload.
- `GET /metrics` exposes Prometheus-formatted metrics including request counts, latency
  histograms, token totals, and model load state gauges. Scrape this endpoint with your
  preferred Prometheus server to collect appliance telemetry.

## License

MIT
