"""From the wizard's page to a project that holds."""

from __future__ import annotations

import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from playwright.sync_api import Browser, Page, expect
from projects import docker_runs, run, run_steps

from copier_formwork.paths import template_root


@pytest.mark.parametrize(
    ("language", "kind"),
    [("Rust", "Service"), ("Rust", "Command"), ("Python", "Service"), ("Python", "AI agent")],
)
def test_a_person_answers_the_wizard_and_gets_a_project_that_holds(
    language: str, kind: str, page: Page, wizard: str, tmp_path: Path
) -> None:
    (tmp_path / "used").mkdir()
    (tmp_path / "used" / "notes.txt").touch()
    page.goto(wizard)
    choose = lambda name: page.get_by_role("radio", name=name, exact=True).check()  # noqa: E731

    page.get_by_label("Name").fill("first-tool")
    expect(page.get_by_label("Folder")).to_have_value("~/projects/first-tool")
    page.get_by_label("Folder").fill(str(tmp_path / "used"))
    page.get_by_label("Description").fill("Tracks shared expenses.")
    page.get_by_label("Author").fill("Ada Lovelace")
    # Rust is chosen from the start, and an answer that only one language has goes with it.
    expect(page.get_by_role("radio", name="Rust", exact=True)).to_be_checked()
    expect(page.get_by_role("radio", name="SQLite")).to_be_checked()
    if language == "Python":
        choose("Command")
        choose("Python")
        expect(page.get_by_role("radio", name="Service")).to_be_checked()
        expect(page.get_by_role("radio", name="SQLite")).to_be_checked()
        expect(page.get_by_role("radio", name="No evals")).to_be_checked()
        choose("AI agent")
        expect(page.get_by_role("radio", name="With evals")).to_be_checked()
        choose("Rust and C++")
        language_of_all = page.get_by_role("radiogroup", name="Language")
        language_of_all.get_by_role("radio", name="Rust").check()
        expect(page.get_by_role("radio", name="None")).to_be_checked()
        choose("Python")
        choose("Rust and C++")
        choose("AI agent")
        choose("No evals")
    choose(kind)
    if (language, kind) == ("Rust", "Service"):
        choose("C++")
        choose("In Python")
    choose("GitHub")
    branch = "main" if kind == "Service" else "dev"
    choose("main" if kind == "Service" else "dev, then main")
    page.get_by_role("button", name="Create project").click()
    expect(page.get_by_role("alert")).to_contain_text("not empty")

    target = tmp_path / "my first tool"
    page.get_by_label("Folder").fill(str(target))
    page.get_by_role("button", name="Create project").click()
    expect(page.get_by_role("heading", name="Project created")).to_be_visible()

    assert "Tracks shared expenses." in (target / "README.md").read_text(encoding="utf-8")
    assert "Ada Lovelace" in (target / "NOTICE").read_text(encoding="utf-8")
    crates = {crate.name for crate in target.glob("crates/*/")}
    assert ({"area", "dates"} <= crates) == ((language, kind) == ("Rust", "Service"))
    steps = page.locator("pre").inner_text()
    if (language, kind) == ("Python", "Service") and not docker_runs():
        steps = steps.replace("just check", "just lint test")
    run_steps(tmp_path, steps)
    assert run(target, "git", "branch", "--show-current").strip() == branch
    run(target, "git", "rev-parse", "main")


def test_the_wizard_explains_each_answer_that_copier_takes(page: Page, wizard: str) -> None:
    page.goto(wizard)
    offered: dict[str, set[str]] = {}
    for language in ("Rust", "Python"):
        page.get_by_role("radio", name=language, exact=True).check()
        for question in page.get_by_role("radiogroup").all():
            answers = question.get_by_role("radio").all()
            if language == "Rust":
                question.hover()
            else:
                question.locator(":checked").focus()
            labels = question.locator("label:visible").all_inner_texts()
            assert page.locator("dt:visible").all_inner_texts() == labels
            name = str(answers[0].get_attribute("name"))
            offered.setdefault(name, set()).update(str(a.get_attribute("value")) for a in answers)

    questions = yaml.safe_load((template_root() / "copier.yml").read_text(encoding="utf-8"))
    taken = {
        name: {c["value"] if isinstance(c, dict) else c for c in question["choices"].values()}
        for name, question in questions.items()
        if name[0] != "_" and isinstance(question.get("choices"), dict)
    }
    assert offered == taken


@pytest.mark.parametrize("language", ["Rust", "Python"])
@pytest.mark.parametrize(("width", "height"), [(1440, 800), (375, 667)])
def test_nothing_is_cut_off_and_nothing_moves(
    width: int, height: int, language: str, page: Page, wizard: str
) -> None:
    page.set_viewport_size({"width": width, "height": height})
    page.goto(wizard)
    page.get_by_role("radio", name=language, exact=True).check()
    create = page.get_by_role("button", name="Create project")
    place = create.bounding_box()
    page.get_by_label("Name").focus()
    assert create.bounding_box() == place
    page.get_by_role("radio", name="Service").focus()
    for explained in page.locator("dt:visible").all():
        explained.click(trial=True)  # Nothing lies on top of it.
    assert page.evaluate("document.documentElement.scrollWidth") == width
    if width == 1440:
        expect(create).to_be_in_viewport(ratio=1)


def test_a_finger_finds_each_answer(browser: Browser, wizard: str) -> None:
    with browser.new_context(
        viewport={"width": 375, "height": 667}, has_touch=True, is_mobile=True
    ) as phone:
        page = phone.new_page()
        page.goto(wizard)
        for answer in page.locator(".choices label:visible").all():
            box = answer.bounding_box()
            assert box and box["height"] >= 43.9
            # The words stand in the middle of it.
            words = answer.evaluate("""(answer) => {
                const range = document.createRange();
                range.selectNodeContents(answer);
                const { top, height } = [...range.getClientRects()].at(-1);
                return top + height / 2;
            }""")
            assert abs(words - (box["y"] + box["height"] / 2)) < 1.5


def test_the_downloaded_answers_make_the_same_project(
    page: Page, wizard: str, tmp_path: Path
) -> None:
    page.goto(wizard)
    page.get_by_label("Description").fill('Says "hi" to C:\\new people')
    page.get_by_label("Author").fill('Ada "Countess" Lovelace')
    page.get_by_role("radio", name="Python", exact=True).check()
    page.get_by_role("radio", name="No evals").check()
    with page.expect_download() as download:
        page.get_by_role("button", name="Download answers").click()
    file = tmp_path / download.value.suggested_filename
    download.value.save_as(file)

    text = file.read_text(encoding="utf-8")
    line = re.findall(r"^# uvx (copier copy .*)$", text, re.M)[0]
    here = line.replace("gh:andretheile/copier-formwork", template_root().as_posix())
    command = shlex.split(here.replace("<folder>", "project"))
    subprocess.run(
        [sys.executable, "-m", *command, "--vcs-ref", "HEAD"],
        cwd=tmp_path,
        stdin=subprocess.DEVNULL,
        check=True,
    )
    made = yaml.safe_load((tmp_path / "project" / ".copier-answers.yml").read_text("utf-8"))
    assert yaml.safe_load(text).items() <= made.items()
