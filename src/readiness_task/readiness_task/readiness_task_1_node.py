import math

import cv2
from cv_bridge import CvBridge
from geometry_msgs.msg import PointStamped, PoseStamped, TwistStamped
from mavros_msgs.msg import PositionTarget
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import (
    HistoryPolicy,
    qos_profile_sensor_data,
    ReliabilityPolicy,
)
from rclpy.utilities import try_shutdown
from sensor_msgs.msg import CameraInfo, Image
from tf2_ros import Buffer, QoSProfile, TransformListener

bridge = CvBridge()


class ReadinessTask1(Node):
    def __init__(self) -> None:
        super().__init__('readiness_task_1')

        self.camera_info = None
        self.cv_image = None
        self.prev_cv_image = None
        self.new_image = False
        self.current_yaw = None
        self.goal_center_px = None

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

        setpoint_qos = QoSProfile(
            depth=1,
            reliability=ReliabilityPolicy.RELIABLE,  # TODO: test against BEST_EFFORT
            history=HistoryPolicy.KEEP_LAST,
        )
        self.setpoint_publisher = self.create_publisher(
            PositionTarget, '/mavros/setpoint_raw/local', setpoint_qos
        )

        self.pose_subscriber = self.create_subscription(
            PoseStamped,
            '/mavros/local_position/pose',
            self.on_pose,
            qos_profile=qos_profile_sensor_data,
        )

        # Tools for transforming camera frame to boat frame
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)

        self.create_timer(
            0.2, self.send_yaw_command
        )  # TODO: add rate as param in config

    def on_pose(self, msg: PoseStamped) -> None:
        """Pose callback function for current ya."""
        orientation = msg.pose.orientation
        x = orientation.x
        y = orientation.y
        w = orientation.w
        z = orientation.z
        self.current_yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))

    def on_camera_info(self, msg: CameraInfo) -> None:
        """Camera info callback function."""
        self.camera_info = msg
        self.K = np.array(msg.k).reshape(3, 3)
        self.K_inv = np.linalg.inv(self.K)

    def on_frame_recieved(self, msg: Image) -> None:
        """Image callback function. Converts ros image to cv2."""
        self.cv_image = bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        self.new_image = True

    def get_lane_center(self, show_image: bool = False) -> np.ndarray | None:
        """Returns average coordinate (px) between red mask and green mask centers."""
        # Detect Buoys
        frame_hsv = cv2.cvtColor(self.cv_image, cv2.COLOR_BGR2HSV)
        # Red buoy
        lower_red = np.array([0, 100, 80])
        upper_red = np.array([10, 255, 255])

        # Red wraps around the hue spectrum
        lower_red2 = np.array([170, 100, 80])
        upper_red2 = np.array([179, 255, 255])

        def filter(frame, kern_e=3, kern_d=5, iter_e=1, iter_d=2):
            kernel_3x3 = np.ones((kern_e, kern_e), np.uint8)
            kernel_5x5 = np.ones((kern_d, kern_d), np.uint8)
            eroded = cv2.erode(frame, kernel_3x3, iterations=iter_e)
            dilated = cv2.dilate(eroded, kernel_5x5, iterations=iter_d)
            return dilated

        red_mask_p1 = cv2.inRange(frame_hsv, lower_red, upper_red)
        red_mask_p2 = cv2.inRange(frame_hsv, lower_red2, upper_red2)
        red_mask = filter(cv2.bitwise_or(red_mask_p1, red_mask_p2))

        # Get the center point of the red mask/buoy
        red_moments = cv2.moments(red_mask)
        red_center = np.array(
            [
                red_moments['m10'] / red_moments['m00'],
                red_moments['m01'] / red_moments['m00'],
            ]
        )
        # Green buoy
        lower_green = np.array([35, 80, 60])
        upper_green = np.array([85, 255, 255])
        green_mask = filter(cv2.inRange(frame_hsv, lower_green, upper_green))

        # Get the center point of the green mask/buoy
        green_moments = cv2.moments(green_mask)
        green_center = np.array(
            [
                green_moments['m10'] / green_moments['m00'],
                green_moments['m01'] / green_moments['m00'],
            ]
        )

        # Get center of lane between red and green masks/buoys
        center = (green_center + red_center) // 2

        if show_image and center is not None:
            # Show_image for debugging
            green = (0, 255, 0)
            new_frame = cv2.line(
                self.cv_image,
                pt1=(center[0], frame_hsv.shape[1]),
                pt2=(center[0], 0),
                color=green,
                thickness=2,
            )

            cv2.imshow(new_frame)
            cv2.waitKey(0)
        if center is not None:
            return center  # Return only lane center pix index
        return None

    def send_yaw_command(self) -> None:
        """Generate/publish a setpoint cmd based on position in  buoy lane."""
        if self.current_yaw is None or not self.camera_info or not self.new_image:
            return
        self.prev_cv_image = self.cv_image.copy()
        self.new_image = False
        self.goal_center_px = self.get_lane_center(self.prev_cv_image)

        # TODO: UPDATE: fixed Z meter distance of "goal" to 5 meter in config.
        z = 5
        point_camera_meters = z * np.dot(
            self.K_inv, self.goal_center_px
        )  # z(K^-1)[u,v,1].T
        point_camera_stmp = PointStamped()
        point_camera_stmp.point.x = point_camera_meters[0]
        point_camera_stmp.point.y = point_camera_meters[1]
        point_camera_stmp.point.z = point_camera_meters[2]

        # typical base_link frame is forward (+x), left (+y), up (+z)
        point_base_link_stmp = self.tf_buffer.transform(point_camera_stmp, 'base_link')
        # Positive yaw is counterclockwise
        yaw_increment = np.arcsin(
            point_base_link_stmp.point.y / point_base_link_stmp.point.x
        )
        setpoint_command = PositionTarget()
        setpoint_command.yaw = self.current_yaw + yaw_increment
        setpoint_command.velocity = 3  # TODO: Add default velocity as a parameter
        self.setpoint_publisher.publish(setpoint_command)

    # def run(self) -> None:
    #     prev_cv_image = None
    #     center = None
    #     while True:
    #         if self.camera_info and prev_cv_image != self.cv_image:
    #             prev_cv_image = self.cv_image.copy()
    #             center = self.get_lane_center(prev_cv_image)
    #         self.send_yaw_command(center)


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
