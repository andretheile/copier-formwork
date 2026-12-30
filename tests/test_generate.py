from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from copier_formwork.paths import template_root
from copier_formwork.server import copier_answers, generate_project, question_keys

WIZARD = Path(__file__).resolve().parents[1] / "src" / "copier_formwork" / "static" / "wizard.html"


def _base(**overrides: object) -> dict[str, object]:
    data: dict[str, object] = {
        "project_name": "demo-svc",
        "kind": "service",
        "git_host": "gitlab",
        "integration_branch": "dev",
        "frontend": "vite",
        "database": "postgres",
        "evals": "pytest",
        "python_version": "3.12",
        "author_name": "Test",
    }
    data.update(overrides)
    return data


def test_template_root_contains_copier_yml() -> None:
    root = template_root()
    assert (root / "copier.yml").is_file()
    assert (root / "template" / "AGENTS.md.jinja").is_file()


def test_agent_kind_drops_frontend_and_database() -> None:
    answers = copier_answers(
        {
            "kind": "agent",
            "frontend": "vite",
            "database": "postgres",
            "project_name": "x",
        }
    )
    assert answers["frontend"] == "none"
    assert answers["database"] == "none"


@pytest.mark.parametrize(
    "answers",
    [
        {"language": "rust", "kind": "agent"},
        {"language": "python", "kind": "cli"},
        {"language": "rust", "native": "rust"},
        {"language": "rust", "native": "both"},
    ],
)
def test_an_answer_that_the_language_does_not_have_is_refused(
    answers: dict[str, str], tmp_path: Path
) -> None:
    with pytest.raises(ValueError, match="Only in"):
        generate_project(tmp_path / "x", {"project_name": "x", **answers})


@pytest.mark.parametrize("answers", [{"language": "python"}, {"language": "rust", "kind": "cli"}])
def test_only_a_service_in_rust_gets_a_worker(answers: dict[str, str], tmp_path: Path) -> None:
    project = tmp_path / "x"
    generate_project(project, {"project_name": "x", "worker": "python", **answers})
    assert "worker" not in yaml.safe_load((project / ".copier-answers.yml").read_text("utf-8"))
    assert not (project / "workers").exists()


def test_an_empty_answer_leaves_the_default_to_copier() -> None:
    assert copier_answers({"project_name": "x", "description": ""}) == {"project_name": "x"}


def test_the_wizard_knows_no_other_questions() -> None:
    """Each name the page sends is a question, and it asks all but those with a good default."""
    html = WIZARD.read_text(encoding="utf-8")
    sent = set(re.findall(r'<input [^>]*\bname="(\w+)"', html)) - {"destination"}
    assert set(question_keys()) - sent == {
        "package_name",
        "python_version",
    }
    assert sent <= set(question_keys())


@pytest.mark.parametrize(
    ("kind", "has_evals"), [("service", False), ("package", False), ("agent", True)]
)
def test_evals_default_only_for_agent(kind: str, has_evals: bool, tmp_path: Path) -> None:
    dest = tmp_path / f"demo-{kind}"
    generate_project(dest, {"project_name": f"demo-{kind}", "language": "python", "kind": kind})
    assert (dest / "tests" / "evals").is_dir() == has_evals


def test_generate_service_gitlab(tmp_path: Path) -> None:
    dest = tmp_path / "demo-svc"
    generate_project(dest, _base())
    assert "Apache License" in (dest / "LICENSE").read_text(encoding="utf-8")
    assert (dest / "src" / "demo_svc" / "domain" / "hello.py").is_file()
    assert (dest / "src" / "demo_svc" / "adapters" / "http" / "router.py").is_file()
    assert (dest / "src" / "demo_svc" / "adapters" / "storage" / "storage.py").is_file()
    assert not (dest / "src" / "demo_svc" / "hello.py").exists()
    assert not (dest / "src" / "demo_svc" / "db.py").exists()
    assert not (dest / "src" / "demo_svc" / "registry.py").exists()
    assert not (dest / "src" / "demo_svc" / "tools").exists()
    assert not (dest / "tests" / "test_registry.py").exists()
    assert not (dest / "tests" / "test_tool_echo.py").exists()
    assert (dest / "docker-compose.yml").is_file()
    assert (dest / "Dockerfile").is_file()
    assert (dest / "frontend" / "src" / "api.ts").is_file()
    compose = (dest / "docker-compose.yml").read_text(encoding="utf-8")
    assert "postgres:" in compose
    assert set(yaml.safe_load(compose)["services"]) == {"api", "db"}
    api_ts = (dest / "frontend" / "src" / "api.ts").read_text(encoding="utf-8")
    assert "/guests" in api_ts
    assert (dest / ".gitlab-ci.yml").is_file()
    assert not (dest / ".github").exists()
    assert not (dest / "ARCHITECTURE.md").exists()
    assert "```mermaid" in (dest / "docs" / "architecture" / "07-deployment-view.md").read_text(
        encoding="utf-8"
    )
    assert "just check" in (dest / "AGENTS.md").read_text(encoding="utf-8")
    assert (dest / "tests" / "test_frontend_boundary.py").is_file()
    assert (dest / "tests" / "test_database_compose.py").is_file()
    assert (dest / "tests" / "test_storage.py").is_file()


@pytest.mark.parametrize("language", ["python", "rust"])
@pytest.mark.parametrize("database", ["none", "sqlite", "postgres"])
def test_a_service_starts_again_with_its_machine(
    language: str, database: str, tmp_path: Path
) -> None:
    project = generate_project(tmp_path / "x", _base(language=language, database=database))
    compose = yaml.safe_load((project / "docker-compose.yml").read_text(encoding="utf-8"))
    assert {part["restart"] for part in compose["services"].values()} == {"unless-stopped"}


def test_generate_package_github(tmp_path: Path) -> None:
    dest = tmp_path / "demo-lib"
    generate_project(
        dest,
        _base(
            project_name="demo-lib",
            kind="package",
            git_host="github",
            integration_branch="main",
        ),
    )
    assert (dest / "src" / "demo_lib" / "hello.py").is_file()
    assert not (dest / "src" / "demo_lib" / "domain").exists()
    assert not (dest / "src" / "demo_lib" / "adapters").exists()
    assert not (dest / "src" / "demo_lib" / "api.py").exists()
    assert not (dest / "src" / "demo_lib" / "registry.py").exists()
    assert not (dest / "frontend").exists()
    assert not (dest / "Dockerfile").exists()
    assert not (dest / "docker-compose.yml").exists()
    assert (dest / ".github" / "workflows" / "ci.yml").is_file()
    assert not (dest / ".gitlab-ci.yml").exists()


def test_generate_agent(tmp_path: Path) -> None:
    dest = tmp_path / "demo-agent"
    generate_project(dest, _base(project_name="demo-agent", kind="agent"))
    assert (dest / "src" / "demo_agent" / "agent.py").is_file()
    assert (dest / "src" / "demo_agent" / "registry.py").is_file()
    assert (dest / "src" / "demo_agent" / "__main__.py").is_file()
    assert not (dest / "frontend").exists()
    assert not (dest / "src" / "demo_agent" / "db.py").exists()
    registry = (dest / "src" / "demo_agent" / "registry.py").read_text(encoding="utf-8")
    assert '"echo"' in registry


def test_generate_service_api_only(tmp_path: Path) -> None:
    dest = tmp_path / "demo-api"
    generate_project(
        dest,
        _base(
            project_name="demo-api",
            frontend="none",
            database="none",
        ),
    )
    assert (dest / "src" / "demo_api" / "api.py").is_file()
    assert (dest / "Dockerfile").is_file()
    assert not (dest / "frontend").exists()
    assert not (dest / "src" / "demo_api" / "db.py").exists()
    assert (dest / "src" / "demo_api" / "domain" / "hello.py").is_file()
    assert (dest / "src" / "demo_api" / "adapters" / "http" / "router.py").is_file()
    assert not (dest / "src" / "demo_api" / "adapters" / "storage").exists()
    assert not (dest / "tests" / "test_frontend_boundary.py").exists()
    assert not (dest / "tests" / "test_database_compose.py").exists()
    assert not (dest / "tests" / "test_storage.py").exists()
    compose = (dest / "docker-compose.yml").read_text(encoding="utf-8")
    assert "postgres:" not in compose
    assert "web:" not in compose


def test_refuse_nonempty_destination(tmp_path: Path) -> None:
    dest = tmp_path / "taken"
    dest.mkdir()
    (dest / "stale.txt").write_text("nope", encoding="utf-8")
    try:
        generate_project(dest, _base(project_name="taken"))
    except ValueError as exc:
        assert "not empty" in str(exc)
    else:
        raise AssertionError("expected ValueError")
