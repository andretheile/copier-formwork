def closest(name: str, known: list[str]) -> str | None:
    """The known name with the fewest letters changed, added or left out.

    Of equally near ones the first. Case does not count. There is none only if no name is known.
    """
