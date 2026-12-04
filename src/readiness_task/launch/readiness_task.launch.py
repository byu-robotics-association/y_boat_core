from launch import LaunchDescription
from launch.actions import GroupAction
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    launch_description = LaunchDescription()
    readiness_task_1_node = Node(
        package='readiness_task',
        executable='readiness_task_1_node',
        name='readiness_task',
        output='screen',
    )

    node_group = GroupAction([readiness_task_1_node])

    launch_description.add_action(node_group)
    return launch_description
