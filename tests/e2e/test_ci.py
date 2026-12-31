"""What the generated projects run on GitHub and GitLab, run here."""

from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml
from projects import VARIANTS, docker_runs, generate, run, write_lock_files

from copier_formwork.server import generate_project

ON_GITHUB = [name for name, answers in VARIANTS.items() if answers["git_host"] == "github"]


def _workflow(project: Path, name: str) -> dict[str, Any]:
    return yaml.safe_load((project / ".github" / "workflows" / name).read_text(encoding="utf-8"))


def _gitlab_job(project: Path, name: str) -> dict[str, Any]:
    """The job with what it takes over from others."""
    jobs = yaml.safe_load((project / ".gitlab-ci.yml").read_text(encoding="utf-8"))
    job = jobs[name]
    while "extends" in job:
        others = job.pop("extends")
        for other in [others] if isinstance(others, str) else reversed(others):
            job = {**jobs[other], **job}
    return job


@pytest.mark.parametrize("name", VARIANTS)
def test_ci_runs_every_recipe_of_the_gate(name: str, tmp_path: Path) -> None:
    project = generate_project(tmp_path / name, {**VARIANTS[name], "project_name": name})
    recipes = json.loads(run(project, "just", "--dump", "--dump-format", "json"))["recipes"]
    gate = {needed["recipe"] for needed in recipes["check"]["dependencies"]}
    assert not recipes["check"]["body"], "What stands here itself does not run in CI."
    if name in ON_GITHUB:
        job = _workflow(project, "ci.yml")["jobs"]["recipe"]
        steps = [step.get("run", "") for step in job["steps"]]
        assert any(step.endswith("just ${{ matrix.recipe }}") for step in steps)
        in_ci = set(" ".join(job["strategy"]["matrix"]["recipe"]).split())
    else:
        commands = " ".join(
            line for job in ("lint", "test", "e2e") for line in _gitlab_job(project, job)["script"]
        )
        in_ci = {recipe for recipe in recipes if f" {recipe} " in f"{commands} "}
    assert gate <= in_ci


@pytest.mark.parametrize("name", ON_GITHUB)
def test_github_understands_the_workflows(name: str, tmp_path: Path) -> None:
    project = generate_project(tmp_path / name, {**VARIANTS[name], "project_name": name})
    run(project, "git", "init", "--quiet")
    run(project, "actionlint")


@pytest.mark.parametrize("name", ON_GITHUB)
def test_dependabot_looks_after_every_lock_file(name: str, tmp_path: Path) -> None:
    project = generate_project(tmp_path / name, {**VARIANTS[name], "project_name": name})
    write_lock_files(project)
    kinds = {"uv.lock": "uv", "Cargo.lock": "cargo", "package-lock.json": "npm"}
    there = {
        (kind, file.parent)
        for file_name, kind in kinds.items()
        for file in project.rglob(file_name)
        if not {"node_modules", "target", ".venv"} & {*file.parts}
    }
    text = (project / ".github" / "dependabot.yml").read_text(encoding="utf-8")
    actions, *packages = yaml.safe_load(text)["updates"]
    assert actions["package-ecosystem"] == "github-actions"
    looked_after = {
        (update["package-ecosystem"], folder)
        for update in packages
        for pattern in update["directories"]
        for folder in ([project] if pattern == "/" else project.glob(pattern.strip("/")))
    }
    # `parts/*` also finds a part in C++, which has no lock file of its own.
    assert there <= looked_after
    assert {kind for kind, _ in there} == {update["package-ecosystem"] for update in packages}
    assert {update["target-branch"] for update in packages} == {
        VARIANTS[name]["integration_branch"]
    }


@pytest.mark.parametrize(
    ("results", "passes"),
    [
        ("success success", True),
        # There is no target branch to look at after a push.
        ("success skipped", True),
        ("failure success", False),
        ("success failure", False),
        ("cancelled success", False),
        ("skipped skipped", False),
    ],
)
def test_the_required_check_fails_with_any_other(
    results: str, passes: bool, tmp_path: Path
) -> None:
    project = generate_project(tmp_path / "demo", VARIANTS["service-data"])
    jobs = _workflow(project, "ci.yml")["jobs"]
    assert set(jobs["check"]["needs"]) == set(jobs) - {"check"}
    script = jobs["check"]["steps"][0]["run"]
    done = subprocess.run(["bash", "-ec", script], env={"RESULTS": results}, capture_output=True)
    assert (done.returncode == 0) == passes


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


@pytest.fixture
def network(tmp_path: Path) -> Iterator[str]:
    """What a job of GitLab shares with its services."""
    if not docker_runs():
        pytest.skip("Docker is not running")
    name = f"formwork-{os.getpid()}"
    run(tmp_path, "docker", "network", "create", name)
    yield name
    containers = run(tmp_path, "docker", "ps", "--quiet", "--filter", f"network={name}").split()
    if containers:
        run(tmp_path, "docker", "rm", "--force", "--volumes", *containers)
    run(tmp_path, "docker", "network", "rm", name)


@pytest.mark.parametrize("name", ["agent-gitlab", "service-mixed", "rust-api", "rust-postgres"])
def test_the_gitlab_jobs_run_in_their_image(name: str, tmp_path: Path, network: str) -> None:
    project = generate(name, tmp_path)
    if name.startswith("rust"):
        run(project, "cargo", "generate-lockfile")  # As the first `just check` does.
    for worker in project.glob("workers/*/"):
        run(worker, "uv", "lock")
    jobs = [_gitlab_job(project, job) for job in ("lint", "test", "e2e")]
    # Those of a service in Python need Docker, which no job has inside of ours.
    jobs = [job for job in jobs if not job["image"].startswith("ubuntu")]
    first = jobs[0]
    assert all(job["image"] == first["image"] for job in jobs)
    assert all(job["before_script"] == first["before_script"] for job in jobs)
    steps = ["cp -r /project /build", "cd /build", *first["before_script"]]
    steps += [line for job in jobs for line in job["script"]]
    where = [f"--network={network}"]
    for job in jobs:
        where += [f"--env={key}={value}" for key, value in job.get("variables", {}).items()]
    for service in {service for job in jobs for service in job.get("services", [])}:
        alias = service.split(":")[0]
        run(project, "docker", "run", "--detach", *where, f"--network-alias={alias}", service)
        # GitLab waits until a service answers too.
        steps.insert(0, f"until (echo > /dev/tcp/{alias}/5432) 2>&-; do sleep 1; done")
    where.append(f"--volume={project}:/project:ro")
    script = "\n".join(steps)
    run(project, "docker", "run", "--rm", *where, first["image"], "bash", "-ec", script)


@pytest.mark.parametrize(("name", "part"), [("service-bare", "."), ("rust-api", "workers/dates")])
def test_the_scans_find_what_should_not_be_there(name: str, part: str, tmp_path: Path) -> None:
    """Only what is planted, not whether the rest is safe: that changes from one day to the next."""
    if not docker_runs():
        pytest.skip("Docker is not running")
    project = generate(name, tmp_path)
    run(project / part, "uv", "add", "urllib3==1.26.4")
    if name.startswith("rust"):
        run(project, "cargo", "generate-lockfile")
    # In two halves, so that nobody finds a key in this file.
    (project / "notes.txt").write_text("aws_access_key_id = AKIA" + "QX7RLM2WNB4TZK5V\n", "utf-8")
    (project / "Dockerfile.job").write_text('FROM python:3.12\nCMD ["python"]\n', "utf-8")

    with pytest.raises(AssertionError) as files:
        run(project, "just", "scan")
    for found in ("CVE-2021-33503", "AWS Access Key ID", "Specify at least 1 USER"):
        assert found in str(files.value)
    with pytest.raises(AssertionError, match="CVE-2021-33503"):
        run(project, "just", "scan-image")

    job = _gitlab_job(project, "scan")
    in_job = ["docker", "run", "--rm", "-v", f"{project}:/build:ro", "-w", "/build"]
    in_job += ["--entrypoint", "sh", job["image"]["name"], "-ec", "\n".join(job["script"])]
    with pytest.raises(AssertionError, match="CVE-2021-33503"):
        run(project, *in_job)


def _service(tmp_path: Path) -> Path:
    return generate_project(tmp_path / "svc", {**VARIANTS["service-full"], "project_name": "svc"})


def test_the_security_job_audits_the_project(tmp_path: Path) -> None:
    project = _service(tmp_path)
    workflow = yaml.safe_load((project / ".github/workflows/security.yml").read_text("utf-8"))
    commands = [step["run"] for step in workflow["jobs"]["pip-audit"]["steps"] if "run" in step]
    export = next(command for command in commands if command.startswith("uv export"))
    run(project, *export.split())
    # Only what is audited, not whether it is safe: that changes from one day to the next.
    audited = (project / "audit.txt").read_text(encoding="utf-8")
    assert "fastapi==" in audited and "psycopg==" in audited
    assert any("pip-audit --requirement audit.txt" in command for command in commands)
