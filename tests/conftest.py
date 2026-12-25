import pytest

from stunts.studio import game, paths


@pytest.fixture(autouse=True)
def nothing_real_is_touched(monkeypatch, tmp_path):
    """No test reaches the game, the player's folder or the filmed videos."""
    monkeypatch.setattr(game, "MCP_URL", "http://127.0.0.1:9/mcp")
    monkeypatch.setenv("BNG_USER", str(tmp_path / "user"))
    monkeypatch.setattr(paths, "OUT", tmp_path / "out")
