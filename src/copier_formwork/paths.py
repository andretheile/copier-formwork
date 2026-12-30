"""Where the template is on this computer, and where a project finds it again for an update."""

from __future__ import annotations

import json
import subprocess
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path

REPOSITORY = "https://github.com/andretheile/copier-formwork.git"


def template_root() -> Path:
    """Directory that contains copier.yml (repo root in dev, package data in a wheel)."""
    pkg = Path(__file__).resolve().parent
    if (pkg / "copier.yml").is_file():
        return pkg
    repo = pkg.parents[1]
    if (repo / "copier.yml").is_file():
        return repo
    raise RuntimeError("copier.yml not found; reinstall copier-formwork with template data")


def template_commit() -> str | None:
    """The commit of REPOSITORY this template is from, or None when nothing records it.

    A checkout answers with its HEAD, an install from git with the commit that was installed.
    """
    root = template_root()
    if (root / ".git").exists():
        head = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
        )
        return head.stdout.strip() if head.returncode == 0 else None
    try:
        origin = json.loads(distribution("copier-formwork").read_text("direct_url.json") or "{}")
    except PackageNotFoundError:
        return None
    return origin.get("vcs_info", {}).get("commit_id")
