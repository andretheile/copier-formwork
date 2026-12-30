from pathlib import Path

import pytest
from starlette.testclient import TestClient

from copier_formwork.server import create_app

WIZARD = "http://127.0.0.1:8765"


def _client(base_url: str = WIZARD) -> TestClient:
    return TestClient(create_app(), base_url=base_url)


@pytest.mark.parametrize("base_url", [WIZARD, "http://localhost:8765", "http://[::1]:8765"])
def test_wizard_index(base_url: str) -> None:
    response = _client(base_url).get("/")
    assert response.status_code == 200
    assert "Copier Formwork" in response.text


def test_generate_requires_destination() -> None:
    response = _client().post("/api/generate", json={"project_name": "x", "kind": "package"})
    assert response.status_code == 400
    assert "destination" in response.json()["error"]


def test_generate_refuses_what_is_not_an_object() -> None:
    assert _client().post("/api/generate", json=["x"]).status_code == 400


def test_the_wizards_own_page_generates(tmp_path: Path) -> None:
    payload = {"project_name": "x", "kind": "package", "evals": "off"}
    response = _client().post(
        "/api/generate",
        json={**payload, "destination": str(tmp_path / "x")},
        headers={"Origin": WIZARD},
    )
    assert response.status_code == 200, response.text
    assert (tmp_path / "x" / "pyproject.toml").is_file()


@pytest.mark.parametrize(
    ("base_url", "origin", "status"),
    [
        (WIZARD, "https://elsewhere.example", 403),
        (WIZARD, "http://127.0.0.1:3000", 403),
        (WIZARD, "null", 403),
        # DNS rebinding: the page and the request agree, but the name is not this computer's.
        ("http://elsewhere.example:8765", "http://elsewhere.example:8765", 400),
    ],
)
def test_another_site_cannot_write_to_this_disk(
    base_url: str, origin: str, status: int, tmp_path: Path
) -> None:
    target = tmp_path / "x"
    response = _client(base_url).post(
        "/api/generate",
        # As a form or a no-cors request sends it: a browser asks no permission for text/plain.
        content=f'{{"project_name": "x", "kind": "package", "destination": "{target}"}}',
        headers={"Origin": origin, "Content-Type": "text/plain"},
    )
    assert response.status_code == status
    assert not target.exists()


def test_generate_requires_json_content_type(tmp_path: Path) -> None:
    target = tmp_path / "x"
    response = _client().post(
        "/api/generate",
        content=f'{{"project_name": "x", "kind": "package", "destination": "{target}"}}',
        headers={"Content-Type": "text/plain"},
    )
    assert response.status_code == 415
    assert not target.exists()
