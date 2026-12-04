import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.utilities import try_shutdown
from vision_msgs.msg import Detection3DArray


class ObjectTracking(Node):
    def __init__(self) -> None:
        super().__init__('object_tracking')
        self.create_subscription(
            Detection3DArray,
            'objects/detections',
            self.on_detections_recieved,
            qos_profile=qos_profile_sensor_data,
        )
        return

    def on_detections_recieved(self, det_msg: Detection3DArray) -> None:
        pass


def main(args: list[str] | None) -> None:
    rclpy.init(args=args)
    node = ObjectTracking()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        try_shutdown()
