from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    # 73쪽의 패키지 share 경로로 YAML 파일을 찾는다.
    share = Path(get_package_share_directory('robot_bringup'))
    control_yaml = share / 'config' / 'control.yaml'

    return LaunchDescription([
        Node(package='camera_pkg', executable='camera_node', output='screen'),
        Node(
            package='perception_pkg',
            executable='perception_node',
            parameters=[{'min_confidence': 0.7}],
            output='screen',
        ),
        Node(
            package='control_pkg',
            executable='control_node',
            parameters=[str(control_yaml)],
            output='screen',
        ),
    ])
