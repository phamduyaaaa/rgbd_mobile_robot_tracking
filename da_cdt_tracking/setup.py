from glob import glob

from setuptools import find_packages, setup

package_name = 'da_cdt_tracking'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', glob('launch/*.py')),
        ('share/' + package_name + '/config', glob('config/*.yaml')),
        ('share/' + package_name + '/worlds', glob('worlds/*.sdf')),
        ('share/' + package_name + '/rviz', glob('rviz/*.rviz')),
        ('share/' + package_name + '/models', glob('models/*.onnx')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Nhom do an CDT K18',
    maintainer_email='quanghieu9a3tdn@gmail.com',
    description='Bám người bằng camera RGB-D: YOLOv8n + Kalman + PID',
    license='BSD-3-Clause',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'person_detector = da_cdt_tracking.person_detector_node:main',
            'target_tracker = da_cdt_tracking.target_tracker_node:main',
            'person_follower = da_cdt_tracking.person_follower_node:main',
            'tracking_evaluator = da_cdt_tracking.evaluator_node:main',
        ],
    },
)
