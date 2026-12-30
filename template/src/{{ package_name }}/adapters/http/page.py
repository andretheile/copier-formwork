"""The built page."""

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, Response


def page_from(folder: Path) -> APIRouter:
    """The files in the folder, and its `index.html` for an address that only the page knows.

    What is missing in the API or in `assets/` is missing: a page from before an update must not
    get HTML where it asks for a script. The API goes first, at each of its own addresses.
    """
    router = APIRouter(dependencies=[Depends(_not_the_api), Depends(_ask_again)])
    router.frontend("/", directory=folder, fallback="index.html")
    router.frontend("/assets", directory=folder / "assets", fallback=None)
    return router


def _not_the_api(request: Request) -> None:
    if f"{request.url.path}/".startswith("/api/"):
        raise HTTPException(status_code=404)


def _ask_again(response: Response) -> None:
    # Browsers ask whether a file changed before they use their copy, or they would keep a page
    # that names old assets.
    response.headers["cache-control"] = "no-cache"
