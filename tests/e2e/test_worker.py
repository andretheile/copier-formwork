"""A worker beside a service may end or hang, and takes nothing else with it."""

from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from projects import ask, generate, in_docker, run

QUESTION = {"words": "vor drei Tagen", "today": "2026-03-02"}
UNDERSTOOD = (200, {"day": "2026-02-27"})


def test_without_its_worker_a_service_does_all_else(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = generate("rust-api", tmp_path)
    with in_docker(project, monkeypatch) as address:

        def all_else_works() -> None:
            begin = time.monotonic()
            sheet = [[0, 0], [2, 0], [2, 1], [0, 1]]
            assert ask(f"{address}/api/covered", {"outlines": [sheet]}) == (200, {"area": 2})
            assert ask(f"{address}/api/ready")[0] == 200
            assert time.monotonic() - begin < 1

        def nobody_understands_a_day() -> None:
            status, sorry = ask(f"{address}/api/day", QUESTION)
            assert status == 503
            # In words for a person, and nothing of the reason.
            assert "Try again later" in sorry and "dates:8000" not in sorry

        assert ask(f"{address}/api/day", QUESTION) == UNDERSTOOD

        run(project, "docker", "compose", "pause", "dates")
        with ThreadPoolExecutor(100) as people:
            waiting = [people.submit(nobody_understands_a_day) for _ in range(100)]
            time.sleep(1)
            assert not any(request.done() for request in waiting)
            all_else_works()
            for request in waiting:
                request.result(timeout=10)

        # The runbook says how to find out, and what to do.
        runbook = (project / "docs" / "runbooks" / "README.md").read_text(encoding="utf-8")
        chapter = runbook.split("## When the worker is away")[1].split("\n## ")[0]
        (look,) = re.findall(r"`(docker compose logs \w+)`", chapter)
        assert "the worker for dates is away" in run(project, "bash", "-ec", look)
        (repair,) = re.findall(r"```bash\n(.*?)```", chapter, re.DOTALL)
        run(project, "bash", "-ec", repair)
        run(project, "docker", "compose", "up", "--wait")
        assert ask(f"{address}/api/day", QUESTION) == UNDERSTOOD

        run(project, "docker", "compose", "stop", "dates")
        nobody_understands_a_day()
        all_else_works()
        run(project, "docker", "compose", "up", "--wait")
        assert ask(f"{address}/api/day", QUESTION) == UNDERSTOOD
