"""Independent collision filtering for direct manual inputs; no map/odom TF."""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('params_file'),
        Node(package='nav2_collision_monitor',executable='collision_monitor',
             name='turtlerider_manual_collision_monitor',output='screen',
             parameters=[LaunchConfiguration('params_file')]),
        Node(package='nav2_lifecycle_manager',executable='lifecycle_manager',
             name='lifecycle_manager_turtlerider_manual',output='screen',
             parameters=[{'use_sim_time':False,'autostart':True,
                          'node_names':['turtlerider_manual_collision_monitor']}]),
    ])
