"""A package with a function that has a bug."""


def parse_numbers(text: str) -> list[int]:
    """Parse a comma-separated string of numbers."""
    parts = text.split(",")
    result = []
    for part in parts:
        if part.strip():
            result.append(int(part.strip()))
    return result


def first_number(text: str) -> int | None:
    """Return the first number in a comma-separated string."""
    numbers = parse_numbers(text)
    # BUG: should return numbers[0] if numbers else None
    return numbers[0] if numbers else None
