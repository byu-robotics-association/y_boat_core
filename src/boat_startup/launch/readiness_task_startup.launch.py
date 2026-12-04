from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    autopilot_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution(
                [FindPackageShare('boat_autopilot'), 'launch', 'autopilot.launch.py']
            )
        )
    )
    readiness_task_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution(
                [
                    FindPackageShare('readiness_task'),
                    'launch',
                    'readiness_task.launch.py',
                ]
            )
        ),
    )

    return LaunchDescription([autopilot_launch, readiness_task_launch])
