from boat_image_processing.object_detector import results_to_detections
import numpy as np
import pytest
from std_msgs.msg import Header
import torch
from ultralytics.engine.results import Results

CLASS_NAMES = ['red_buoy', 'green_buoy']


def make_result(rows: list[list[float]]) -> Results:
    """
    Create results.

    Each result is in the format of [x1, y1, x2, y2, confidence, class]
    """
    return Results(
        orig_img=np.zeros((480, 640, 3), dtype=np.uint8),
        path='',
        names=dict(enumerate(CLASS_NAMES)),
        boxes=torch.tensor(rows, dtype=torch.float32).reshape(-1, 6),
    )


def make_header() -> Header:
    header = Header(frame_id='camera')
    header.stamp.sec = 12
    header.stamp.nanosec = 345
    return header


def test_corners_become_center_and_size() -> None:
    msg = results_to_detections(
        make_result([[100, 50, 140, 130, 0.9, 1]]), make_header(), CLASS_NAMES
    )
    bbox = msg.detections[0].bbox
    assert (bbox.center.position.x, bbox.center.position.y) == (120.0, 90.0)
    assert (bbox.size_x, bbox.size_y) == (40.0, 80.0)


def test_class_name_and_score() -> None:
    msg = results_to_detections(
        make_result([[0, 0, 10, 10, 0.9, 1]]), make_header(), CLASS_NAMES
    )
    hypothesis = msg.detections[0].results[0].hypothesis
    assert hypothesis.class_id == 'green_buoy'
    assert hypothesis.score == pytest.approx(0.9)


def test_headers_copied_from_image() -> None:
    header = make_header()
    msg = results_to_detections(
        make_result([[0, 0, 10, 10, 0.5, 0]]), header, CLASS_NAMES
    )
    assert msg.header == header
    assert msg.detections[0].header == header


def test_no_boxes_gives_empty_array() -> None:
    msg = results_to_detections(make_result([]), make_header(), CLASS_NAMES)
    assert msg.header == make_header()
    assert len(msg.detections) == 0
