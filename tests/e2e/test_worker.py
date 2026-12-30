"""A worker beside a service may end or hang, and takes nothing else with it."""

from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect
from projects import ask, generate, in_docker, run

QUESTION = {"words": "vor drei Tagen", "today": "2026-03-02"}
UNDERSTOOD = (200, {"day": "2026-02-27"})


def test_without_its_worker_a_service_does_all_else(
    tmp_path: Path, page: Page, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = generate("rust-mixed", tmp_path)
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
            with pytest.raises(TimeoutError):
                ask(f"{address}/api/day", QUESTION, patience=1)
            for request in waiting:
                request.result(timeout=10)

        # Whoever is at the page sees that it takes a moment, then why, and can go on with all else.
        page.goto(address)
        page.get_by_label("Day in words").fill(QUESTION["words"])
        page.get_by_role("button", name="Find day").click()
        expect(page.get_by_role("status")).to_have_text("One moment…")
        for label, text in {"Paid by": "Ada", "Amount": "30", "Shared by": "Ada, Ben"}.items():
            page.get_by_label(label).fill(text)
        page.get_by_role("button", name="Add expense").click()
        expect(page.get_by_text("Ben pays Ada 15.00")).to_be_visible(timeout=1000)
        expect(page.get_by_role("status")).to_contain_text("Try again later", timeout=10_000)

        # The runbook says how to find out, and what to do.
        runbook = (project / "docs" / "runbooks" / "README.md").read_text(encoding="utf-8")
        chapter = runbook.split("## When the worker is away")[1].split("\n## ")[0]
        (look,) = re.findall(r"`(docker compose logs \w+)`", chapter)
        log = run(project, "bash", "-ec", look)
        assert "status=503 ms=5" in log and 'reason="the worker for dates is away' in log
        # One did not wait for the answer. What they asked is nobody's business.
        assert "WARN request without an answer method=POST path=/api/day ms=" in log
        assert QUESTION["words"] not in log
        (repair,) = re.findall(r"```bash\n(.*?)```", chapter, re.DOTALL)
        run(project, "bash", "-ec", repair)
        run(project, "docker", "compose", "up", "--wait")
        assert ask(f"{address}/api/day", QUESTION) == UNDERSTOOD
        # The words are still there, so that trying again is one click.
        page.get_by_role("button", name="Find day").click()
        expect(page.get_by_role("status")).to_contain_text(f"“{QUESTION['words']}” is ")

        run(project, "docker", "compose", "stop", "dates")
        nobody_understands_a_day()
        all_else_works()
        run(project, "docker", "compose", "up", "--wait")
        assert ask(f"{address}/api/day", QUESTION) == UNDERSTOOD
