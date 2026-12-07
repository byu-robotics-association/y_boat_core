import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


# pyright: reportMissingTypeStubs=false
def generate_launch_description() -> LaunchDescription:
    # Read config from file instead of hardcoding parameters here
    config = os.path.join(
        get_package_share_directory('boat_image_processing'),
        'config',
        'object_detector.yaml',
    )
    return LaunchDescription(
        [
            Node(
                package='boat_image_processing',
                executable='object_detector',
                name='object_detector',
                output='screen',
                parameters=[config],
            ),  # type: ignore[arg-type]
        ]
    )
