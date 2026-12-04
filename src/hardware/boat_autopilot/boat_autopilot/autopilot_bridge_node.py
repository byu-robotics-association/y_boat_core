from geometry_msgs.msg import Twist, TwistStamped
import rclpy
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from rclpy.utilities import try_shutdown


class AutopilotBridge(Node):
    def __init__(self) -> None:
        super().__init__('autopilot_bridge')

        self.cmd_vel_timeout = 0.5

        self.last_cmd_time: Time | None = None

        setpoint_qos = QoSProfile(
            depth=1,
            reliability=ReliabilityPolicy.RELIABLE,
            history=HistoryPolicy.KEEP_LAST,
        )
        self.setpoint_publisher = self.create_publisher(
            TwistStamped, '/mavros/setpoint_velocity/cmd_vel', setpoint_qos
        )

        cmd_vel_qos = QoSProfile(
            depth=1,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.cmd_vel_subscriber = self.create_subscription(
            Twist, '/cmd_vel', self.on_cmd_vel, cmd_vel_qos
        )

        self.timeout_check_timer = self.create_timer(
            0.1, self.timeout_check_watchdog
        )  # run the timeout check at 10hz

    def send_velocity(self, twist: Twist) -> None:
        msg = TwistStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'base_link'
        msg.twist = twist
        self.setpoint_publisher.publish(msg)

    def on_cmd_vel(self, msg: Twist) -> None:
        self.last_cmd_time = self.get_clock().now()
        self.send_velocity(msg)

    def timeout_check_watchdog(self) -> None:
        if self.last_cmd_time is None:
            # Only start the check once a command has been recieved
            return
        elapsed = (self.get_clock().now() - self.last_cmd_time).nanoseconds / 1e9

        if elapsed > self.cmd_vel_timeout:
            self.send_velocity(Twist())  # send zeros to mavlink to stop boat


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
