"""What a service stores lasts, and its runbook brings it back."""

from __future__ import annotations

import re
import socket
import subprocess
import time
import urllib.error
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from projects import ask, docker_runs, environment, generate, in_docker, run


class Service:
    """A generated service whose image runs, and the example that it stores."""

    def __init__(self, project: Path, address: str) -> None:
        self.project = project
        self._rust = (project / "Cargo.toml").exists()
        api_only = not (self._rust or (project / "frontend").exists())
        api = "" if api_only else "/api"
        self._address = f"{address}{api}"
        self.route = f"{api}/groups/{{group}}" if self._rust else f"{api}/guests"
        self.program = "app" if self._rust else "api"

    def ask(self, path: str, body: dict[str, Any] | None = None) -> tuple[int, Any]:
        """What it answers to a request, or to a body that is sent to it."""
        return ask(f"{self._address}{path}", body)

    def store(self, name: str) -> int:
        """Stores something with this name, and gives the status."""
        if self._rust:
            expense = {"payer": name, "cents": 1000, "shared_by": ["Ada", "Ben"]}
            return self.ask("/groups/trip/expenses", expense)[0]
        return self.ask("/guests", {"name": name})[0]

    def look(self) -> tuple[int, Any]:
        """Asks for what is stored."""
        return self.ask("/groups/trip" if self._rust else "/guests")

    def log(self) -> str:
        """What the runbook's command shows."""
        runbook = (self.project / "docs" / "runbooks" / "README.md").read_text(encoding="utf-8")
        chapter = runbook.split("## The log")[1].split("\n## ")[0]
        (look,) = re.findall(r"```bash\n(.*?)```", chapter, re.DOTALL)
        return run(self.project, "bash", "-ec", look)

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
    project = generate(request.param, tmp_path)
    if request.param in {"rust-postgres", "service-data"}:
        # A change to the tables may take longer than a person waits.
        (migrations,) = (path for path in project.rglob("migrations") if path.is_dir())
        (migrations / "0002_slow.sql").write_text("SELECT pg_sleep(7);\n", encoding="utf-8")
    with in_docker(project, monkeypatch) as address:
        yield Service(project, address)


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

    _the_log_says_how_it_went_and_not_who_asked(service)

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
        _a_query_that_takes_too_long_ends(service)
        assert len(service.stored()) == 502


@pytest.mark.parametrize("name", ["rust-sqlite", "rust-postgres", "service-sqlite", "service-data"])
def test_a_migration_that_loses_what_is_stored_does_not_pass(name: str, tmp_path: Path) -> None:
    """It works on a new database, so none of the other tests can notice it."""
    if name in {"rust-postgres", "service-data"} and not docker_runs():
        pytest.skip("Docker is not running")
    project = generate(name, tmp_path)
    (first,) = (path for path in project.rglob("0001_*.sql") if "target" not in path.parts)
    table = first.stem.removeprefix("0001_")
    keeps = f"ALTER TABLE {table} ADD COLUMN note TEXT NOT NULL DEFAULT '';\n"
    second = first.with_name("0002_second.sql")
    second.write_text(keeps, encoding="utf-8")
    run(project, "just", "test")

    second.write_text(f"DROP TABLE {table};\n{first.read_text(encoding='utf-8')}", encoding="utf-8")
    with pytest.raises(AssertionError) as found:
        run(project, "just", "test")

    failed = r"^test (\w+) \.\.\. FAILED|^FAILED \S+::(\w+)"
    names = {"".join(match) for match in re.findall(failed, str(found.value), re.MULTILINE)}
    assert {test.removeprefix("test_") for test in names} == {
        "what_an_older_version_stored_is_still_there"
    }


def _the_log_says_how_it_went_and_not_who_asked(service: Service) -> None:
    """A line for each request, and none for what asks all the time."""
    assert service.ask("/health")[0] == service.ask("/ready")[0] == 200
    assert service.look()[0] == 200
    service.ask("/nothing/secret?word=secret")
    log = service.log()
    when, how = r"\d{4}-\d\d-\d\dT[\d:]{8}\.\d+Z", r"status=200 ms=\d+"
    line = rf"\| {when}  INFO request method=GET path={re.escape(service.route)} {how}$"
    assert re.search(line, log.splitlines()[-2]), log
    # Whoever knows the name of a group can see it.
    assert not re.search(r"secret|trip|health|ready", log), log
    keeps = ["docker", "inspect", "--format", "{{.HostConfig.LogConfig.Type}}"]
    program = run(service.project, "docker", "compose", "ps", "--quiet", service.program).strip()
    assert run(service.project, *keeps, program).strip() == "local", "Its log never ends."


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


def _a_query_that_takes_too_long_ends(service: Service) -> None:
    """Somebody holds the table. Whoever needs it is told so, and leaves no work behind."""
    (url,) = re.findall(r"DATABASE_URL: (\S+)", run(service.project, "docker", "compose", "config"))
    psql = [
        "docker",
        "compose",
        "exec",
        "-T",
        "db",
        "psql",
        "-U",
        "app",
        "-tAd",
        url.split("/")[-1],
    ]
    table = "expense" if (service.project / "Cargo.toml").exists() else "guest"
    hold = f"BEGIN; LOCK TABLE {table}; SELECT pg_sleep(60)"
    waiting = "SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock'"
    with subprocess.Popen([*psql, "-c", hold], cwd=service.project) as holder:
        try:
            time.sleep(2)
            begin = time.monotonic()
            assert service.look()[0] == 500
            assert 3 < time.monotonic() - begin < 10
            line = f"ERROR request method=GET path={service.route} status=500 ms="
            assert re.search(re.escape(line) + r"\d+ reason=", service.log())
            assert run(service.project, *psql, "-c", waiting).strip() == "0"

            # Also when the service is gone before the query.
            with ThreadPoolExecutor(1) as people:
                asked = people.submit(service.look)
                time.sleep(1)
                assert run(service.project, *psql, "-c", waiting).strip() == "1"
                run(service.project, "docker", "compose", "kill", service.program)
                assert asked.exception()
            time.sleep(6)
            assert run(service.project, *psql, "-c", waiting).strip() == "0"
        finally:
            end = "SELECT pg_terminate_backend(pid) FROM pg_stat_activity"
            run(service.project, *psql, "-c", f"{end} WHERE wait_event = 'PgSleep'")
            holder.wait(timeout=10)
    run(service.project, "docker", "compose", "up", "--wait")


@pytest.mark.parametrize("name", ["service-sqlite", "service-bare"])
def test_a_container_in_python_writes_only_where_it_should(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = generate(name, tmp_path)
    write = "from pathlib import Path; Path('{}/file').write_text('x')"
    python = ["docker", "compose", "exec", "-T", "api", "python", "-c"]
    with in_docker(project, monkeypatch):
        # A large upload waits there.
        run(project, *python, write.format("/tmp"))
        for folder in ("/app/.venv", "/var/tmp"):
            with pytest.raises(AssertionError, match="Read-only file system"):
                run(project, *python, write.format(folder))


def test_a_sqlite_address_may_have_two_slashes(tmp_path: Path) -> None:
    """As many tools write it, and as the services in Rust take it."""
    project = generate("service-sqlite", tmp_path)
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = str(free.getsockname()[1])
    api = "/api" if (project / "frontend").exists() else ""
    env = {**environment(), "DATABASE_URL": "sqlite://trips.db"}
    command = ["uv", "run", "uvicorn", "service_sqlite.api:app", "--port", port]
    with subprocess.Popen(command, cwd=project, env=env) as program:
        try:
            address = f"http://127.0.0.1:{port}{api}/guests"
            for _ in range(300):
                assert program.poll() is None, "it did not start"
                try:
                    assert ask(address, {"name": "Ada"})[0] == 200
                    break
                except urllib.error.URLError:
                    time.sleep(0.2)
            assert ask(address) == (200, {"guests": ["Ada"]})
        finally:
            program.terminate()
    assert (project / "trips.db").is_file()
