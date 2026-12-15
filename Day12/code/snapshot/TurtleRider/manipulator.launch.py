"""Single serial owner for TurtleRider wheels + gradual manipulator control."""
import os
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument,IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration,Command,FindExecutable,PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare

def generate_launch_description():
    description=Command([FindExecutable(name='xacro'),' ',PathJoinSubstitution([
        FindPackageShare('turtlebot3_manipulation_description'),'urdf','turtlebot3_manipulation.urdf.xacro'])])
    lds=os.environ.get('LDS_MODEL','LDS-03')
    lidar={'LDS-01':('hls_lfcd_lds_driver','hlds_laser.launch.py'),
           'LDS-02':('ld08_driver','ld08.launch.py'),'LDS-03':('coin_d4_driver','single_lidar_node.launch.py')}[lds]
    return LaunchDescription([
        DeclareLaunchArgument('params_file'),
        Node(package='controller_manager',executable='ros2_control_node',output='screen',
             parameters=[{'robot_description':description},LaunchConfiguration('params_file')],
             remappings=[('~/cmd_vel','cmd_vel'),('~/odom','odom'),
                         ('/diff_drive_controller/cmd_vel','/cmd_vel'),('/diff_drive_controller/odom','/odom')]),
        Node(package='robot_state_publisher',executable='robot_state_publisher',output='screen',
             parameters=[{'robot_description':description,'use_sim_time':False}]),
        Node(package='controller_manager',executable='spawner',output='screen',
             arguments=['joint_state_broadcaster','diff_drive_controller','imu_broadcaster','arm_controller','gripper_controller',
                        '--controller-manager','/controller_manager','--controller-manager-timeout','60','--activate-as-group']),
        IncludeLaunchDescription(PythonLaunchDescriptionSource(PathJoinSubstitution([
            FindPackageShare(lidar[0]),'launch',lidar[1]])),
            launch_arguments={'port':'/dev/ttyUSB0','frame_id':'base_scan'}.items()),
    ])
