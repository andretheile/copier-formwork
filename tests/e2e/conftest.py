"""Installs and starts the wizard as somebody who has only the package."""

from __future__ import annotations

import os
import socket
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path

import httpx2
import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session", autouse=True)
def _compile_dependencies_once(tmp_path_factory: pytest.TempPathFactory) -> None:
    os.environ["CARGO_TARGET_DIR"] = str(tmp_path_factory.mktemp("target"))


@pytest.fixture(scope="session")
def wizard(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    """The address of a running wizard."""
    folder = tmp_path_factory.mktemp("installed")
    build = ["uv", "build", "--quiet", "--wheel", "--out-dir", str(folder)]
    subprocess.run(build, cwd=ROOT, check=True)
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]

    alone = ["uv", "run", "--quiet", "--isolated", "--no-project"]
    package = str(next(folder.glob("*.whl")))
    command = ["copier-formwork", "wizard", "--no-browser", "--port", str(port)]
    with subprocess.Popen([*alone, "--with", package, *command], cwd=folder) as program:
        try:
            address = f"http://127.0.0.1:{port}"
            _wait_until_it_answers(address, program)
            yield address
        finally:
            program.terminate()


def _wait_until_it_answers(address: str, program: subprocess.Popen[bytes]) -> None:
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        assert program.poll() is None, "The wizard ended before it answered."
        try:
            httpx2.get(address)
            return
        except httpx2.TransportError:
            time.sleep(0.1)
    raise AssertionError("The wizard did not answer within a minute.")
