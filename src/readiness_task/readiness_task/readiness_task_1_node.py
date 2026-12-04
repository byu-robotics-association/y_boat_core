from cv_bridge import CvBridge
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.utilities import try_shutdown
from sensor_msgs.msg import CameraInfo, Image

bridge = CvBridge()


class ReadinessTask1(Node):
    def __init__(self) -> None:
        super().__init__('readiness_task_1')

        self.camera_info = None

        self.camera_info_subscription = self.create_subscription(
            CameraInfo,
            '/camera/camera_info',
            self.on_camera_info,
            qos_profile=qos_profile_sensor_data,
        )

        self.camera_frame_subscription = self.create_subscription(
            Image,
            '/camera/image',
            self.on_frame_recieved,
            qos_profile=qos_profile_sensor_data,
        )

    def on_camera_info(self, msg: CameraInfo) -> None:
        self.camera_info = msg

    def on_frame_recieved(self, msg: Image) -> None:
        cv_image = bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        pass


def main(args: list[str] | None = None) -> None:
    rclpy.init(args=args)
    node = ReadinessTask1()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        try_shutdown()
