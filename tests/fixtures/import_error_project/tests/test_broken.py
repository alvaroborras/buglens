"""Test that triggers an import error."""

from mypackage.nonexistent import doesnt_exist  # noqa: F401


def test_imports_broken_module():
    """This will fail at collection time due to the import error."""
    assert True
