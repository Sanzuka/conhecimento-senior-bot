.PHONY: bootstrap-dev lint format-check test-unit

bootstrap-dev:
	uv sync --extra dev

lint:
	uv run ruff check .

format-check:
	uv run ruff format --check .

test-unit:
	uv run pytest -q tests/unit
