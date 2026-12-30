"""What a service stores lasts, and its runbook brings it back."""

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


class Service:
    """A generated service whose image runs, and the example that it stores."""

    def __init__(self, project: Path, address: str) -> None:
        self.project = project
        self._rust = (project / "Cargo.toml").exists()
        self._address = f"{address}/api" if self._rust else address

    def ask(self, path: str, body: dict[str, Any] | None = None) -> tuple[int, Any]:
        """What it answers to a request, or to a body that is sent to it."""
        data = None if body is None else json.dumps(body).encode()
        headers = {"content-type": "application/json"}
        request = urllib.request.Request(f"{self._address}{path}", data, headers)
        try:
            with urllib.request.urlopen(request, timeout=20) as answer:
                return answer.status, json.load(answer)
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode()

    def store(self, name: str) -> int:
        """Stores something with this name, and gives the status."""
        if self._rust:
            expense = {"payer": name, "cents": 1000, "shared_by": ["Ada", "Ben"]}
            return self.ask("/groups/trip/expenses", expense)[0]
        return self.ask("/guests", {"name": name})[0]

    def look(self) -> tuple[int, Any]:
        """Asks for what is stored."""
        return self.ask("/groups/trip" if self._rust else "/guests")

    def stored(self) -> list[str]:
        """The names, the first one first."""
        status, answer = self.look()
        assert status == 200, answer
        if self._rust:
            return [expense["payer"] for expense in answer["expenses"]]
        return answer["guests"]


@pytest.fixture(params=["rust-sqlite", "rust-postgres", "service-sqlite", "service-data"])
def service(
    request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Service]:
    if not docker_runs():
        pytest.skip("Docker is not running")
    project = generate(request.param, tmp_path)
    # As the first `just check` does.
    if (project / "Cargo.toml").exists():
        run(project, "cargo", "generate-lockfile")
    if (project / "web").exists():
        run(project, "npm", "--prefix", "web", "install", "--package-lock-only")
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = str(free.getsockname()[1])
    monkeypatch.setenv("COMPOSE_PROJECT_NAME", f"formwork-{port}")
    for name in ("PORT", "API_PORT"):
        monkeypatch.setenv(name, port)
    for name in ("WEB_PORT", "DB_PORT"):
        monkeypatch.setenv(name, "0")
    try:
        run(project, "docker", "compose", "up", "--build", "--wait")
        yield Service(project, f"http://127.0.0.1:{port}")
    finally:
        run(project, "docker", "compose", "down", "--volumes", "--rmi", "local")


def test_what_is_stored_lasts_and_comes_back_from_a_backup(service: Service) -> None:
    project = service.project
    service.store("Ada")
    run(project, "docker", "compose", "down")
    run(project, "docker", "compose", "up", "--wait")
    assert service.stored() == ["Ada"]

    runbook = (project / "docs" / "runbooks" / "README.md").read_text(encoding="utf-8")
    chapter = runbook.split("## Back up and restore")[1].split("\n## ")[0]
    back_up, restore = re.findall(r"```bash\n(.*?)```", chapter, re.DOTALL)
    run(project, "bash", "-ec", back_up)
    run(project, "docker", "compose", "up", "--wait")
    service.store("Ben")
    assert service.stored() == ["Ada", "Ben"]
    run(project, "bash", "-ec", restore)
    run(project, "docker", "compose", "up", "--wait")
    assert service.stored() == ["Ada"]
    # It can be written to as well.
    service.store("Cy")
    assert service.stored() == ["Ada", "Cy"]

    # Many write at once, and nothing gets lost.
    with ThreadPoolExecutor(50) as people:
        many = [people.submit(service.store, f"Guest {number}") for number in range(500)]
        assert {written.result() for written in many} == {200}
    assert {*service.stored()} == {"Ada", "Cy", *(f"Guest {number}" for number in range(500))}

    if "db" in run(project, "docker", "compose", "config", "--services").split():
        run(project, "docker", "compose", "stop", "db")
        assert service.ask("/ready")[0] == 503
        run(project, "docker", "compose", "up", "--wait", "db")
        assert service.ask("/ready")[0] == 200
        _more_wait_than_there_are_threads(service)
        assert len(service.stored()) == 502


def _more_wait_than_there_are_threads(service: Service) -> None:
    """The database hangs. Whoever needs it waits and is told so, and all others are served."""
    run(service.project, "docker", "compose", "pause", "db")
    with ThreadPoolExecutor(200) as people:
        waiting = [people.submit(service.look) for _ in range(200)]
        time.sleep(1)
        begin = time.monotonic()
        assert service.ask("/health")[0] == 200
        assert time.monotonic() - begin < 1
        assert not any(request.done() for request in waiting)
        # Nothing of the reason gets out.
        sorry = {"Something is wrong on the server. Try again later.", "Internal Server Error"}
        for request in waiting:
            status, text = request.result()
            assert status == 500 and text in sorry
    run(service.project, "docker", "compose", "unpause", "db")
