"""The worker over HTTP. Only the crate `dates` calls it."""

from datetime import date

from fastapi import FastAPI
from pydantic import BaseModel

from dates import meant

app = FastAPI()


class Question(BaseModel):
    """What somebody said, and which day it is where they are."""

    words: str
    today: date


@app.get("/health")
def health() -> dict[str, str]:
    """Whether the process answers at all."""
    return {"status": "ok"}


@app.post("/meant")
def answer(question: Question) -> dict[str, date | None]:
    """The day that they meant, or null."""
    return {"day": meant(question.words, question.today)}
