import pytest


@pytest.fixture(autouse=True)
def test_key(monkeypatch):
    """A throwaway key for the made-up test data."""
    monkeypatch.setenv("DUMROO_KEY", "test-only-key-" * 3)
