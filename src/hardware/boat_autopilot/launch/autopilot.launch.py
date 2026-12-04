from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    config_dir = PathJoinSubstitution([FindPackageShare('boat_autopilot'), 'config'])
    use_sim_time = LaunchConfiguration('use_sim_time')

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                'fcu_url',
                default_value='serial:///dev/autopilot:115200',
                description='Connection to the flight controller',
            ),
            DeclareLaunchArgument(
                'gcs_url',
                default_value='',
                description='Optional MAVLink forwarding to a ground station',
            ),
            DeclareLaunchArgument('use_sim_time', default_value='false'),
            Node(
                package='mavros',
                executable='mavros_node',
                namespace='mavros',
                output='screen',
                respawn=True,
                parameters=[
                    PathJoinSubstitution([config_dir, 'mavros_pluginlists.yaml']),
                    PathJoinSubstitution([config_dir, 'mavros_config.yaml']),
                    {
                        'fcu_url': LaunchConfiguration('fcu_url'),
                        'gcs_url': LaunchConfiguration('gcs_url'),
                        'tgt_system': 1,
                        'tgt_component': 1,
                        'fcu_protocol': 'v2.0',
                        'use_sim_time': use_sim_time,
                    },
                ],
            ),
            Node(
                package='boat_autopilot',
                executable='autopilot_bridge_node',
                name='autopilot_bridge',
                namespace='autopilot',
                output='screen',
                parameters=[
                    PathJoinSubstitution([config_dir, 'autopilot_bridge.yaml']),
                    {'use_sim_time': use_sim_time},
                ],
            ),
        ]
    )
