from pathlib import Path

from boat_image_processing.model_store import (
    get_model_cache_path,
    get_model_path,
)


def test_get_model_path() -> None:
    assert get_model_path('bouy.pt') == Path('/workspace/models/bouy.pt')


def test_get_model_cache_path() -> None:
    assert get_model_cache_path() == Path('/workspace/models')
