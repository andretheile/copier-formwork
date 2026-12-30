"""Without the wizard: a coding agent that has only the README starts a project."""

from __future__ import annotations

import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from projects import VARIANTS, run_steps

from copier_formwork.paths import template_root
from copier_formwork.server import generate_project, next_steps

README = (template_root() / "README.md").read_text(encoding="utf-8")
QUESTIONS = yaml.safe_load((template_root() / "copier.yml").read_text(encoding="utf-8"))
ROWS = re.findall(r"^\| `(\w+)` \| (.+) \| (`[\w-]+`.*) \|$", README, re.M)


def test_an_agent_follows_the_readme_and_gets_a_project_that_holds(tmp_path: Path) -> None:
    (line,) = re.findall(r"^ *uvx (copier copy --defaults .*)$", README, re.M)
    here = line.replace("gh:andretheile/copier-formwork", template_root().as_posix())
    command = [sys.executable, "-m", *shlex.split(here), "--vcs-ref", "HEAD"]
    made = subprocess.run(
        command, cwd=tmp_path, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False
    )
    assert made.returncode == 0, made.stderr
    steps = re.findall(r"^  (\w.*)$", made.stderr.split("Formwork is up.")[1], re.M)
    assert steps[-1] == "just check"
    run_steps(tmp_path, "\n".join(steps))

    answers = yaml.safe_load((tmp_path / "trips" / ".copier-answers.yml").read_text("utf-8"))
    asked = dict(re.findall(r"--data (\w+)=(\w+)", line))
    assert asked.items() <= answers.items()


@pytest.mark.parametrize(("name", "answers", "default"), ROWS, ids=[row[0] for row in ROWS])
def test_the_readme_names_the_answers_that_copier_takes(
    name: str, answers: str, default: str
) -> None:
    question = QUESTIONS[name]
    choices = question.get("choices", {}).values()
    taken = {choice["value"] if isinstance(choice, dict) else choice for choice in choices}
    assert set(re.findall(r"`(\w+)`", answers)) == taken
    assert all(word in question["default"] for word in re.findall(r"`([\w-]+)`", default))


def test_the_readme_leaves_out_only_what_it_says() -> None:
    asked = {name for name, question in QUESTIONS.items() if "help" in question and name[0] != "_"}
    left_out = {"package_name", "description", "author_name", "python_version"}
    assert asked - {row[0] for row in ROWS} == left_out


@pytest.mark.parametrize("name", VARIANTS)
def test_the_printed_steps_have_all_that_the_projects_readme_asks_for(
    name: str, tmp_path: Path
) -> None:
    project = generate_project(tmp_path / name, {**VARIANTS[name], "project_name": name})
    readme = (project / "README.md").read_text(encoding="utf-8")
    first = readme.split("```bash\n")[1].split("```")[0].splitlines()
    assert first[-1] == "just check"
    assert first == [step for step in next_steps(project) if step in first]
