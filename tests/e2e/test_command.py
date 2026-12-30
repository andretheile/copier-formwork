"""Without the wizard: a coding agent that has only the README starts a project."""

from __future__ import annotations

import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from copier_formwork.paths import template_root

README = (template_root() / "README.md").read_text(encoding="utf-8")
QUESTIONS = yaml.safe_load((template_root() / "copier.yml").read_text(encoding="utf-8"))
ROWS = re.findall(r"^\| `(\w+)` \| (.+) \| `([\w-]+)` \|$", README, re.M)


def test_an_agent_follows_the_readme_and_gets_a_project_that_holds(tmp_path: Path) -> None:
    (line,) = re.findall(r"^ *uvx (copier copy --defaults .*)$", README, re.M)
    here = line.replace("gh:andretheile/copier-formwork", str(template_root()))
    command = [sys.executable, "-m", *shlex.split(here), "--vcs-ref", "HEAD"]
    env = {key: value for key, value in os.environ.items() if key != "VIRTUAL_ENV"}
    env |= {f"GIT_{who}_NAME": "Test" for who in ("AUTHOR", "COMMITTER")}
    env |= {f"GIT_{who}_EMAIL": "test@example.com" for who in ("AUTHOR", "COMMITTER")}

    def run(*command: str) -> str:
        done = subprocess.run(
            command,
            cwd=tmp_path,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )
        assert done.returncode == 0, done.stdout
        return done.stdout

    printed = run(*command)
    steps = re.findall(r"^  (\w.*)$", printed.split("Next:")[1], re.M)
    assert steps[0].startswith("cd ") and steps[-1] == "just check"
    run("sh", "-ec", "\n".join(steps))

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
    assert default in question["default"]


def test_the_readme_leaves_out_only_what_it_says() -> None:
    asked = {name for name, question in QUESTIONS.items() if "help" in question and name[0] != "_"}
    left_out = {"package_name", "description", "author_name", "python_version"}
    assert asked - {row[0] for row in ROWS} == left_out
