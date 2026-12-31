"""The projects that the tests generate, and how a developer uses them."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import urllib.error
import urllib.request
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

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
    "service-sqlite": {
        "kind": "service",
        "git_host": "github",
        "integration_branch": "main",
        "frontend": "vite",
        "database": "sqlite",
        "evals": "off",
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
        "database": "postgres",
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
        "python_version": "3.12",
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
        "database": "none",
    },
    "rust-api": {
        "language": "rust",
        "kind": "service",
        "git_host": "gitlab",
        "integration_branch": "dev",
        "frontend": "none",
        "database": "none",
        "native": "cpp",
        "worker": "python",
    },
    "rust-mixed": {
        "language": "rust",
        "kind": "service",
        "git_host": "github",
        "integration_branch": "main",
        "frontend": "vite",
        "database": "postgres",
        "native": "cpp",
        "worker": "python",
    },
    "rust-sqlite": {
        "language": "rust",
        "kind": "service",
        "git_host": "github",
        "integration_branch": "main",
        "frontend": "vite",
        "database": "sqlite",
    },
    "rust-postgres": {
        "language": "rust",
        "kind": "service",
        "git_host": "gitlab",
        "integration_branch": "main",
        "frontend": "none",
        "database": "postgres",
    },
    "rust-command": {
        "language": "rust",
        "kind": "cli",
        "git_host": "github",
        "integration_branch": "dev",
        "native": "cpp",
    },
    "rust-library": {
        "language": "rust",
        "kind": "package",
        "git_host": "gitlab",
        "integration_branch": "main",
    },
    "rust-geometry": {
        "language": "rust",
        "kind": "package",
        "git_host": "github",
        "integration_branch": "main",
        "native": "cpp",
    },
}


def environment() -> dict[str, str]:
    """That of a developer in a generated project, without this repository's Python.

    `uv run` names its venv in VIRTUAL_ENV, and CI pins its version in UV_PYTHON.
    """
    ours = {"VIRTUAL_ENV", "UV_PYTHON"}
    return {key: value for key, value in os.environ.items() if key not in ours}


def run(project: Path, *command: str) -> str:
    """Run a command in the project as its developer would."""
    done = subprocess.run(
        command,
        cwd=project,
        env=environment(),
        check=False,
        capture_output=True,
        text=True,
        timeout=600,
    )
    output = done.stdout + done.stderr
    assert done.returncode == 0, f"{' '.join(command)}\n{output}"
    return output


def generate(name: str, tmp_path: Path) -> Path:
    """The variant, ready for its own checks."""
    answers = VARIANTS[name]
    rust, page = answers.get("language") == "rust", answers.get("frontend") == "vite"
    native = {"rust": ["cargo"], "cpp": ["g++"], "both": ["cargo", "g++"]}
    parts = native.get(answers.get("native", "none"), [])
    # A part in Python gets CMake with its packages. Cargo takes the one of the system.
    parts += ["cmake"] * (rust and "g++" in parts)
    for program in ["cargo"] * rust + ["npm"] * page + parts:
        if shutil.which(program) is None and not os.environ.get("CI"):
            pytest.skip(f"{program} is not installed")
    project = generate_project(tmp_path / name, {**answers, "project_name": name})
    if not rust:
        run(project, "uv", "sync", "--extra", "dev")
    if page:
        browser = (
            ["just", "browser"] if rust else ["uv", "run", "playwright", "install", "chromium"]
        )
        run(project, *browser)
    return project


def docker_runs() -> bool:
    """Whether images for Linux can. GitHub's computers with Windows have a Docker without them."""
    if os.environ.get("CI") and os.name != "nt":
        return True
    if shutil.which("docker") is None:
        return False
    asked = ["docker", "info", "--format", "{{.OSType}}"]
    return subprocess.run(asked, capture_output=True, text=True).stdout.strip() == "linux"


def write_lock_files(project: Path) -> None:
    """As the first `just check` does."""
    for folder in (project, *project.glob("parts/*/"), *project.glob("workers/*/")):
        if (folder / "Cargo.toml").exists():
            run(folder, "cargo", "generate-lockfile")
        if (folder / "pyproject.toml").exists() and folder.parent.name != "parts":
            run(folder, "uv", "lock")
    for page in ("web", "e2e", "frontend"):
        if (project / page).exists():
            run(project, "npm", "--prefix", page, "install", "--package-lock-only")


@contextmanager
def in_docker(project: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[str]:
    """The service as `just up` starts it, on ports of its own. Gives its address."""
    if not docker_runs():
        pytest.skip("Docker is not running")
    write_lock_files(project)
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = str(free.getsockname()[1])
    monkeypatch.setenv("COMPOSE_PROJECT_NAME", f"formwork-{port}")
    for name in ("PORT", "API_PORT"):
        monkeypatch.setenv(name, port)
    monkeypatch.setenv("DB_PORT", "0")
    try:
        run(project, "docker", "compose", "up", "--build", "--wait")
        yield f"http://127.0.0.1:{port}"
    finally:
        run(project, "docker", "compose", "down", "--volumes", "--rmi", "local")


def ask(address: str, body: dict[str, Any] | None = None, patience: float = 20) -> tuple[int, Any]:
    """What a service answers to a request, or to a body that is sent to it."""
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(address, data, {"content-type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=patience) as answer:
            return answer.status, json.load(answer)
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def run_steps(folder: Path, steps: str) -> None:
    """Runs commands one after the other in one shell, as somebody who pastes them."""
    env = environment()
    env |= {f"GIT_{who}_NAME": "Test" for who in ("AUTHOR", "COMMITTER")}
    env |= {f"GIT_{who}_EMAIL": "test@example.com" for who in ("AUTHOR", "COMMITTER")}
    # The first branch of a git that nobody has set up.
    env |= {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "init.defaultBranch"}
    env["GIT_CONFIG_VALUE_0"] = "master"
    done = subprocess.run(
        ["sh", "-ec", steps], cwd=folder, env=env, check=False, capture_output=True, text=True
    )
    assert done.returncode == 0, done.stdout + done.stderr
