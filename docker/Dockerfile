# Image cho đồ án: osrf/ros:jazzy-desktop-full + các gói desktop-full không có sẵn
# (danh sách khớp với <exec_depend> trong da_cdt_robot_description/package.xml và
# da_cdt_tracking/package.xml).
# Build một lần (docker compose up --build), các lần sau dùng lại image đã build.
FROM osrf/ros:jazzy-desktop-full

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      ros-jazzy-joint-state-publisher-gui \
      ros-jazzy-teleop-twist-keyboard \
      ros-jazzy-xacro \
      ros-jazzy-depth-image-proc \
      ros-jazzy-vision-msgs \
      ros-jazzy-cv-bridge \
      ros-jazzy-tf2-geometry-msgs \
      python3-pip \
      python3-matplotlib \
      python3-pytest \
      mesa-utils \
 && rm -rf /var/lib/apt/lists/*

# onnxruntime chạy YOLOv8n cho da_cdt_tracking (Ubuntu không có gói apt).
# Ghim phiên bản đã kiểm tra. --no-deps: không để pip thay numpy/protobuf của Ubuntu mà
# ROS 2 đang dùng (onnxruntime chỉ cần numpy để suy luận).
RUN pip3 install --no-cache-dir --break-system-packages --no-deps onnxruntime==1.32.0 \
 && python3 -c "import onnxruntime"

# Tải sẵn mesh người đi bộ (actor trong da_cdt_tracking/worlds/tracking_world.sdf) vào cache
# Gazebo Fuel của image, để container mới không phải tải lại lúc chạy.
RUN bash -c "source /opt/ros/jazzy/setup.bash \
 && gz fuel download -u https://fuel.gazebosim.org/1.0/Mingfei/models/actor" \
 && ls /root/.gz/fuel/fuel.gazebosim.org/mingfei/models/actor
