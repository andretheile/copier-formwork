"""The built page."""

from pathlib import Path

from fastapi import APIRouter, Depends, Response


def page_from(folder: Path) -> APIRouter:
    """The files in the folder, and its `index.html` for an address that only the page knows.

    The API goes first: it answers at each of its own addresses.
    """
    router = APIRouter(dependencies=[Depends(_ask_again)])
    router.frontend("/", directory=folder, fallback="index.html")
    return router


def _ask_again(response: Response) -> None:
    # Browsers ask whether a file changed before they use their copy, or they would keep a page
    # that names old assets.
    response.headers["cache-control"] = "no-cache"
