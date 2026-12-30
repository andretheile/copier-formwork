"""From the wizard's first page to a project that holds."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect


@pytest.mark.parametrize(
    ("language", "kind", "first"),
    [("Rust", "Command", ["just", "fmt"]), ("Python", "Agent", ["uv", "sync", "--extra", "dev"])],
)
def test_a_person_clicks_through_the_wizard_and_gets_a_project_that_holds(
    language: str, kind: str, first: list[str], page: Page, wizard: str, tmp_path: Path
) -> None:
    project = tmp_path / "first-tool"
    page.goto(wizard)
    go_on = page.locator(".btn.primary")

    go_on.click()
    page.get_by_label("Project name").fill("first-tool")
    page.get_by_label("Destination folder").fill(str(project))
    go_on.click()
    # Rust is chosen from the start, and an answer that only one language has goes with it.
    expect(page.get_by_role("button", name=re.compile("^Rust"))).to_have_attribute(
        "aria-pressed", "true"
    )
    if language == "Python":
        page.get_by_role("button", name="Command").click()
        page.get_by_role("button", name=re.compile("^Python")).click()
        service = page.get_by_role("button", name="Service")
        expect(service).to_have_attribute("aria-pressed", "true")
    page.get_by_role("button", name=re.compile(f"^{kind}")).click()
    go_on.click()
    page.get_by_role("button", name="GitHub").click()
    go_on.click()
    if language == "Python":
        page.get_by_label("Parts in other languages").select_option("Rust and C++")
        page.get_by_label("Evals").select_option("Off")
    go_on.click()
    expect(page.get_by_text("e2e")).to_be_visible()
    go_on.click()
    page.get_by_role("button", name="Generate project").click()
    expect(page.get_by_text(f"Created {project}")).to_be_visible()

    env = {key: value for key, value in os.environ.items() if key != "VIRTUAL_ENV"}
    for command in (first, ["just", "check"]):
        done = subprocess.run(
            command, cwd=project, env=env, check=False, capture_output=True, text=True
        )
        assert done.returncode == 0, done.stdout + done.stderr
