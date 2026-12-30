"""From the wizard's first page to a project that holds."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from playwright.sync_api import Page, expect


def test_a_person_clicks_through_the_wizard_and_gets_a_project_that_holds(
    page: Page, wizard: str, tmp_path: Path
) -> None:
    project = tmp_path / "first-tool"
    page.goto(wizard)
    go_on = page.locator(".btn.primary")

    go_on.click()
    page.get_by_label("Project name").fill("first-tool")
    page.get_by_label("Destination folder").fill(str(project))
    go_on.click()
    page.get_by_role("button", name="Library").click()
    go_on.click()
    page.get_by_role("button", name="GitHub").click()
    go_on.click()
    page.get_by_label("Evals").select_option("Off")
    go_on.click()
    expect(page.get_by_text("tests/e2e/")).to_be_visible()
    go_on.click()
    page.get_by_role("button", name="Generate project").click()
    expect(page.get_by_text(f"Created {project}")).to_be_visible()

    env = {key: value for key, value in os.environ.items() if key != "VIRTUAL_ENV"}
    for command in (["uv", "sync", "--extra", "dev"], ["just", "check"]):
        done = subprocess.run(
            command, cwd=project, env=env, check=False, capture_output=True, text=True
        )
        assert done.returncode == 0, done.stdout + done.stderr
