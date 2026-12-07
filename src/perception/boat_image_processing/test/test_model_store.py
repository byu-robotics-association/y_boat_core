from pathlib import Path

from boat_image_processing.model_store import get_model_cache_path
import pytest


def test_cache_path_defaults_to_container_path(monkeypatch: pytest.MonkeyPatch) -> None:
    """Delete environment variable and confirm default."""
    monkeypatch.delenv('MODELS_CACHE', raising=False)
    assert get_model_cache_path() == Path('/workspace/models')


def test_cache_path_uses_env_var(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Set environment variable and confirm it's used."""
    monkeypatch.setenv('MODELS_CACHE', str(tmp_path))
    assert get_model_cache_path() == tmp_path


def test_cache_path_empty_behavior(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set environment variable to nothing and confirm it falls back to the default."""
    monkeypatch.setenv('MODELS_CACHE', '')
    assert get_model_cache_path() == Path('/workspace/models')
