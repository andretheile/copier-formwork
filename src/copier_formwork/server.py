from __future__ import annotations

import json
import re
import shutil
import tempfile
import webbrowser
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import yaml
from copier import run_copy
from jinja2 import Template
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route

from copier_formwork.paths import REPOSITORY, template_commit, template_root

LOOPBACK = ("127.0.0.1", "localhost", "::1")


def question_keys() -> list[str]:
    """The questions of copier.yml.

    A key with an underscore is a setting, and a question that is never asked is a constant.
    """
    config = yaml.safe_load((template_root() / "copier.yml").read_text(encoding="utf-8"))
    return [
        key
        for key, question in config.items()
        if not key.startswith("_") and question.get("when") is not False
    ]


def _wizard_html() -> Path:
    return Path(__file__).resolve().parent / "static" / "wizard.html"


def copier_answers(payload: dict[str, Any]) -> dict[str, Any]:
    """The payload's answers. What is missing or empty gets its default from copier.yml."""
    data = {key: payload[key] for key in question_keys() if payload.get(key) not in (None, "")}
    if "kind" in data and data["kind"] != "service":
        data["frontend"] = "none"
        data["database"] = "none"
        data["worker"] = "none"
    if data.get("language") == "rust":
        data["evals"] = "off"
    else:
        data.pop("worker", None)
    return data


@contextmanager
def staged_template() -> Generator[Path]:
    """Copy copier.yml + template/ to a non-git dir so Copier uses the working tree."""
    root = template_root()
    with tempfile.TemporaryDirectory(prefix="copier-formwork-") as tmp:
        staging = Path(tmp) / "src"
        staging.mkdir()
        shutil.copy2(root / "copier.yml", staging / "copier.yml")
        shutil.copytree(root / "template", staging / "template")
        yield staging


def _record_source(project: Path, commit: str | None) -> None:
    """Point the answers file at the public repository instead of the staging folder.

    `copier update` reads both lines. Without a commit there is nothing to update from, so then
    neither line stays.
    """
    path = project / ".copier-answers.yml"
    source = f'_commit: "{commit}"\n_src_path: {REPOSITORY}\n' if commit else ""
    text = path.read_text(encoding="utf-8")
    path.write_text(re.sub(r"^_src_path: .*\n", source, text, flags=re.M), encoding="utf-8")


def generate_project(destination: Path, payload: dict[str, Any]) -> Path:
    dest = destination.expanduser().resolve()
    if dest.exists() and dest.is_dir() and any(dest.iterdir()):
        raise ValueError(f"This folder is not empty: {dest}")
    if dest.exists() and dest.is_file():
        raise ValueError(f"This is a file, not a folder: {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with staged_template() as src:
        run_copy(
            str(src),
            str(dest),
            data=copier_answers(payload),
            defaults=True,
            quiet=True,
        )
    _record_source(dest, template_commit())
    return dest


def next_steps(project: Path) -> list[str]:
    """The commands that Copier prints when it has made this project."""
    config = yaml.safe_load((template_root() / "copier.yml").read_text(encoding="utf-8"))
    answers = yaml.safe_load((project / ".copier-answers.yml").read_text(encoding="utf-8"))
    message = Template(config["_message_after_copy"])
    printed = message.render(answers, _copier_conf={"dst_path": project})
    return re.findall(r"^  (\S.*)$", printed, flags=re.M)


async def index(_request: Request) -> FileResponse:
    return FileResponse(_wizard_html(), media_type="text/html")


async def generate(request: Request) -> Response:
    # A page of another site can send a request here, and this one writes to the disk. The browser
    # names the page's origin; the Host header was checked before (create_app).
    origin = request.headers.get("origin")
    if origin is not None and origin != f"http://{request.headers['host']}":
        return JSONResponse({"error": "Only the wizard's own page may generate"}, status_code=403)
    media_type = (request.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        return JSONResponse({"error": "Content-Type must be application/json"}, status_code=415)
    try:
        payload = await request.json()
    except json.JSONDecodeError:
        return JSONResponse({"error": "Invalid JSON"}, status_code=400)
    if not isinstance(payload, dict):
        return JSONResponse({"error": "Expected a JSON object"}, status_code=400)
    raw_dest = payload.get("destination")
    if not raw_dest:
        return JSONResponse({"error": "destination is required"}, status_code=400)
    try:
        path = generate_project(Path(str(raw_dest)), payload)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except Exception as exc:  # noqa: BLE001 — surface Copier errors to the wizard
        return JSONResponse({"error": str(exc)}, status_code=500)
    return JSONResponse({"steps": next_steps(path), "updatable": template_commit() is not None})


def create_app() -> Starlette:
    return Starlette(
        routes=[
            Route("/", index),
            Route("/api/generate", generate, methods=["POST"]),
        ],
        # A name that somebody else's DNS points at 127.0.0.1 is not this wizard.
        middleware=[Middleware(TrustedHostMiddleware, allowed_hosts=[*LOOPBACK, "[::1]"])],
    )


def serve_wizard(*, host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True) -> None:
    import uvicorn

    if host not in LOOPBACK:
        raise ValueError("Wizard binds locally only (127.0.0.1 / localhost / ::1)")
    url = (
        f"http://127.0.0.1:{port}/"
        if host in {"127.0.0.1", "localhost"}
        else f"http://[{host}]:{port}/"
    )
    if open_browser:
        webbrowser.open(url)
    uvicorn.run(create_app(), host=host, port=port, log_level="info")
