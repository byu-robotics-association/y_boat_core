import cv2
from cv_bridge import CvBridge
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.utilities import try_shutdown
from sensor_msgs.msg import CameraInfo, Image
from nav2_msgs.msg import Twist2DStamped

bridge = CvBridge()


class ReadinessTask1(Node):
    def __init__(self) -> None:
        super().__init__('readiness_task_1')

        self.camera_info = None
        self.cv_image = None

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
        """Camera info callback function."""
        self.camera_info = msg

    def on_frame_recieved(self, msg: Image) -> None:
        """Image callback function. Converts ros image to cv2."""
        self.cv_image = bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')

    def get_lane_center(self, show_image: bool = False) -> np.int16 | None:
        """Returns average coordinate (px) between red mask and green mask centers."""
        # Detect Buoys
        frame_hsv = cv2.cvtColor(self.cv_image, cv2.COLOR_BGR2HSV)
        # Red buoy, green buoy
        lower_red = np.array([0, 100, 80])
        upper_red = np.array([10, 255, 255])

        # Red wraps around the hue spectrum
        lower_red2 = np.array([170, 100, 80])
        upper_red2 = np.array([179, 255, 255])

        lower_green = np.array([35, 80, 60])
        upper_green = np.array([85, 255, 255])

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

        green_mask = filter(cv2.inRange(frame_hsv, lower_green, upper_green))

        # Get the center point of the green mask/buoy
        green_moments = cv2.moments(green_mask)
        green_center = np.array(
            [
                green_moments['m10'] / green_moments['m00'],
                green_moments['m01'] / green_moments['m00'],
            ]
        )

        # Get center center between red and green masks/buoys
        center = np.int16((green_center + red_center) // 2)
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

    def get_command(self, center_x, goal_x)->Twist2DStamped:
        """Generates a linear/angular velocity command for boat based on \
        distance from center line"""
        x_px_error = center_x - goal_x
        # TODO: Build method for determining lin_v and ang_v.
        lin_v = 
        # TODO: this is the camera angle of view. Need to reference service/config/msg.
        camera_deg_per_px = 74.7 / self.camera_info.width  
        ang_v = 
        pass

    def run(self):
        prev_cv_image = None
        center_x = None
        while True:
            if self.camera_info and prev_cv_image != self.cv_image:
                prev_cv_image = self.cv_image.copy()
                center_x, _ = self.get_lane_center(prev_cv_image)
            self.get_command(center_x, self.camera_info.width // 2)


def main(args: list[str] | None = None) -> None:
    rclpy.init(args=args)
    node = ReadinessTask1().run()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        try_shutdown()
