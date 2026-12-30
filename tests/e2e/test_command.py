"""Without the wizard: the commands of the README, run by somebody who cannot answer questions."""

from __future__ import annotations

import re
import shlex
import subprocess
import sys
from pathlib import Path

import yaml

from copier_formwork.paths import template_root

README = template_root() / "README.md"


def test_an_agent_makes_a_project_with_the_command_in_the_readme(tmp_path: Path) -> None:
    (line,) = re.findall(r"^uvx (copier copy --defaults .*)$", README.read_text("utf-8"), re.M)
    here = line.replace("gh:andretheile/copier-formwork", str(template_root()))
    command = [sys.executable, "-m", *shlex.split(here), "--vcs-ref", "HEAD"]
    subprocess.run(command, cwd=tmp_path, stdin=subprocess.DEVNULL, check=True)

    project = tmp_path / "trips"
    answers = yaml.safe_load((project / ".copier-answers.yml").read_text("utf-8"))
    asked = dict(re.findall(r"--data (\w+)=(\w+)", line))
    assert asked.items() <= answers.items()
    assert (project / "crates" / "cli" / "tests" / "e2e.rs").is_file()
