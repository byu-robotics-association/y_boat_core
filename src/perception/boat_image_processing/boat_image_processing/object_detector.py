from rcl_interfaces.msg import ParameterDescriptor
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from ultralytics import YOLO
from vision_msgs.msg import Detection2DArray

from boat_image_processing.model_store import get_model_cache_path, get_model_path

SUPPORTED_FORMATS = ('onnx', 'pt')


class ObjectDetector(Node):
    def load_YOLO_model(self) -> YOLO:
        return YOLO(get_model_path(self.model_tag, self.model_format))

    def __init__(self) -> None:
        super().__init__('object_detector')
        self.get_logger().info('Object Detector started')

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
            f'Model: {self.model_tag} ({self.model_format}) from {self.cache_dir}'
        )

        self.model = self.load_YOLO_model()

    def on_image(self, image: Image) -> None:
        # Send an empty message with the same header received.
        self.detection_publisher.publish(Detection2DArray(header=image.header))


def main(args: list[str] | None = None) -> None:
    rclpy.init(args=args)
    node = ObjectDetector()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
