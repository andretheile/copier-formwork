set dotenv-load := false

# The one gate. CI runs the tests in groups, side by side.
check: lint
    uv run pytest

lint:
    uv run ruff format --check src tests
    uv run ruff check src tests
    uv run ty check src tests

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

# Known holes in what the wizard uses, secrets in the files, mistakes in the Dockerfiles. Needs Docker.
scan:
    uv lock --quiet
    docker run --rm --volume trivy:/root/.cache/trivy --volume "$PWD:/src:ro" --workdir /src "$(grep -o 'aquasec/trivy:.*' copier.yml)" fs .

# How long each test takes, so that CI's groups stay about even. Run it when they no longer are.
durations:
    uv run pytest --store-durations --clean-durations
