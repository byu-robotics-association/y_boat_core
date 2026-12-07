from pathlib import Path
import sys
from typing import Any

from boat_image_processing.model_store import (
    find_model_file,
    get_model_cache_path,
    load_manifest,
    ModelNotCachedError,
)
from cv_bridge import CvBridge
from rcl_interfaces.msg import FloatingPointRange, ParameterDescriptor
import rclpy
from rclpy.logging import get_logger
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from std_msgs.msg import Header
from ultralytics import YOLO
from ultralytics.engine.results import Results
from vision_msgs.msg import Detection2D, Detection2DArray, ObjectHypothesisWithPose

SUPPORTED_FORMATS = ['pt']


def results_to_detections(
    result: Results, header: Header, class_names: list[str]
) -> Detection2DArray:
    detections = Detection2DArray(header=header)
    boxes = result.boxes
    if boxes is None:
        return detections

    detection_list: list[Detection2D] = []
    for (cx, cy, w, h), score, cls in zip(
        boxes.xywh.tolist(), boxes.conf.tolist(), boxes.cls.tolist()
    ):
        detection = Detection2D(header=header)
        detection.bbox.center.position.x = float(cx)
        detection.bbox.center.position.y = float(cy)
        detection.bbox.size_x = float(w)
        detection.bbox.size_y = float(h)

        hypothesis = ObjectHypothesisWithPose()
        hypothesis.hypothesis.class_id = class_names[int(cls)]
        hypothesis.hypothesis.score = float(score)
        detection.results = [hypothesis]

        detection_list.append(detection)

    detections.detections = detection_list
    return detections


class ObjectDetector(Node):
    def load_YOLO_model(self) -> None:
        release_dir = Path(self.cache_dir) / self.model_tag
        manifest = load_manifest(release_dir)
        model_path = find_model_file(release_dir, manifest, self.model_format)
        self.imgsz = tuple(manifest['imgsz'])
        self.class_names = manifest['classes']
        self.model = YOLO(model_path)

        # Confirm the classes match from the model and the manifest
        if list(self.model.names.values()) != self.class_names:
            raise ValueError(
                f'Model classes {self.model.names} '
                f'do not match manifest {self.class_names}'
            )

    def __init__(self, **kwargs: Any) -> None:
        # Things like parameter_overrides can get passed to super() - needed for tests
        super().__init__('object_detector', **kwargs)

        # Reads parameters from config yaml
        read_only = ParameterDescriptor(read_only=True)
        self.declare_parameter('model_tag', '', read_only)
        self.declare_parameter('model_format', '', read_only)
        self.declare_parameter('cache_dir', str(get_model_cache_path()), read_only)

        self.model_tag = (
            self.get_parameter('model_tag').get_parameter_value().string_value
        )
        self.model_format = (
            self.get_parameter('model_format').get_parameter_value().string_value
        )
        self.cache_dir = (
            self.get_parameter('cache_dir').get_parameter_value().string_value
        )
        conf_descriptor = ParameterDescriptor(
            read_only=True,
            floating_point_range=[
                FloatingPointRange(from_value=0.0, to_value=1.0, step=0.0)
            ],
        )
        self.declare_parameter('model_confidence_threshold', 0.25, conf_descriptor)
        self.model_confidence_threshold = (
            self.get_parameter('model_confidence_threshold')
            .get_parameter_value()
            .double_value
        )

        # Parameters must be declared in config yaml
        if not self.model_tag:
            raise ValueError(
                'model_tag is not set; launch with config/object_detector.yaml'
            )
        if self.model_format not in SUPPORTED_FORMATS:
            raise ValueError(
                f'model_format must be one of {SUPPORTED_FORMATS},'
                f' got {self.model_format!r}'
            )

        self.get_logger().info(
            f'YOLO Model: {self.model_tag} ({self.model_format}) from {self.cache_dir}'
        )

        self.load_YOLO_model()
        self.bridge = CvBridge()

        # Initialize subscribers and publishers
        self.image_subscription = self.create_subscription(
            Image,
            'camera/image_rect',
            self.on_image,
            # Standard default for image frames.
            qos_profile_sensor_data,  # `BEST_EFFORT`, `KEEP_LAST`, `depth=5`
        )

        self.detection_publisher = self.create_publisher(
            Detection2DArray,
            'camera/detections',
            # Default is `RELIABLE`, which is probably what object_association will want
            10,  # `RELIABLE`, `KEEP_LAST`, `depth=10`
        )

        self.get_logger().info('Object Detector started')

    def on_image(self, image: Image) -> None:
        cv_image = self.bridge.imgmsg_to_cv2(image, desired_encoding='bgr8')

        # Run the YOLO model
        results = self.model.predict(
            cv_image,
            imgsz=self.imgsz,
            conf=self.model_confidence_threshold,
            verbose=False,
        )
        result = next(iter(results))
        if not isinstance(result, Results):
            self.get_logger().error(
                f'Unexpected YOLO output type: {type(result).__name__}'
            )
            return

        self.detection_publisher.publish(
            results_to_detections(result, image.header, self.class_names)
        )


def main(args: list[str] | None = None) -> None:
    rclpy.init(args=args)
    try:
        node = ObjectDetector()
    except (ModelNotCachedError, ValueError) as error:
        get_logger('object_detector').fatal(str(error))
        rclpy.shutdown()
        sys.exit(1)

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
