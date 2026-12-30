"""What a service in Rust stores lasts, and its runbook brings it back."""

from __future__ import annotations

import json
import re
import socket
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from projects import docker_runs, generate, run


@pytest.fixture(params=["rust-sqlite", "rust-postgres"])
def running(
    request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[Path, str]]:
    """A project whose image runs, and its address."""
    if not docker_runs():
        pytest.skip("Docker is not running")
    project = generate(request.param, tmp_path)
    # As the first `just check` does.
    run(project, "cargo", "generate-lockfile")
    if (project / "web").exists():
        run(project, "npm", "--prefix", "web", "install", "--package-lock-only")
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = str(free.getsockname()[1])
    monkeypatch.setenv("COMPOSE_PROJECT_NAME", f"formwork-{port}")
    monkeypatch.setenv("PORT", port)
    monkeypatch.setenv("DB_PORT", "0")
    try:
        run(project, "docker", "compose", "up", "--build", "--wait")
        yield project, f"http://127.0.0.1:{port}/api"
    finally:
        run(project, "docker", "compose", "down", "--volumes", "--rmi", "local")


def _ask(address: str, expense: dict[str, Any] | None = None) -> tuple[int, Any]:
    body = None if expense is None else json.dumps(expense).encode()
    request = urllib.request.Request(address, body, {"content-type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=20) as answer:
            return answer.status, json.load(answer)
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def _paid(payer: str) -> dict[str, Any]:
    return {"payer": payer, "cents": 1000, "shared_by": ["Ada", "Ben"]}


def test_what_is_stored_lasts_and_comes_back_from_a_backup(running: tuple[Path, str]) -> None:
    project, api = running
    trip = f"{api}/groups/trip"
    _ask(f"{trip}/expenses", _paid("Ada"))
    run(project, "docker", "compose", "down")
    run(project, "docker", "compose", "up", "--wait")
    before = _ask(trip)
    assert before[1]["expenses"] == [_paid("Ada")]

    runbook = (project / "docs" / "runbooks" / "README.md").read_text(encoding="utf-8")
    chapter = runbook.split("## Back up and restore")[1].split("\n## ")[0]
    back_up, restore = re.findall(r"```bash\n(.*?)```", chapter, re.DOTALL)
    run(project, "bash", "-ec", back_up)
    run(project, "docker", "compose", "up", "--wait")
    _ask(f"{trip}/expenses", _paid("Ben"))
    assert _ask(trip) != before
    run(project, "bash", "-ec", restore)
    run(project, "docker", "compose", "up", "--wait")
    assert _ask(trip) == before
    # It can be written to as well.
    assert _ask(f"{trip}/expenses", _paid("Ben"))[1]["expenses"] == [_paid("Ada"), _paid("Ben")]

    # Many write at once, and nothing gets lost.
    with ThreadPoolExecutor(50) as people:
        many = [
            people.submit(_ask, f"{api}/groups/many/expenses", _paid("Ada")) for _ in range(500)
        ]
        assert {written.result()[0] for written in many} == {200}
    assert len(_ask(f"{api}/groups/many")[1]["expenses"]) == 500

    if "db" in run(project, "docker", "compose", "config", "--services").split():
        run(project, "docker", "compose", "stop", "db")
        assert _ask(f"{api}/ready")[0] == 503
        run(project, "docker", "compose", "up", "--wait", "db")
        assert _ask(f"{api}/ready")[0] == 200
        _more_wait_than_there_are_threads(project, api)
        assert len(_ask(trip)[1]["expenses"]) == 2


def _more_wait_than_there_are_threads(project: Path, api: str) -> None:
    """The database hangs. Whoever needs it waits and is told so, and all others are served."""
    run(project, "docker", "compose", "pause", "db")
    with ThreadPoolExecutor(200) as people:
        waiting = [people.submit(_ask, f"{api}/groups/trip") for _ in range(200)]
        time.sleep(1)
        begin = time.monotonic()
        assert _ask(f"{api}/health")[0] == 200
        assert time.monotonic() - begin < 1
        assert not any(request.done() for request in waiting)
        sorry = (500, "Something is wrong on the server. Try again later.")
        assert {request.result() for request in waiting} == {sorry}
    run(project, "docker", "compose", "unpause", "db")
