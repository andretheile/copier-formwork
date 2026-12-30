"""The projects that the tests generate, and how a developer uses them."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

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
        "database": "none",
    },
    "rust-api": {
        "language": "rust",
        "kind": "service",
        "git_host": "gitlab",
        "integration_branch": "dev",
        "frontend": "none",
        "database": "none",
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
    },
    "rust-library": {
        "language": "rust",
        "kind": "package",
        "git_host": "gitlab",
        "integration_branch": "main",
    },
}


def run(project: Path, *command: str) -> str:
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


def generate(name: str, tmp_path: Path) -> Path:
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
        run(project, "uv", "sync", "--extra", "dev")
    if page:
        browser = (
            ["just", "browser"] if rust else ["uv", "run", "playwright", "install", "chromium"]
        )
        run(project, *browser)
    return project


def docker_runs() -> bool:
    if os.environ.get("CI"):
        return True
    found = shutil.which("docker") is not None
    return found and subprocess.run(["docker", "info"], capture_output=True).returncode == 0


def run_steps(folder: Path, steps: str) -> None:
    """Runs commands one after the other in one shell, as somebody who pastes them."""
    env = {key: value for key, value in os.environ.items() if key != "VIRTUAL_ENV"}
    env |= {f"GIT_{who}_NAME": "Test" for who in ("AUTHOR", "COMMITTER")}
    env |= {f"GIT_{who}_EMAIL": "test@example.com" for who in ("AUTHOR", "COMMITTER")}
    # The first branch of a git that nobody has set up.
    env |= {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "init.defaultBranch"}
    env["GIT_CONFIG_VALUE_0"] = "master"
    done = subprocess.run(
        ["sh", "-ec", steps], cwd=folder, env=env, check=False, capture_output=True, text=True
    )
    assert done.returncode == 0, done.stdout + done.stderr
