# Contributing to SafeMigrate

[![Good First Issues](https://img.shields.io/github/issues/kavix/safemigrate/good%20first%20issue?label=good%20first%20issues)](https://github.com/kavix/safemigrate/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22)

Thank you for helping make foreign recruitment safer for Sri Lankan migrant workers!

## Local Setup

1. **Install Python 3.12+ and [`uv`](https://docs.astral.sh/uv/)**
2. **Clone and install dependencies**
   ```zsh
   git clone https://github.com/kavix/safemigrate.git
   cd safemigrate
   uv sync
   ```
3. **Configure environment**
   ```zsh
   cp .env.example .env
   ```
   Never commit `.env` or any real API keys.
4. **Run the test suite**
   ```zsh
   uv run pytest -v
   ```

## Frontend and WebMCP development

The companion UI lives in [`kavix/safemigrate-ui`](https://github.com/kavix/safemigrate-ui). To integrate it with a local backend:

```zsh
cp .env.example .env
uv run uvicorn carrer_agent.api.app:app --host 127.0.0.1 --port 8000
```

Use <http://127.0.0.1:8000/docs> to inspect and exercise the API. Check responses include a `check_id`; pass that value to `POST /feedback` when testing the feedback flow.

## Contribution Guidelines

- Create a focused feature branch from `main` (e.g., `feat/...`, `fix/...`, `docs/...`).
- Keep facts and risk scoring **deterministic in Python**—never rely on LLM memory for SLBFE records or verdicts.
- Never claim a job is *"safe"*; use the four standard verdicts (*No red flags found*, *Check these points*, *High risk, do not pay or sign*, *Could not verify*).
- Never store passport numbers, national IDs, or raw worker document photos in logs, tests, or databases.
- Add unit tests under `tests/` for all new checkers, parsers, or endpoints.
