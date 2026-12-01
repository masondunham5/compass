"""Shared test setup."""

import pytest


@pytest.fixture(autouse=True)
def _no_real_garmin_key(monkeypatch):
    """core loads the real .env at import; tests never use that key, and the app's background loop
    (started by `with TestClient(app.app)`) must never sync Garmin for real. Tests that need a key set
    a fake one themselves."""
    monkeypatch.delenv("GARMIN_PERSONAL_API_KEY", raising=False)
