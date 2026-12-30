set dotenv-load := false

check:
    uv run ruff format --check src tests
    uv run ruff check src tests
    uv run pytest

fmt:
    uv run ruff format src tests
    uv run ruff check --fix src tests

# The wizard and the generated projects as their users meet them. Part of `check`.
e2e:
    uv run pytest tests/e2e

# The other tests, for a quick answer while you work.
test:
    uv run pytest --ignore tests/e2e

wizard:
    uv run copier-formwork wizard
