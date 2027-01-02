import pytest


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    """Tests must never read or write the real ~/.icm."""
    monkeypatch.setenv("ICM_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("ICM_LANGUAGE", "en")
