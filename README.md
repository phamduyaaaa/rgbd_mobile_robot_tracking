# Đồ án CĐT K18: Mô phỏng robot di động vi sai

Robot di động 2 bánh vi sai + bánh caster, gắn camera RGB-D **Orbbec Astra**. Mô hình cơ khí thiết kế trên SolidWorks, xuất sang URDF và mô phỏng bằng **ROS 2 Jazzy + Gazebo Harmonic** chạy trên Windows 11 qua **WSL2**.

Robot làm được trong mô phỏng:
- Lái bằng topic `/cmd_vel` (plugin DiffDrive của Gazebo), phát odometry `/odom` và TF.
- Phát ảnh màu, ảnh độ sâu và point cloud từ camera Astra.
- Hiển thị mô hình, TF, ảnh camera trong RViz2.
- **Bám theo người đi bộ**: phát hiện người bằng YOLOv8n, ước lượng vị trí bằng bộ lọc Kalman, điều khiển bằng PID (package `da_cdt_tracking`, xem [Bám người](#bám-người)).

Lịch sử các lựa chọn công nghệ và lý do thay đổi: xem [docs/LICH_SU_CONG_NGHE.md](docs/LICH_SU_CONG_NGHE.md).
Quá trình phát triển phần bám người: xem [docs/BAM_DOI_TUONG.md](docs/BAM_DOI_TUONG.md).

## Cấu trúc thư mục

```
da_cdt_k18/
├── setup_windows.bat              # Cài tự động toàn bộ môi trường trên Windows 11
├── docker-compose.yml             # Phương án thay thế: chạy trong Docker
├── docker/Dockerfile              # Image Docker: desktop-full + các gói còn thiếu
├── docs/LICH_SU_CONG_NGHE.md      # Lịch sử công nghệ
├── docs/BAM_DOI_TUONG.md          # Nhật ký phát triển phần bám người
├── docs/hinh/                     # Hình kết quả dùng trong tài liệu
├── tracking_logs/                 # (tự tạo khi chạy Docker) log CSV đánh giá bám người
├── da_cdt_tracking/               # Package ROS 2 (ament_python): bám người
│   ├── da_cdt_tracking/           # Code Python: các node + module thuần (PID, Kalman, YOLO...)
│   ├── launch/tracking.launch.py  # Gazebo (world có người đi bộ) + toàn bộ node bám
│   ├── config/tracking.yaml       # Tham số các node (PID, Kalman, YOLO)
│   ├── worlds/tracking_world.sdf  # World có actor "person" đi quỹ đạo vuông 3 m x 3 m
│   ├── models/yolov8n.onnx        # YOLOv8n xuất ONNX, đầu vào 320x320
│   ├── scripts/                   # Xuất lại model ONNX, vẽ đồ thị từ log
│   └── test/                      # pytest cho các module thuần Python
└── da_cdt_robot_description/      # Package ROS 2 (ament_cmake)
    ├── urdf/
    │   ├── da_cdt_robot.urdf.xacro    # File chính, launch đọc file này
    │   ├── da_cdt_robot_core.xacro    # Link/joint/quán tính/mesh (số liệu từ SolidWorks)
    │   ├── da_cdt_robot.gazebo.xacro  # Plugin Gazebo (DiffDrive, camera), ma sát
    │   └── da_cdt_robot.csv           # Cấu hình SolidWorks to URDF Exporter (bản xuất gốc)
    ├── meshes/*.STL               # Mesh xuất từ SolidWorks
    ├── worlds/da_cdt_world.sdf    # World Gazebo (có plugin Sensors cho camera)
    ├── launch/gazebo.launch.py    # Mô phỏng Gazebo + RViz2
    ├── launch/display.launch.py   # Chỉ xem mô hình trong RViz2
    ├── rviz/                      # Cấu hình RViz2
    └── config/
        ├── gui_minimal.config     # Cấu hình Gazebo GUI tối giản
        └── ros_gz_bridge.yaml     # Danh sách topic cầu nối Gazebo <-> ROS 2
```

**Xuất lại mô hình từ SolidWorks:** không chép đè file URDF mới vào package. Chỉ cập nhật khối lượng, quán tính, vị trí/trục joint và mesh trong `da_cdt_robot_core.xacro`. Hình va chạm đơn giản hoá, `base_footprint`, caster `fixed` và toàn bộ phần Gazebo là sửa tay, phải giữ lại.

## Yêu cầu

- Windows 11, đã bật ảo hoá (Virtualization) trong BIOS.
- GPU có driver mới (khuyến nghị NVIDIA). Không có GPU thì Gazebo render bằng CPU, rất chậm.
- RAM khuyến nghị 8 GB (đã chạy được trên máy 7,4 GB). Dung lượng trống khoảng 10 GB.

## Cài đặt

Double-click **`setup_windows.bat`** ở thư mục gốc (sẽ hỏi quyền Administrator).

- **Máy chưa có WSL:** lần chạy đầu chỉ cài WSL2 + Ubuntu 24.04. Khởi động lại máy, mở "Ubuntu 24.04" từ Start menu để tạo username/password, rồi **chạy lại file bat**.
- **Lần chạy thứ hai** (hoặc máy đã có Ubuntu 24.04): cài ROS 2 Jazzy, Gazebo Harmonic, tạo workspace `~/da_cdt_ws` và build.

Script chạy lại nhiều lần vẫn an toàn. Workspace dùng symlink tới thư mục đồ án trên Windows, nên sửa code trong VS Code là WSL thấy ngay.

## Chạy mô phỏng

Mở terminal **Ubuntu 24.04** (môi trường đã được tự nạp qua `~/.bashrc`):

```bash
# Gazebo + RViz2
ros2 launch da_cdt_robot_description gazebo.launch.py

# Chỉ xem mô hình URDF trong RViz2 (kéo thanh trượt để xoay joint)
ros2 launch da_cdt_robot_description display.launch.py
```

Lái robot ở terminal Ubuntu thứ hai (`i` tiến, `,` lùi, `j`/`l` quay, `k` dừng):

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

### Tuỳ chọn của `gazebo.launch.py`

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `gui` | `true` | `false`: không mở cửa sổ Gazebo, chỉ xem bằng RViz2 |
| `gui_engine` | `ogre` | Engine vẽ cửa sổ Gazebo. `ogre` mượt hơn trên WSL; `ogre2` đẹp hơn |
| `gui_minimal` | `true` | `false`: GUI đầy đủ (thêm hình khối, kéo thả vật thể, cây thực thể) |
| `rviz` | `true` | `false`: không mở RViz2 |
| `pointcloud` | `false` | `true`: tạo `/camera/depth/points` từ ảnh depth (tốn thêm CPU). Bật thêm lớp *Depth PointCloud* trong RViz2 để xem |
| `world` | `worlds/da_cdt_world.sdf` | File world khác (phải có plugin Sensors) |

Ví dụ: `ros2 launch da_cdt_robot_description gazebo.launch.py gui:=false`

### Topic chính

| Topic | Kiểu | Nội dung |
|---|---|---|
| `/cmd_vel` | `geometry_msgs/Twist` | Lệnh vận tốc cho robot |
| `/odom` | `nav_msgs/Odometry` | Odometry từ DiffDrive |
| `/joint_states`, `/tf` | | Trạng thái joint, cây toạ độ (`odom → base_footprint → base_link → ...`) |
| `/camera/color/image_raw` | `sensor_msgs/Image` | Ảnh màu 320×240 |
| `/camera/depth/image_raw` | `sensor_msgs/Image` | Ảnh độ sâu (32FC1, mét) |
| `/camera/color/camera_info`, `/camera/depth/camera_info` | `sensor_msgs/CameraInfo` | Thông số camera |
| `/camera/depth/points` | `sensor_msgs/PointCloud2` | Point cloud (chỉ khi `pointcloud:=true`) |

Mọi dữ liệu camera mang `frame_id` = `link_camera_optical` (frame quang học chuẩn ROS: z ra trước).

Topic camera chỉ được chuyển khi có node đăng ký (`lazy` trong `config/ros_gz_bridge.yaml`), nên tắt lớp ảnh trong RViz2 cũng giảm tải cho Gazebo.

## Bám người

Robot tự bám theo một người đi bộ (actor của Gazebo) và giữ khoảng cách 1 m. Người đi vòng quanh hình vuông 3 m × 3 m, mỗi vòng 34 s. Robot phát hiện người bằng YOLOv8n, ước lượng vị trí bằng bộ lọc Kalman và bám theo bằng PID.

Phần này **chạy bằng Docker**: image đã có sẵn `onnxruntime`, `vision_msgs` và mesh người đi bộ, không phải cài gì lên máy. Cách cài Docker Desktop trên máy mới: xem [Phương án thay thế: Docker](#phương-án-thay-thế-docker). `setup_windows.bat` (cài thẳng vào WSL) **không** cài phụ thuộc cho phần bám người.

### 1. Khởi động container

Chạy trong PowerShell hoặc terminal, tại thư mục gốc đồ án:

```bash
docker compose up -d --build --wait   # lần đầu (hoặc sau khi Dockerfile thay đổi) mất vài phút
```

Mỗi lệnh `ros2 ...` bên dưới chạy **trong container**. Mở terminal vào container (mở bao nhiêu terminal cũng được):

```bash
docker compose exec ros2 bash
```

### 2. Chạy mô phỏng bám người (terminal 1)

```bash
ros2 launch da_cdt_tracking tracking.launch.py
```

Sau vài giây sẽ mở 2 cửa sổ: **Gazebo** (người đi bộ, robot chạy theo sau) và **RViz2** (nhìn từ trên xuống, kèm ảnh camera). Robot bắt đầu bám ngay khi thấy người.

Tuỳ chọn khi chạy:

| Lệnh | Tác dụng |
|---|---|
| `ros2 launch da_cdt_tracking tracking.launch.py gui:=false` | Không mở cửa sổ Gazebo, chỉ xem bằng RViz2 (nhẹ hơn nhiều) |
| `ros2 launch da_cdt_tracking tracking.launch.py follow:=false` | Chỉ phát hiện và ước lượng, robot đứng yên để lái tay (xem mục 5) |
| `ros2 launch da_cdt_tracking tracking.launch.py desired_distance:=1.5` | Giữ khoảng cách 1,5 m thay vì 1 m |
| `ros2 launch da_cdt_tracking tracking.launch.py evaluate:=false` | Không chạy node đánh giá, không ghi log |
| `ros2 launch da_cdt_tracking tracking.launch.py rviz:=false` | Không mở RViz2 |

### 3. Xem người

**Trong RViz2** (mở tự động):

| Hiển thị | Ý nghĩa |
|---|---|
| Panel ảnh *YOLO debug* | Ảnh camera kèm khung người. Khung **xanh lá** = đã đo được khoảng cách, **đỏ** = không có độ sâu. Chữ trên khung: độ tin cậy YOLO và khoảng cách (m) |
| Trụ to **xanh lá** | Vị trí người do Kalman ước lượng, đang thấy người (`TRACKING`) |
| Trụ to **cam** | Mất phát hiện, đang dự đoán theo vận tốc (`PREDICTING`) |
| Mũi tên dưới trụ | Vận tốc ước lượng của người (dài 1 m = 1 m/s) |
| Trụ mảnh **xanh dương** | Vị trí **thật** của người, dùng để so sánh |
| Chuỗi mũi tên **vàng** | Đường robot đã đi (`/odom`) |

Camera chỉ nhìn được ±30°, nên trong lúc robot quay theo người có thể có vài giây ảnh không thấy ai.

**Xem riêng ảnh camera** (terminal 2):

```bash
ros2 run rqt_image_view rqt_image_view /tracking/debug_image   # ảnh có khung YOLO
ros2 run rqt_image_view rqt_image_view /camera/color/image_raw # ảnh gốc
ros2 run rqt_image_view rqt_image_view /camera/depth/image_raw # ảnh độ sâu
```

**Xem số liệu trong terminal** (terminal 2; `Ctrl+C` để dừng):

```bash
ros2 topic echo /tracking/status                                # TRACKING / PREDICTING / LOST
ros2 topic echo /tracking/target --field pose.pose.position     # vị trí người ước lượng (odom)
ros2 topic echo /tracking/target --field twist.twist.linear     # vận tốc người ước lượng
ros2 topic echo /tracking/ground_truth --field pose.position    # vị trí thật của người
ros2 topic hz /tracking/detections                              # tần số YOLO chạy (khung/s)
```

### 4. Theo dõi và điều khiển việc bám (terminal 2)

```bash
ros2 topic echo /tracking/follower_state   # FOLLOW (đang bám) / SEARCH (quay tìm) / IDLE (đứng yên)
ros2 topic echo /cmd_vel                   # lệnh vận tốc gửi cho robot
```

Đổi tham số **ngay khi đang chạy**, không cần khởi động lại:

```bash
ros2 param set /person_follower enabled false          # dừng bám (robot đứng yên)
ros2 param set /person_follower enabled true           # bám lại
ros2 param set /person_follower desired_distance 1.5   # giữ khoảng cách 1,5 m
ros2 param set /person_follower max_linear 0.3         # giới hạn vận tốc tiến (m/s)
ros2 param set /person_follower angular_kp 2.5         # chỉnh PID góc (angular_ki, angular_kd)
ros2 param set /person_follower linear_kp 1.0          # chỉnh PID khoảng cách (linear_ki, linear_kd)
ros2 param list /person_follower                       # xem tất cả tham số
ros2 param dump /person_follower                       # in giá trị hiện tại (để chép vào tracking.yaml)
```

Giá trị mặc định nằm trong `da_cdt_tracking/config/tracking.yaml`. Chỉnh được giá trị tốt thì ghi lại vào file này. Đổi `desired_distance` bằng `param set` chỉ áp dụng cho robot; muốn thống kê đánh giá cũng dùng giá trị mới thì chạy lại launch với `desired_distance:=...`.

### 5. Lái tay robot

```bash
# Terminal 1:
ros2 launch da_cdt_tracking tracking.launch.py follow:=false
# Terminal 2 (i tiến, , lùi, j/l quay, k dừng):
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

Đang chạy bám mà muốn lái tay: `ros2 param set /person_follower enabled false` rồi mở teleop. Khi bật bám lại thì tắt teleop trước, tránh hai node cùng gửi `/cmd_vel`.

### 6. Kết quả đánh giá và đồ thị

Node đánh giá in thống kê ra terminal 1 mỗi 15 s và khi tắt: sai số ước lượng, khoảng cách tới người, tỉ lệ thời gian bám được. Log CSV nằm ở thư mục **`tracking_logs/`** của đồ án trên Windows (trong container là `~/.ros/tracking_logs/`).

Vẽ đồ thị cho lần chạy gần nhất (terminal 2, sau khi chạy ít nhất 1 phút):

```bash
python3 src/da_cdt_tracking/scripts/plot_tracking_log.py \
  $(ls -t ~/.ros/tracking_logs/tracking_*[0-9].csv | head -1) --out ~/.ros/tracking_logs/hinh
```

Ra 3 file PNG ở `tracking_logs/hinh/` trên Windows: quỹ đạo người và robot, sai số và khoảng cách theo thời gian, lệnh điều khiển.

### 7. Tắt

- `Ctrl+C` ở terminal 1. Khi tắt, log báo `process has died ... exit code -2` cho Gazebo và `robot_state_publisher`, đôi khi RViz2 báo `Fatal glibc error`: đều là bình thường khi Ctrl+C.
- Tắt container khi không dùng nữa: `docker compose stop` (bật lại: `docker compose up -d --wait`).
- Chạy unit test (trong container): `cd src/da_cdt_tracking && python3 -m pytest test -q`.

### Thông tin thêm

Pipeline:

```
camera RGB + Depth ─► person_detector ─► target_tracker ─► person_follower ─► /cmd_vel
                      YOLOv8n (ONNX)     Kalman (odom)     2 PID + máy trạng thái
                      + độ sâu -> 3D     ghép Mahalanobis   FOLLOW / SEARCH / IDLE
                                                │
                     tracking_evaluator ◄───────┘  so với vị trí thật của actor, ghi CSV
```

| Topic | Kiểu | Nội dung |
|---|---|---|
| `/tracking/detections` | `vision_msgs/Detection3DArray` | Người phát hiện được, toạ độ 3D trong frame camera |
| `/tracking/debug_image` | `sensor_msgs/Image` | Ảnh màu kèm bbox và khoảng cách |
| `/tracking/target` | `nav_msgs/Odometry` | Vị trí + vận tốc người (Kalman), frame `odom` |
| `/tracking/status` | `std_msgs/String` | `TRACKING` / `PREDICTING` / `LOST` |
| `/tracking/follower_state` | `std_msgs/String` | `FOLLOW` / `SEARCH` / `IDLE` |
| `/tracking/ground_truth` | `geometry_msgs/PoseStamped` | Vị trí thật của actor, frame `odom` |

Thiết kế, quá trình phát triển và kết quả đo: [docs/BAM_DOI_TUONG.md](docs/BAM_DOI_TUONG.md).

## Sửa code

- Sửa file có sẵn (URDF, launch, world, rviz): tắt launch (Ctrl+C) rồi chạy lại.
- Thêm file hoặc thư mục mới: build lại.
  ```bash
  cd ~/da_cdt_ws && colcon build --symlink-install && source ~/da_cdt_ws/setup_env.sh
  ```

## Phương án thay thế: Docker

Hiệu năng tương đương WSL gốc (đã đo). Chạy được với GPU NVIDIA, AMD hoặc Intel. Mang sang máy khác chỉ cần chép cả thư mục `da_cdt_k18`.

**Cài đặt trên máy mới (một lần):**

1. Cài [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows 11, dùng backend WSL2 mặc định), cập nhật driver GPU.
2. Cấp RAM cho WSL2 (bỏ qua nếu đã chạy `setup_windows.bat` hoặc đã có `.wslconfig`). Chạy trong PowerShell; lệnh tự đặt `memory` = 55% RAM máy (tối thiểu 4 GB) như `setup_windows.bat`, và không ghi đè file đã có:
   ```powershell
   $p = "$env:USERPROFILE\.wslconfig"
   if (Test-Path $p) { "Da co $p, giu nguyen" } else {
     $m = [math]::Max(4, [math]::Floor((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB * 0.55))
     Set-Content $p "[wsl2]`nmemory=${m}GB`nswap=4GB"
     wsl --shutdown   # tắt mọi distro WSL và Docker Desktop đang chạy
   }
   ```
   Sau đó mở lại Docker Desktop.
3. Cắm sạc, bật Settings → Power mode → Best performance.

**Chạy** (trong thư mục `da_cdt_k18`):

```bash
docker compose up -d --build --wait # lần đầu tải và build image vài GB; chờ đến khi package build xong
docker compose exec ros2 bash        # mở terminal trong container
ros2 launch da_cdt_robot_description gazebo.launch.py
```

Lái robot: mở thêm terminal bằng `docker compose exec ros2 bash` rồi chạy `ros2 run teleop_twist_keyboard teleop_twist_keyboard`.

- Thêm file hoặc thư mục mới vào package: chạy `docker compose restart` (container tự build lại khi khởi động), hoặc `colcon build --symlink-install` trong container.
- Không chạy mô phỏng trong Docker và WSL gốc cùng lúc: hai Gazebo sẽ phát chồng topic.

## Sự cố thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| Rất chậm | Chạy `glxinfo -B \| grep renderer`. Phải ra `D3D12 (...)`; nếu ra `llvmpipe` thì chạy `source ~/da_cdt_ws/setup_env.sh` |
| Log có `Found additional publishers on /stats` | Có Gazebo khác đang chạy ngầm: `pkill -f "gz sim"` rồi chạy lại |
| Cửa sổ Gazebo báo `Failed to create OpenGL context` ngay sau khi Gazebo bị tắt đột ngột | Đợi vài giây rồi chạy lại |
| Cửa sổ không hiện | `echo $DISPLAY` phải ra `:0`; nếu không, chạy `wsl --shutdown` trong PowerShell rồi mở lại Ubuntu |
| Vẫn giật | Cắm sạc, bật Power mode → Best performance, đóng bớt ứng dụng nặng (trình duyệt, Docker Desktop) |
| Bám người: robot không chạy theo | `ros2 topic echo /tracking/status` phải ra `TRACKING`. Nếu là `LOST` thì người đang ngoài tầm camera, đợi vài giây. Kiểm tra `ros2 param get /person_follower enabled` và tắt teleop nếu đang mở |
| Bám người: panel ảnh *YOLO debug* trong RViz2 trống | Ảnh chỉ được vẽ khi có node xem; đợi vài giây sau khi launch. Kiểm tra `ros2 topic echo --once /tracking/debug_image --field header` |
| Bám người: launch dừng ngay, log có `Failed to create OpenGL context` | Lỗi tạm thời của cửa sổ Gazebo, thường gặp ngay sau khi container vừa khởi động hoặc Gazebo vừa bị tắt. Đợi vài giây rồi chạy lại (hoặc dùng `gui:=false`) |
