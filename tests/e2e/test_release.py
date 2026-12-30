"""A new version in pyproject.toml becomes a release, and with it what projects update to."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
import yaml

from copier_formwork import __version__
from copier_formwork.paths import template_root

# Only GitHub's own program is replaced. It knows the releases in $OUT, and writes
# down what it is asked.
GH = """#!/bin/sh
echo "$@" >> "$ASKED"
[ "$2" != view ] || grep -qx "$3" "$OUT"
"""


@pytest.mark.parametrize("out", [False, True])
def test_a_merge_makes_a_release_only_of_a_new_version(out: bool, tmp_path: Path) -> None:
    workflow = template_root() / ".github" / "workflows" / "release.yml"
    job = yaml.safe_load(workflow.read_text(encoding="utf-8"))["jobs"]["release"]
    gh, asked, releases = tmp_path / "gh", tmp_path / "asked", tmp_path / "releases"
    gh.write_text(GH, encoding="utf-8")
    gh.chmod(0o755)
    releases.write_text(f"v0.0.1\n{f'v{__version__}' if out else ''}\n", encoding="utf-8")
    env = {
        "PATH": f"{tmp_path}:{os.environ['PATH']}",
        "ASKED": str(asked),
        "OUT": str(releases),
        "GITHUB_SHA": "abc123",
    }

    step = ["bash", "-eo", "pipefail", "-c", job["steps"][-1]["run"]]
    subprocess.run(step, cwd=template_root(), env=env, check=True)

    made = [line for line in asked.read_text(encoding="utf-8").splitlines() if "create" in line]
    new = f"release create v{__version__} --target abc123 --generate-notes"
    assert made == ([] if out else [new])
