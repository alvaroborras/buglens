"""Tests for the parser module — one passes, one fails."""

from mypackage import parse_numbers, first_number


def test_parse_numbers():
    """This test should pass."""
    result = parse_numbers("1, 2, 3")
    assert result == [1, 2, 3]


def test_first_number_empty_input():
    """This test should fail — first_number returns None for empty input."""
    result = first_number("")
    assert result == []
