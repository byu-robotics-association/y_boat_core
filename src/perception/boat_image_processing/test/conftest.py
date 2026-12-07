import json
from pathlib import Path
from typing import Any, Iterator

import numpy as np
from numpy.typing import NDArray
import pytest
import rclpy
from rclpy.parameter import Parameter
import torch
from ultralytics.engine.results import Results

TEST_TAG = 'test-v0.0.0'
TEST_CLASSES = ['red_buoy', 'green_buoy']


class FakeYOLO:
    detections: list[list[float]] = [[100, 50, 140, 130, 0.9, 0]]

    def __init__(self, model_path: Path) -> None:
        self.model_path = model_path
        self.names = dict(enumerate(TEST_CLASSES))

    def predict(self, source: NDArray[np.uint8], **kwargs: Any) -> list[Results]:
        boxes = torch.tensor(self.detections, dtype=torch.float32).reshape(-1, 6)
        return [Results(orig_img=source, path='', names=self.names, boxes=boxes)]


@pytest.fixture
def ros_context() -> Iterator[None]:
    rclpy.init()
    try:
        yield
    finally:
        rclpy.shutdown()


@pytest.fixture
def fake_model(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> list[Parameter]:
    """Create a fake YOLO model from a tmp directory."""
    release_dir = tmp_path / TEST_TAG
    release_dir.mkdir()
    (release_dir / 'fake.pt').touch()
    manifest = {
        'schema_version': 1,
        'name': 'fake',
        'version': '0.0.0',
        'classes': TEST_CLASSES,
        'imgsz': [640, 640],
        'files': [{'filename': 'fake.pt', 'sha256': '0' * 64}],
    }
    (release_dir / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')

    monkeypatch.setattr('boat_image_processing.object_detector.YOLO', FakeYOLO)
    return [
        Parameter('model_tag', value=TEST_TAG),
        Parameter('model_format', value='pt'),
        Parameter('cache_dir', value=str(tmp_path)),
    ]


@pytest.fixture
def no_detections(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(FakeYOLO, 'detections', [])
