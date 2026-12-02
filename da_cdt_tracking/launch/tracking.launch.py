"""Mô phỏng bám người: Gazebo (world có actor) + YOLOv8n + Kalman + PID + đánh giá.

ros2 launch da_cdt_tracking tracking.launch.py
ros2 launch da_cdt_tracking tracking.launch.py gui:=false          (nhẹ hơn, xem bằng RViz2)
ros2 launch da_cdt_tracking tracking.launch.py follow:=false       (chỉ phát hiện + ước lượng,
                                                                    lái tay bằng teleop)
ros2 launch da_cdt_tracking tracking.launch.py desired_distance:=1.5

Tham số chi tiết của từng node: config/tracking.yaml
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    pkg = get_package_share_directory('da_cdt_tracking')
    desc_pkg = get_package_share_directory('da_cdt_robot_description')
    params = os.path.join(pkg, 'config', 'tracking.yaml')
    world = LaunchConfiguration('world')
    distance = ParameterValue(LaunchConfiguration('desired_distance'), value_type=float)
    sim_time = {'use_sim_time': True}

    return LaunchDescription([
        DeclareLaunchArgument('world',
                              default_value=os.path.join(pkg, 'worlds', 'tracking_world.sdf'),
                              description='World có actor tên "person" chạy theo <script>'),
        DeclareLaunchArgument('gui', default_value='true',
                              description='false: không mở cửa sổ Gazebo'),
        DeclareLaunchArgument('rviz', default_value='true'),
        DeclareLaunchArgument('follow', default_value='true',
                              description='false: không chạy node điều khiển bám'),
        DeclareLaunchArgument('evaluate', default_value='true',
                              description='false: không chạy node đánh giá / ghi log'),
        DeclareLaunchArgument('desired_distance', default_value='1.0',
                              description='Khoảng cách (m) robot giữ với người'),

        # GroupAction(scoped=True): tham số truyền cho file include KHÔNG rò ra ngoài.
        # Thiếu nó thì 'rviz': 'false' ở dưới ghi đè luôn tham số rviz của file này
        # -> RViz bám người không bao giờ được mở (đã gặp).
        GroupAction(scoped=True, actions=[
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    os.path.join(desc_pkg, 'launch', 'gazebo.launch.py')),
                launch_arguments={
                    'world': world,
                    'gui': LaunchConfiguration('gui'),
                    'rviz': 'false',  # dùng cấu hình RViz riêng bên dưới
                }.items(),
            ),
        ]),

        Node(package='da_cdt_tracking', executable='person_detector',
             parameters=[params, sim_time], output='screen'),
        Node(package='da_cdt_tracking', executable='target_tracker',
             parameters=[params, sim_time], output='screen'),
        Node(package='da_cdt_tracking', executable='person_follower',
             parameters=[params, sim_time, {'desired_distance': distance}],
             condition=IfCondition(LaunchConfiguration('follow')),
             output='screen'),
        Node(package='da_cdt_tracking', executable='tracking_evaluator',
             parameters=[params, sim_time,
                         {'world_file': world, 'desired_distance': distance}],
             condition=IfCondition(LaunchConfiguration('evaluate')),
             output='screen'),

        Node(package='rviz2', executable='rviz2',
             arguments=['-d', os.path.join(pkg, 'rviz', 'tracking.rviz')],
             parameters=[sim_time],
             condition=IfCondition(LaunchConfiguration('rviz')),
             output='screen'),
    ])
