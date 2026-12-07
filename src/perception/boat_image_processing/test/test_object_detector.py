import time
from typing import Callable, Iterator

from boat_image_processing.object_detector import ObjectDetector
from cv_bridge import CvBridge
import numpy as np
import pytest
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from vision_msgs.msg import Detection2DArray

TIMEOUT_SEC = 5.0


def make_image(sec: int = 1) -> Image:
    """
    Generate an empty image.

    In tests, the detections come from the fake YOLO model
    """
    image = CvBridge().cv2_to_imgmsg(
        np.zeros((480, 640, 3), dtype=np.uint8), encoding='bgr8'
    )
    image.header.frame_id = 'camera'
    image.header.stamp.sec = sec
    return image


def send_frame_and_wait(
    executor: SingleThreadedExecutor, helper_node: Node
) -> tuple[Image, Detection2DArray | None]:
    """Send frame until detection sent back to helper_node."""
    received: list[Detection2DArray] = []
    helper_node.create_subscription(
        Detection2DArray, 'camera/detections', received.append, 10
    )
    image_pub = helper_node.create_publisher(
        Image, 'camera/image_rect', qos_profile_sensor_data
    )
    image = make_image()

    def publish_and_check() -> bool:
        image_pub.publish(image)
        return bool(received)

    spin_until(executor, publish_and_check)
    return image, received[0] if received else None


# The executor that's handling both nodes, and the helper node separately.
Harness = tuple[SingleThreadedExecutor, Node]


@pytest.fixture
def harness(ros_context: None, fake_model: list[Parameter]) -> Iterator[Harness]:
    executor = SingleThreadedExecutor()

    detector = ObjectDetector(parameter_overrides=fake_model)
    executor.add_node(detector)

    helper_node = Node('object_detector_test_helper')
    executor.add_node(helper_node)

    try:
        yield executor, helper_node
    finally:
        executor.shutdown()
        detector.destroy_node()
        helper_node.destroy_node()


def spin_until(
    executor: SingleThreadedExecutor,
    condition: Callable[[], bool],
    timeout_sec: float = TIMEOUT_SEC,
) -> bool:
    """Spin the executor until `condition()` is true or the timeout expires."""
    end = time.monotonic() + timeout_sec
    while time.monotonic() < end:
        if condition():
            return True
        executor.spin_once(timeout_sec=0.05)
    return condition()


def test_detector_subscribes_to_images(harness: Harness) -> None:
    executor, helper_node = harness
    image_pub = helper_node.create_publisher(
        Image, 'camera/image_rect', qos_profile_sensor_data
    )

    # Run the nodes and make sure there's at least one subscriber
    assert spin_until(executor, lambda: image_pub.get_subscription_count() > 0), (
        'ObjectDetector never subscribed to camera/image_rect'
    )


def test_detector_advertises_detections(harness: Harness) -> None:
    executor, helper_node = harness
    received: list[Detection2DArray] = []
    helper_node.create_subscription(
        Detection2DArray, 'camera/detections', received.append, 10
    )

    # Runs the node and makes sure there's at least one publisher
    assert spin_until(
        executor, lambda: helper_node.count_publishers('camera/detections') > 0
    ), 'ObjectDetector never published camera/detections'


def test_image_produces_detection(harness: Harness) -> None:
    executor, helper_node = harness
    image, msg = send_frame_and_wait(executor, helper_node)

    assert msg is not None, 'No detections received for a published image'
    assert msg.header == image.header
    assert msg.detections[0].results[0].hypothesis.class_id == 'red_buoy'


def test_empty_frame_publishes_empty_array(
    harness: Harness, no_detections: None
) -> None:
    executor, helper_node = harness
    image, msg = send_frame_and_wait(executor, helper_node)

    assert msg is not None, 'Node should still publish when nothing is detected'
    assert msg.header == image.header
    assert len(msg.detections) == 0


def test_missing_tag_rejected(ros_context: None, fake_model: list[Parameter]) -> None:
    overrides = [p for p in fake_model if p.name != 'model_tag']
    with pytest.raises(ValueError):
        ObjectDetector(parameter_overrides=overrides)
