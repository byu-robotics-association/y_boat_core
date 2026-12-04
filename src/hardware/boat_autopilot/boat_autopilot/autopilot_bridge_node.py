import rclpy
from rclpy.node import Node
from rclpy.utilities import try_shutdown


class AutopilotBridge(Node):
    def __init__(self) -> None:
        super().__init__('autopilot_bridge')


def main(args: list[str] | None = None) -> None:
    rclpy.init(args=args)
    node = AutopilotBridge()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        try_shutdown()
