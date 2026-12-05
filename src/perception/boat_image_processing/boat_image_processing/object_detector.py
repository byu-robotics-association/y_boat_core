import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from ultralytics import YOLO
from vision_msgs.msg import Detection2DArray

from boat_image_processing.model_store import get_model_path


class ObjectDetector(Node):
    def load_YOLO_model(self) -> YOLO:
        return YOLO(get_model_path('dummy', 'v0.0.0', 'onnx'))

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

        self.declare_parameter('model_tag')
        self.declare_parameter('model_format')
        self.declare_parameter('cache_dir')

        self.model_tag = self.get_parameter('model_tag').value
        self.model_format = self.get_parameter('model_format').value
        self.cache_dir = self.get_parameter('cache_dir').value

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
