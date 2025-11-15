# Contributing to Axis One

Thanks for spending time improving the appliance! Please review the guidelines below to make sure your contribution lands smoothly.

## Development Workflow

1. **Discuss first.** Open an issue describing the bug or feature before submitting a pull request (PR). Use the provided templates so maintainers have enough context to prioritize the work.
2. **Fork and branch.** Create a topic branch from `main` named after the issue (for example, `fix/ota-timeout`). Keep unrelated changes out of scope.
3. **Stay aligned.** Rebase frequently and keep PRs small and reviewable. Each PR should reference the issue it resolves, describe the change, and outline manual and automated test results.
4. **Code review.** Expect maintainers to request changes. Address feedback by amending commits or adding follow-up commits and push updates to the same branch.
5. **Merge policy.** Maintainers squash or fast-forward once CI passes and approvals are in place. Do not force-push to `main`.

## Coding Standards

- Follow PEP 8 with 4-space indentation and descriptive type hints matching existing modules under `openai_appliance/`.
- Favor explicit imports, snake_case identifiers, and keep module-level constants uppercase (`_SETTINGS`, `_REGISTRY`).
- Keep configuration samples in YAML with two-space indentation.
- Update `requirements.txt` in alphabetical order when dependencies change.

## Commit Messages & PR Titles

- Use short, imperative subjects under ~60 characters (e.g., `Add embeddings endpoint`).
- Explain the *why* in the body if the change is non-trivial, referencing issues (`Fixes #123`).
- Avoid bundling unrelated fixes in one commit.

## Testing Expectations

- Create a virtual environment: `python -m venv .venv && source .venv/bin/activate`.
- Install dependencies: `pip install -r requirements.txt`.
- Run the FastAPI server locally with `uvicorn openai_appliance.api:app --reload --host 0.0.0.0 --port 8000` when developing new endpoints.
- Execute the suite with the appropriate environment variables (example: `OPENAI_APPLIANCE_API_KEY=dev-key pytest`).
- Add or update tests under `tests/` to cover FastAPI endpoints (via `TestClient`), registry flows, OTA manifest validation, and authentication branches. Gate non-deterministic or hardware-dependent logic behind feature flags.

## Contacting Maintainers

- General questions: open a discussion in the relevant GitHub issue or start a new issue tagged `question`.
- Sensitive or urgent topics: email the maintainer team at `security@axis-one.local` before opening a public issue.

We appreciate every bug report, doc fix, and feature proposal. Thank you for helping make the Axis One better!
