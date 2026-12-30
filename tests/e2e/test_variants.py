"""Generate projects and hold each one to its own definition of done."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from playwright.sync_api import Page

from copier_formwork.server import generate_project

# Each value of each question is in at least one variant, and so is each kind with each git host.
VARIANTS: dict[str, dict[str, str]] = {
    "service-full": {
        "kind": "service",
        "git_host": "github",
        "integration_branch": "main",
        "frontend": "vite",
        "database": "postgres",
        "evals": "pytest",
        # Characters that end a string in TOML or Python, and one outside the 16-bit range.
        "description": 'Says "hi" to C:\\new people 🙂',
        "author_name": 'Ada "Countess" Lovelace',
    },
    "service-web": {
        "kind": "service",
        "git_host": "gitlab",
        "integration_branch": "dev",
        "frontend": "vite",
        "database": "none",
        "evals": "off",
    },
    "service-data": {
        "kind": "service",
        "git_host": "github",
        "integration_branch": "dev",
        "frontend": "none",
        "database": "postgres",
        "evals": "off",
        "python_version": "3.13",
    },
    "service-bare": {
        "kind": "service",
        "git_host": "gitlab",
        "integration_branch": "main",
        "frontend": "none",
        "database": "none",
        "evals": "pytest",
    },
    "service-mixed": {
        "kind": "service",
        "git_host": "gitlab",
        "integration_branch": "main",
        "frontend": "none",
        "database": "none",
        "native": "both",
        "evals": "off",
    },
    "library-github": {
        "kind": "package",
        "git_host": "github",
        "integration_branch": "main",
        "native": "rust",
        "evals": "off",
        "description": "Long enough to break a line-length limit. " * 4,
    },
    "library-gitlab": {
        "kind": "package",
        "git_host": "gitlab",
        "integration_branch": "dev",
        "native": "cpp",
        "evals": "pytest",
        "python_version": "3.13",
    },
    "agent-github": {
        "kind": "agent",
        "git_host": "github",
        "integration_branch": "dev",
        "evals": "pytest",
    },
    "agent-gitlab": {
        "kind": "agent",
        "native": "both",
        "git_host": "gitlab",
        "integration_branch": "main",
        "evals": "off",
    },
    "rust-page": {
        "language": "rust",
        "kind": "service",
        "git_host": "github",
        "integration_branch": "main",
        "frontend": "vite",
    },
    "rust-api": {
        "language": "rust",
        "kind": "service",
        "git_host": "gitlab",
        "integration_branch": "dev",
        "frontend": "none",
    },
    "rust-command": {
        "language": "rust",
        "kind": "cli",
        "git_host": "github",
        "integration_branch": "dev",
    },
    "rust-library": {
        "language": "rust",
        "kind": "package",
        "git_host": "gitlab",
        "integration_branch": "main",
    },
}


def _run(project: Path, *command: str) -> str:
    """Run a command in the project as its developer would, without this repository's Python.

    `uv run` names its venv in VIRTUAL_ENV, and CI pins its version in UV_PYTHON.
    """
    ours = {"VIRTUAL_ENV", "UV_PYTHON"}
    env = {key: value for key, value in os.environ.items() if key not in ours}
    done = subprocess.run(
        command, cwd=project, env=env, check=False, capture_output=True, text=True, timeout=600
    )
    output = done.stdout + done.stderr
    assert done.returncode == 0, f"{' '.join(command)}\n{output}"
    return output


def _generate(name: str, tmp_path: Path) -> Path:
    """The variant, ready for its own checks."""
    answers = VARIANTS[name]
    rust, page = answers.get("language") == "rust", answers.get("frontend") == "vite"
    native = {"rust": ["cargo"], "cpp": ["g++"], "both": ["cargo", "g++"]}
    parts = native.get(answers.get("native", "none"), [])
    for program in ["cargo"] * rust + ["npm"] * (rust and page) + parts:
        if shutil.which(program) is None and not os.environ.get("CI"):
            pytest.skip(f"{program} is not installed")
    project = generate_project(tmp_path / name, {**answers, "project_name": name})
    if not rust:
        _run(project, "uv", "sync", "--extra", "dev")
    if page:
        browser = (
            ["just", "browser"] if rust else ["uv", "run", "playwright", "install", "chromium"]
        )
        _run(project, *browser)
    return project


@pytest.fixture(scope="session", autouse=True)
def _compile_dependencies_once(tmp_path_factory: pytest.TempPathFactory) -> None:
    os.environ["CARGO_TARGET_DIR"] = str(tmp_path_factory.mktemp("target"))


def _docker_runs() -> bool:
    if os.environ.get("CI"):
        return True
    found = shutil.which("docker") is not None
    return found and subprocess.run(["docker", "info"], capture_output=True).returncode == 0


def _service(tmp_path: Path) -> Path:
    return generate_project(tmp_path / "svc", {**VARIANTS["service-full"], "project_name": "svc"})


@pytest.mark.parametrize("name", VARIANTS)
def test_a_generated_project_passes_its_own_checks(name: str, tmp_path: Path) -> None:
    answers = VARIANTS[name]
    project = _generate(name, tmp_path)
    rust = answers.get("language") == "rust"
    if answers["kind"] == "service" and not _docker_runs():
        _run(project, "just", "check" if rust else "test")
        pytest.skip("Docker is not running: no end-to-end test of the image")
    _run(project, "just", "check")
    if rust and answers["kind"] == "service":
        _run(project, "just", "e2e-image")
    if answers.get("evals") == "pytest":
        _run(project, "just", "eval")

    for path in [*project.rglob("*.yml"), *project.rglob(".git*/**/*.yml")]:
        if ".venv" not in path.parts:
            assert yaml.safe_load(path.read_text(encoding="utf-8")), path


@pytest.mark.parametrize("name", ["service-full", "service-web"])
def test_a_generated_frontend_builds(name: str, tmp_path: Path) -> None:
    if shutil.which("npm") is None and not os.environ.get("CI"):
        pytest.skip("npm is not installed")
    project = generate_project(tmp_path / name, {**VARIANTS[name], "project_name": name})
    _run(project / "frontend", "npm", "install", "--no-audit", "--no-fund")
    _run(project / "frontend", "npm", "run", "build")
    assert (project / "frontend" / "dist" / "index.html").is_file()


@pytest.mark.parametrize("name", VARIANTS)
def test_the_agent_rules_fit_the_integration_branch(name: str, tmp_path: Path) -> None:
    project = generate_project(tmp_path / name, {**VARIANTS[name], "project_name": name})
    ci = ".github/workflows/ci.yml"
    ci = ci if VARIANTS[name]["git_host"] == "github" else ".gitlab-ci.yml"
    two_branches = VARIANTS[name]["integration_branch"] == "dev"
    for file in ("AGENTS.md", "CONTRIBUTING.md"):
        text = (project / file).read_text(encoding="utf-8")
        assert ("`dev`" in text) == two_branches, file
        assert "`main` or `main`" not in text, file
    jobs = yaml.safe_load((project / ci).read_text(encoding="utf-8"))
    jobs = jobs.get("jobs", jobs)
    assert ("target-branch" in jobs) == two_branches
    if two_branches and VARIANTS[name]["git_host"] == "github":
        # GitHub's own expressions come through the template as they are.
        gate = jobs["target-branch"]["steps"][0]
        assert gate["env"] == {"BASE": "${{ github.base_ref }}", "HEAD": "${{ github.head_ref }}"}


@pytest.mark.parametrize(
    ("source", "target", "allowed"),
    [("feat/x", "main", False), ("dev", "main", True), ("feat/x", "dev", True)],
)
@pytest.mark.parametrize("name", ["service-data", "service-web"])
def test_the_branch_gate(
    name: str, source: str, target: str, allowed: bool, tmp_path: Path
) -> None:
    project = generate_project(tmp_path / name, {**VARIANTS[name], "project_name": name})
    if VARIANTS[name]["git_host"] == "github":
        ci = yaml.safe_load((project / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
        script = ci["jobs"]["target-branch"]["steps"][0]["run"]
        env = {"BASE": target, "HEAD": source}
    else:
        ci = yaml.safe_load((project / ".gitlab-ci.yml").read_text(encoding="utf-8"))
        script = ci["target-branch"]["script"][0]
        env = {
            "CI_MERGE_REQUEST_TARGET_BRANCH_NAME": target,
            "CI_MERGE_REQUEST_SOURCE_BRANCH_NAME": source,
        }
    done = subprocess.run(["bash", "-c", script], env=env, check=False, capture_output=True)
    assert (done.returncode == 0) == allowed


@pytest.mark.parametrize(
    ("name", "file", "good", "bad"),
    [
        # What a user meets but no other test of the project looks at.
        (
            "library-github",
            "pyproject.toml",
            "[tool.hatch.build.targets.wheel]",
            '[tool.hatch.build.targets.wheel]\nexclude = ["hello.py"]',
        ),
        ("agent-github", "src/{package}/__main__.py", "    print(run(query))", "    run(query)"),
        ("service-full", "frontend/nginx.conf", "http://api:8000/;", "http://api:8000/v0/;"),
        ("service-bare", "Dockerfile", ".api:app", ".app:api"),
        ("rust-page", "web/src/api.ts", "'/api/settle'", "'/api/settled'"),
    ],
)
def test_the_end_to_end_tests_find_what_the_others_miss(
    name: str, file: str, good: str, bad: str, tmp_path: Path
) -> None:
    if name.startswith("service") and not _docker_runs():
        pytest.skip("Docker is not running")
    project = _generate(name, tmp_path)
    path = project / file.format(package=name.replace("-", "_"))
    text = path.read_text(encoding="utf-8")
    assert good in text
    path.write_text(text.replace(good, bad), encoding="utf-8")

    if name.startswith(("library", "service")):
        _run(project, "uv", "sync", "--extra", "dev")  # The changed file may be about the package.
    _run(project, "just", "test")
    with pytest.raises(AssertionError, match=r"test_greeting\.py|settle\.spec\.ts"):
        _run(project, "just", "e2e")


@pytest.mark.parametrize(
    ("line", "complaint"),
    [
        ("use axum::Router;", "axum"),
        ("pub fn shallow() {}", "missing documentation"),
    ],
)
def test_the_compiler_keeps_a_rust_module_behind_its_interface(
    line: str, complaint: str, tmp_path: Path
) -> None:
    project = _generate("rust-api", tmp_path)
    module = project / "crates" / "settle" / "src" / "lib.rs"
    module.write_text(module.read_text(encoding="utf-8") + f"\n{line}\n", encoding="utf-8")
    with pytest.raises(AssertionError, match=complaint):
        _run(project, "just", "lint")


@pytest.mark.parametrize(
    ("name", "file", "good", "bad"),
    [
        ("library-github", "parts/names/src/lib.rs", "x != y", "x == y"),
        ("library-gitlab", "parts/area/src/area.cpp", "return c2::Area(", "return -c2::Area("),
    ],
)
def test_a_change_in_a_part_reaches_the_python_that_uses_it(
    name: str, file: str, good: str, bad: str, tmp_path: Path
) -> None:
    project = _generate(name, tmp_path)
    source = project / file
    text = source.read_text(encoding="utf-8")
    assert good in text
    source.write_text(text.replace(good, bad), encoding="utf-8")
    with pytest.raises(AssertionError, match=r"test_(names|area)\.py"):
        _run(project, "just", "test")


@pytest.fixture(scope="module")
def mermaid(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """What GitHub and GitLab draw the diagrams with."""
    folder = tmp_path_factory.mktemp("mermaid")
    _run(folder, "npm", "pack", "--silent", "mermaid@11.17.2")
    _run(folder, "tar", "xf", "mermaid-11.17.2.tgz")
    return folder / "package" / "dist" / "mermaid.min.js"


@pytest.mark.parametrize("name", VARIANTS)
def test_the_architecture_can_be_read(name: str, tmp_path: Path, mermaid: Path, page: Page) -> None:
    project = generate_project(tmp_path / name, {**VARIANTS[name], "project_name": name})
    page.add_script_tag(path=mermaid)
    drawn = 0
    for chapter in (project / "docs").rglob("*.md"):
        text = chapter.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)#]+)", text):
            assert "://" in target or (chapter.parent / target).exists(), (chapter.name, target)
        for diagram in re.findall(r"```mermaid\n(.*?)```", text, flags=re.DOTALL):
            drawn += 1
            page.evaluate("([id, text]) => mermaid.render(id, text)", [f"d{drawn}", diagram])
    assert drawn == (4 if VARIANTS[name]["kind"] == "service" else 3)


@pytest.mark.parametrize(
    ("name", "part", "recipe"),
    [("rust-library", "crates/trips", "docs"), ("service-bare", "src/service_bare/trips", "test")],
)
def test_a_new_part_needs_its_line_in_the_architecture(
    name: str, part: str, recipe: str, tmp_path: Path
) -> None:
    project = _generate(name, tmp_path)
    (project / part).mkdir()
    (project / part / "__init__.py").touch()
    with pytest.raises(AssertionError, match=f"has no line for[^$]*{part}|{part}[^$]*has no line"):
        _run(project, "just", recipe)

    chapter = project / "docs" / "architecture" / "05-building-blocks.md"
    line = f"| `{part}/` | Trips | How they are kept |\n"
    chapter.write_text(chapter.read_text(encoding="utf-8") + line, encoding="utf-8")
    _run(project, "just", recipe)

    shutil.rmtree(project / part)
    with pytest.raises(AssertionError, match="which is gone|is out of date"):
        _run(project, "just", recipe)


@pytest.mark.parametrize("name", ["agent-gitlab", "rust-library"])
def test_the_gitlab_job_runs_in_its_image(name: str, tmp_path: Path) -> None:
    if not _docker_runs():
        pytest.skip("Docker is not running")
    project = _generate(name, tmp_path)
    if name.startswith("rust"):
        _run(project, "cargo", "generate-lockfile")  # As the first `just check` does.
    job = yaml.safe_load((project / ".gitlab-ci.yml").read_text(encoding="utf-8"))["check"]
    steps = ["cp -r /project /build", "cd /build", *job["before_script"], *job["script"]]
    mount = f"{project}:/project:ro"
    _run(project, "docker", "run", "--rm", "-v", mount, job["image"], "sh", "-ec", "\n".join(steps))


def test_the_security_job_audits_the_project(tmp_path: Path) -> None:
    project = _service(tmp_path)
    workflow = yaml.safe_load((project / ".github/workflows/security.yml").read_text("utf-8"))
    commands = [step["run"] for step in workflow["jobs"]["pip-audit"]["steps"] if "run" in step]
    export = next(command for command in commands if command.startswith("uv export"))
    _run(project, *export.split())
    # Only what is audited, not whether it is safe: that changes from one day to the next.
    audited = (project / "audit.txt").read_text(encoding="utf-8")
    assert "fastapi==" in audited and "psycopg==" in audited
    assert any("pip-audit --requirement audit.txt" in command for command in commands)


@pytest.mark.parametrize(
    "line",
    [
        "from svc.adapters.postgres.ping import ping_database",
        "from svc.adapters import postgres",
        "import svc.settings",
        "from ..adapters import postgres",
        "from .. import api",
        "import httpx",
    ],
)
def test_the_domain_cannot_import_outward(line: str, tmp_path: Path) -> None:
    project = _service(tmp_path)
    tests = [sys.executable, "-m", "pytest", "-q", "tests/test_microarchitecture.py"]
    leak = project / "src" / "svc" / "domain" / "leak.py"

    # The words alone are no import.
    leak.write_text('"""Knows nothing of fastapi, psycopg or svc.adapters."""\n', encoding="utf-8")
    assert subprocess.run(tests, cwd=project, check=False, capture_output=True).returncode == 0
    leak.write_text(f"{line}\n", encoding="utf-8")
    assert subprocess.run(tests, cwd=project, check=False, capture_output=True).returncode == 1
