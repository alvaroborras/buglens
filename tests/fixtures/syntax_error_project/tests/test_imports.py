"""Test that triggers a syntax error during import."""

from mypackage.broken import broken_function  # noqa: F401


def test_imports_broken_module():
    """This will fail at collection time due to the syntax error."""
    assert True
