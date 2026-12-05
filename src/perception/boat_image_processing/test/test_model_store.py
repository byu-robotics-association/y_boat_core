from pathlib import Path

from boat_image_processing.model_store import (
    get_model_cache_path,
    get_model_path,
)


def test_get_model_path() -> None:
    assert get_model_path('dummy-v0.0.0', 'pt') == Path(
        '/workspace/models/dummy-v0.0.0/dummy.pt'
    )


def test_get_model_cache_path() -> None:
    assert get_model_cache_path() == Path('/workspace/models')
