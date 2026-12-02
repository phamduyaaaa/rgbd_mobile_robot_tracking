# Nhật ký phát triển: bám đối tượng (bám người)

Tài liệu ghi lại quá trình làm phần bám người cho robot: yêu cầu, thiết kế, các lựa chọn và lý do, các vấn đề gặp phải khi chạy thử, kết quả đo và việc còn lại. Giống [LICH_SU_CONG_NGHE.md](LICH_SU_CONG_NGHE.md), số liệu trong đây là số đo thật trên máy phát triển, trừ khi ghi rõ là ước lượng.

Cách chạy và danh sách topic: xem mục *Bám người* trong [README](../README.md).

## Tóm tắt

| Hạng mục | Lựa chọn |
|---|---|
| Đối tượng bám | Người đi bộ: actor của Gazebo, đi quỹ đạo vuông 3 m × 3 m |
| Phát hiện | YOLOv8n, xuất ONNX 320×320, chạy bằng onnxruntime trên CPU |
| Toạ độ 3D | Trung vị độ sâu vùng thân người trong bbox, chiếu ngược qua `camera_info` |
| Ước lượng | Bộ lọc Kalman vận tốc không đổi trong frame `odom`, ghép phát hiện bằng cổng Mahalanobis |
| Điều khiển | 2 bộ PID (góc lệch, khoảng cách), giới hạn gia tốc, máy trạng thái FOLLOW / SEARCH / IDLE |
| Đánh giá | Vị trí thật của actor tính lại từ waypoint, ghi CSV, in RMSE |

```
camera RGB + Depth ─► person_detector ─► target_tracker ─► person_follower ─► /cmd_vel
                      YOLOv8n (ONNX)     Kalman (odom)     2 PID + máy trạng thái
                      + độ sâu -> 3D     ghép Mahalanobis   FOLLOW / SEARCH / IDLE
                                                │
                     tracking_evaluator ◄───────┘  so với vị trí thật của actor, ghi CSV
```

---

## 1. Yêu cầu (chốt ngày 19/11/2026)

Từ danh sách ý tưởng ban đầu, nhóm chọn:

1. Mục tiêu là **actor người đi bộ** trong Gazebo.
2. Phát hiện bằng **YOLOv8n**.
3. **Ước lượng trạng thái 3D** bằng bộ lọc Kalman trong frame cố định.
4. Điều khiển bằng **PID**.
5. **Đánh giá** so với vị trí thật; lưu quá trình phát triển vào tài liệu này.

Các phương án đã cân nhắc nhưng để sau: lọc màu HSV, marker ArUco/AprilTag, tracker OpenCV (CSRT/KCF), ByteTrack giữ ID nhiều người, bộ điều khiển Lyapunov/MPC, Nav2 né vật cản.

## 2. Thiết kế

### 2.1. Tách package riêng

Code nằm trong package mới `da_cdt_tracking` (ament_python), **không sửa** `da_cdt_robot_description`. Lý do:
- Package mô tả robot đã ổn định và có quy trình xuất lại từ SolidWorks; trộn code điều khiển vào sẽ khó bảo trì.
- `tracking.launch.py` include lại `gazebo.launch.py` (truyền `world:=` và `rviz:=false`), nên mọi tinh chỉnh hiệu năng đã làm cho Gazebo vẫn được giữ.

Phần logic tính toán (PID, Kalman, quỹ đạo actor, hậu xử lý YOLO, hình học độ sâu) viết thành **module thuần Python không phụ thuộc ROS**, các node ROS chỉ là lớp vỏ. Nhờ vậy test được bằng `pytest` mà không cần chạy Gazebo (13 test trong `test/test_core.py`).

### 2.2. World có người đi bộ (`worlds/tracking_world.sdf`)

- Copy từ `da_cdt_world.sdf` (giữ plugin Sensors cho camera). Hộp đỏ và trụ xanh được dời ra xa (7, 1.5) và (3.5, 5.5), vì vị trí cũ nằm đúng đường robot sẽ đi.
- Actor `person` dùng mesh `walk.dae` từ Gazebo Fuel, đi quỹ đạo vuông (2,0) → (5,0) → (5,3) → (2,3) → (2,0), ngược chiều kim đồng hồ, 0,4 m/s. Mỗi góc dừng 1 s để quay 90°. Chu kỳ 34 s.
- Vận tốc 0,4 m/s chọn thấp hơn giới hạn 0,5 m/s của DiffDrive để robot đuổi kịp.

### 2.3. Phát hiện người: YOLOv8n qua ONNX Runtime

| Phương án | Kết quả |
|---|---|
| `pip install ultralytics` vào Python hệ thống | **Loại.** Kéo theo PyTorch (bản CUDA mặc định, vài GB) và numpy 2.x, làm hỏng `cv_bridge` và các gói ROS dùng numpy 1.26 của Ubuntu |
| OpenCV DNN (`cv2.dnn.readNetFromONNX`) | **Loại.** Ubuntu 24.04 có OpenCV 4.6, bản này đọc YOLOv8 ONNX không ổn định |
| **Xuất ONNX một lần + onnxruntime** | **Chọn.** onnxruntime chỉ khoảng 15 MB, cài `--no-deps` nên không đụng numpy/protobuf của hệ thống. Pre/post-process (letterbox, NMS) tự viết bằng numpy + OpenCV |

- Model xuất ở **320×320** (ảnh camera là 320×240), file `models/yolov8n.onnx` (12 MB) để sẵn trong repo. Script `scripts/export_yolov8n_onnx.sh` xuất lại trong thư mục tạm, không cần sudo.
- **Giấy phép:** YOLOv8 (Ultralytics) theo AGPL-3.0. Dùng cho đồ án học tập thì không vấn đề; nếu phát hành sản phẩm thương mại cần xem lại điều khoản.

**Lấy toạ độ 3D** (`perception.py`):
- Vùng lấy độ sâu: 50% giữa theo bề ngang, 10–90% theo chiều cao bbox. Ban đầu chỉ lấy "vùng thân" hẹp, nhưng camera rất thấp nên khi người đứng gần thì khung hình chỉ có chân (xem 3.5).
- Người là vật gần nhất trong bbox, nền (tường, khe giữa hai chân) ở xa hơn. Vì vậy lấy **phân vị 20%** các điểm hợp lệ làm điểm khởi đầu, rồi lấy trung vị của các điểm trong ±0,3 m quanh điểm đó.
- Chiếu ngược điểm (tâm ngang bbox, 40% chiều cao) bằng `fx, fy, cx, cy` của `camera_info`. Sau đó dời điểm ra sau 0,12 m dọc tia nhìn: depth đo tới bề mặt áo, còn ta cần tâm người.

### 2.4. Ước lượng: Kalman trong frame `odom`

- Trạng thái `[x, y, vx, vy]`, mô hình vận tốc không đổi, nhiễu gia tốc trắng `sigma_a = 1,5 m/s²`.
- **Ước lượng trong `odom`, không ước lượng trong frame camera.** Khi robot quay, toạ độ người trong frame camera thay đổi dù người đứng yên; trong `odom` thì không. Nhờ vậy mô hình vận tốc không đổi vẫn đúng khi robot di chuyển.
- Đổi frame bằng TF tại **đúng stamp của ảnh**, vì YOLO trễ vài chục ms, trong thời gian đó robot đã quay. Phát hiện chờ trong hàng đợi đến khi có TF tại stamp đó; **không** chờ bằng `lookup_transform(timeout)` trong callback (xem 3.6).
- Nhiễu đo tăng theo khoảng cách: `0,08 + 0,03·d` (m).
- **Ghép phát hiện**: chọn phát hiện có khoảng cách Mahalanobis nhỏ nhất, chỉ nhận nếu dưới ngưỡng χ²(2 bậc tự do, 99%) = 9,21. Khi chưa có track thì khởi tạo từ người **gần robot nhất**. Đang PREDICTING mà có người cách vị trí dự đoán dưới 1,5 m thì **bắt lại** tại đó.
- **Dự đoán khi mất dấu**: Camera Astra chỉ có FOV ngang 60°, nên người ra khỏi khung hình rất thường xuyên. Track chuyển sang PREDICTING sau 0,5 s không thấy và LOST sau 3 s. Trong lúc PREDICTING, robot tiếp tục bám theo vị trí dự đoán, thường đủ để quay lại thấy người.
- Bộ lọc chỉ được cập nhật khi có phép đo. Timer 30 Hz xuất bản trạng thái *ngoại suy* tới thời điểm hiện tại (`predicted()` không thay đổi bộ lọc), để phép đo đến trễ không bị coi là "quá khứ".

### 2.5. Điều khiển: 2 PID + máy trạng thái

- Đổi vị trí người sang frame `base_footprint`, ra khoảng cách `d` và góc lệch `θ`.
- `ω = PID(θ)` để giữ người ở giữa khung hình; `v = PID(d − 1,0 m)` để giữ khoảng cách.
- `v` giảm tuyến tính về 0 khi `|θ|` tăng từ 0,35 lên 0,9 rad: quay về phía người trước rồi mới tiến, tránh đẩy người ra khỏi FOV.
- Giới hạn: `v` ∈ [−0,15; 0,45] m/s, `|ω|` ≤ 1,5 rad/s. **Gia tốc dài ≤ 0,8 m/s²**, vì URDF ghi rõ robot chổng đầu khi tăng tốc quá khoảng 1,2–1,6 m/s².
- PID có chống bão hoà tích phân và lọc thông thấp khâu D (sai số đo từ camera nhảy theo từng khung).
- Máy trạng thái: **FOLLOW** khi tracker báo TRACKING/PREDICTING. **SEARCH** khi LOST: quay tại chỗ 0,6 rad/s về phía thấy người lần cuối, tối đa 15 s. **IDLE** khi chưa từng thấy người hoặc tìm quá thời gian.
- Chỉnh PID khi đang chạy: `ros2 param set /person_follower angular_kp 2.5`. Tắt bám để lái tay: `ros2 param set /person_follower enabled false`.

### 2.6. Đánh giá: vị trí thật của actor

**Vấn đề:** Gazebo Harmonic **không publish pose của actor** chạy theo `<script><trajectory>`. Đã kiểm tra: actor `person` không có trong `/world/tracking_world/pose/info` lẫn `dynamic_pose/info`. Pose của loại actor này chỉ được tính ở phía render (`SceneManager`), không ghi vào ECM.

**Cách giải:** `actor_trajectory.py` đọc waypoint từ file world và nội suy **giống hệt Gazebo**. Code tương ứng đã đọc trong gz-common5 `Animation.cc`, gz-math7 `Spline.cc` và gz-sim8 `SceneManager.cc`:
- Tìm 2 keyframe kề nhau; tham số `s = (t − t₁)/(t₂ − t₁)` tuyến tính theo thời gian.
- Vị trí nội suy bằng spline Hermite bậc 3, tiếp tuyến kiểu Catmull-Rom nhân `(1 − tension)`.
- Với `tension="1"` thì tiếp tuyến bằng 0: **actor đi thẳng giữa 2 waypoint, nhưng vận tốc theo dạng smoothstep** `3s² − 2s³` (bằng 0 tại mỗi waypoint, lớn nhất 1,5 lần vận tốc trung bình ở giữa đoạn). Nếu coi là chuyển động đều thì sai tới khoảng 0,28 m trên đoạn 3 m.
- Trước `delay_start` thì đứng ở waypoint đầu; `loop` thì quay vòng theo chu kỳ.

Vì vậy world đặt `tension="1"` để quỹ đạo là các đoạn thẳng, dễ hình dung.

Vị trí thật được đổi sang `odom` bằng tham số `odom_origin` (robot spawn ở gốc nên là `[0, 0, 0]`). Cách này bỏ qua độ trôi của odometry, chấp nhận được vì mô phỏng chạy trên nền phẳng, bánh bám tốt.

## 3. Nhật ký chạy thử

Máy: laptop Ryzen 7 5800H, RAM WSL khoảng 3,8 GB, ROS 2 Jazzy + Gazebo Harmonic 8.15. Chạy `gui:=false rviz:=false`. Mục 3.1–3.7 chạy thẳng trên WSL2 (workspace thử nghiệm riêng, đã xoá); mục 3.8 chạy trong Docker, đây là cách chạy chính thức.

### 3.1. Xuất model: pip cài nhầm PyTorch bản CUDA

- Ubuntu thiếu `python3-venv` (cài cần sudo) → dùng `pip install --target <thư mục tạm>` thay venv.
- Lần đầu `pip install --target ... ultralytics` bị treo hơn 5 phút: pip không thấy bản torch CPU vừa cài trong `--target`, nên đi resolve lại và tải torch bản CUDA từ PyPI (vài GB). **Sửa:** cài `ultralytics --no-deps` và tự liệt kê các phụ thuộc còn lại. Sau khi sửa, export xong trong khoảng 5 phút; đầu ra `(1, 84, 2100)`, đúng định dạng YOLOv8.

### 3.2. Robot đứng yên: kiểm tra phát hiện và vị trí thật

`follow:=false`, robot đứng ở gốc nhìn theo +x, chạy khoảng 200 s mô phỏng (khoảng 6 vòng). Sai số ước lượng (trung vị) chia theo pha của quỹ đạo:

| Pha (s) | Vị trí người | Trong FOV | Thời gian TRACKING | Sai số trung vị | Lệch TB (x, y) |
|---|---|---|---|---|---|
| 0–8 | cạnh dưới, x: 2 → 5 | 100% | 86–95% | 0,05–0,13 m | (+0,04..+0,12; ≈0) |
| 8–14 | cạnh phải, y: 0 → 2 | 100% | 88% | 0,08–0,10 m | (−0,05; ≈0) |
| 14–28 | cạnh trên + nửa cạnh trái | 0–58% | 0–69% | – | – |
| 30–34 | cạnh trái, y: 0,6 → 0 | 100% | 98–100% | 0,08–0,12 m | (≈0; −0,05) |

Kết luận:
- YOLOv8n phát hiện tốt mesh người của Gazebo ở khoảng cách 2–5,8 m.
- **Công thức vị trí thật đúng.** Sai số trung vị chỉ 0,05–0,13 m ở mọi pha có người trong FOV, kể cả giữa các đoạn thẳng, nơi smoothstep và chuyển động đều lệch nhau nhiều nhất.
- Lệch theo phương nhìn khoảng +0,05..+0,1 m: có thể tinh chỉnh tham số `surface_to_center`.
- Khi người ra khỏi FOV 60° (pha 14–28 s), robot đứng yên nên không thấy. Đây chính là lý do cần bộ điều khiển quay theo người.

### 3.3. Hiệu năng lần chạy đầu

| Đại lượng | Đo được |
|---|---|
| YOLOv8n 320×320, chạy riêng (không có Gazebo) | 55 ms (1 luồng), 35 ms (2 luồng), 28 ms (4 luồng) |
| YOLOv8n khi chạy cùng Gazebo, 2 luồng | 80–130 ms, khoảng 10 khung/s |
| Real-time factor (gui:=false) | **0,37–0,47** |
| `/clock` | khoảng 640 tin/s (bước vật lý 1 ms × RTF) |
| CPU | gz sim khoảng 140–190%, person_detector khoảng 135–180%, mỗi node Python còn lại 35–60% |

Nhận xét:
- YOLO chậm hơn kỳ vọng (YOLOv8n 320 thường khoảng 10–20 ms trên CPU cỡ này). Có thể do laptop không ở chế độ hiệu năng cao (xem README). Đã tăng `num_threads` lên 4.
- **Mọi node dùng thời gian mô phỏng**, nên RTF thấp chỉ làm mô phỏng chạy chậm, không làm sai điều khiển.
- RTF thấp ở lần này phần lớn do lỗi chờ TF trong tracker (mục 3.6). Sau khi sửa, RTF lên khoảng 1,0.

### 3.4. Tắt launch bị lỗi `RCLError`

Khi Ctrl+C, các node in traceback `RCLError: failed to initialize wait set: the given context is not valid`. rclpy tự shutdown context khi nhận SIGINT; nếu lúc đó executor đang tạo wait set thì ném `RCLError` thay vì `ExternalShutdownException`. **Sửa:** hàm `run_node()` trong `ros_utils.py` bỏ qua lỗi này khi context đã shutdown, nhưng vẫn ném lỗi thật.

Ctrl+C trong terminal gửi SIGINT cho **cả nhóm tiến trình**, sau đó launch gửi thêm một lần nữa. Lần thứ hai có thể ngắt node đang dọn dẹp, nên launch báo `process has died ... exit code -2`. Đây là hành vi bình thường của ROS 2: `robot_state_publisher` (C++) cũng báo y hệt. Evaluator vì vậy ghi file tổng kết **định kỳ** (mỗi 15 s), không chỉ ghi lúc tắt.

### 3.5. Lần bám đầu tiên: mất dấu ngay khi xuất phát (camera quá thấp)

Robot bám ổn định sau khoảng 16 s, nhưng giai đoạn đầu mất dấu: tracker chỉ nhận **một** phát hiện lúc t = 0,35 s, sau đó không ghép thêm được phát hiện nào dù người đi thẳng phía trước, cách 1,2–2,4 m. Track chuyển sang LOST, robot quay tại chỗ gần 360° để tìm. Khoảng cách tới người tăng tới 4,8 m.

**Nguyên nhân:** camera cao **0,153 m** so với mặt đất (0,068 + 0,063 + 0,022 m theo URDF), FOV dọc khoảng 45°. Ở khoảng cách d, mép trên khung hình chỉ ở độ cao `0,15 + 0,41·d` m. Ở 1,35 m chỉ thấy tới khoảng 0,7 m, tức là **chỉ thấy chân**. YOLO vẫn phát hiện được người, nhưng vùng "thân người" (40% giữa bbox) rơi vào **khe giữa hai chân**, đọc ra độ sâu của nền phía sau. Phép đo lệch xa nên bị cổng Mahalanobis loại bỏ.

![Ảnh /tracking/debug_image: người cách 0,88 m, camera chỉ thấy chân; YOLO vẫn phát hiện (0,87)](hinh/bam_nguoi_chi_thay_chan.png)

**Sửa:**
- `estimate_depth`: lấy vùng rộng hơn (50% giữa, 10–90% chiều cao) và bắt đầu từ **phân vị 20%** thay vì trung vị. Người luôn là vật gần nhất trong bbox, còn nền ở xa hơn. Thêm test `test_estimate_depth_legs_only` dựng lại đúng tình huống này.
- Tracker: đang PREDICTING mà có phát hiện cách vị trí dự đoán dưới 1,5 m thì **bắt lại** (khởi tạo lại track tại đó, giữ vận tốc) thay vì chờ tới LOST.

Sau khi sửa: hết mất dấu lúc xuất phát, sai số lớn nhất của ước lượng giảm từ 1,04 m xuống 0,41 m.

### 3.6. Có lúc mất 30 s mới bắt được người (TF bị chặn)

Một lần chạy khác, tracker liên tục cảnh báo `Lookup would require extrapolation into the future`: TF mới nhất trong buffer cũ hơn stamp của ảnh **1–1,5 s**.

**Nguyên nhân:** trong ROS 2 Jazzy, `TransformListener` mặc định `spin_thread=False`, nên callback `/tf` chạy **chung luồng** với callback phát hiện. Tracker gọi `lookup_transform(..., timeout=0,1 s)` trong callback. Khi chờ như vậy, TF mới không thể đến được, nên lần tra nào cần TF mới cũng chờ hết 0,1 s rồi thất bại (hai lần mỗi khung). Node ngày càng tụt lại, cộng thêm việc phải xử lý `/clock` ở hàng trăm tin/giây.

**Sửa:** không chờ trong callback nữa. Phát hiện được đưa vào hàng đợi; mỗi khi có phát hiện mới và ở mỗi chu kỳ timer, tracker kiểm tra `can_transform` (không timeout). Có TF thì xử lý theo đúng thứ tự thời gian; chờ quá `max_tf_wait` = 0,5 s thì bỏ.

Sau khi sửa: không còn cảnh báo TF nào, người được bắt từ t = 0,5 s, và **RTF tăng từ khoảng 0,4–0,6 lên khoảng 1,0**.

> Ghi chú cho người chạy test bằng script: trong script bash không bật job control (`set -m`), tiến trình chạy nền bằng `&` bị đặt **bỏ qua SIGINT**, nên `kill -INT` không tắt được `ros2 launch`. Lỗi này nằm ở script test, không phải ở code.

### 3.7. Kết quả cuối (19/11/2026)

`ros2 launch da_cdt_tracking tracking.launch.py gui:=false rviz:=false`, 158 s mô phỏng (khoảng 4,6 vòng quỹ đạo), tham số mặc định trong `config/tracking.yaml`:

| Chỉ số | Giá trị |
|---|---|
| Thời gian TRACKING / PREDICTING / LOST | **100% / 0% / 0%** |
| Người nằm trong FOV camera | **100%** |
| Sai số ước lượng vị trí (Kalman so với thật) | RMSE **0,14 m**, lớn nhất 0,30 m |
| Sai số ước lượng vận tốc | RMSE 0,23 m/s |
| Khoảng cách tới người (mong muốn 1,00 m) | trung bình 1,33 m, RMSE sai số 0,44 m, nhỏ nhất 0,93 m |
| Khoảng cách, chế độ xác lập (sau 16 s) | dao động 0,94–1,64 m, trung bình khoảng 1,27 m |
| Góc lệch trung bình | 4,7° (lớn nhất khoảng 16°, FOV ±30°) |
| RTF | khoảng 1,0 |
| YOLO | khoảng 11 khung/s (thời gian thực), 24–100 ms mỗi khung tuỳ tải CPU |

![Quỹ đạo người và robot](hinh/bam_nguoi_quy_dao.png)

![Sai số ước lượng, khoảng cách và góc lệch](hinh/bam_nguoi_sai_so.png)

Nhận xét:
- Robot cắt góc ở phía trong hình vuông, đúng kiểu "đi theo sau" của bộ điều khiển hướng về vị trí người.
- **Khoảng cách dao động có chu kỳ 1,0–1,6 m, đỉnh ở giữa mỗi cạnh.** Nguyên nhân chính nằm ở quỹ đạo, không ở PID. Actor đi theo profile smoothstep nên vận tốc đỉnh là 1,5 × 0,4 = **0,6 m/s**, vượt `max_linear` = 0,45 m/s của robot. Robot chỉ đuổi kịp khi người chậm lại và dừng ở góc. Muốn đánh giá riêng PID cho công bằng: giảm vận tốc actor (vd. đi mỗi cạnh trong 11 s, đỉnh khoảng 0,41 m/s), hoặc tăng `max_linear` nếu động cơ thật cho phép.
- Sai số ước lượng nằm trong khoảng 0,05–0,30 m và không trôi theo thời gian.

### 3.8. Chuyển sang chạy hoàn toàn trong Docker

Các lần thử ở mục 3.1–3.7 chạy thẳng trên WSL của máy phát triển, có cài `onnxruntime` vào `~/.local`. Cách đó không đạt yêu cầu của nhóm: **máy khác kéo repo về phải chạy được ngay qua Docker, không cài gì lên máy**. Đã gỡ toàn bộ những gì cài trong WSL và chuyển sang Docker:

- `docker/Dockerfile`: cài `vision_msgs`, `cv_bridge`, `tf2_geometry_msgs`, `matplotlib`, `pytest` và **`onnxruntime==1.32.0`** (ghim bản đã kiểm tra, `--no-deps` để giữ numpy 1.26 của Ubuntu). Đồng thời **tải sẵn mesh người đi bộ** từ Gazebo Fuel vào image, để container mới không phải tải lại lúc chạy.
- `docker-compose.yml`: mount thêm `da_cdt_tracking`, và mount `./tracking_logs` ra thư mục đồ án để giữ log CSV.
- `setup_windows.bat` giữ nguyên như cũ, **không** cài phụ thuộc của phần bám người.

Kết quả chạy trong container (`docker compose up -d --build --wait`, sau đó `ros2 launch da_cdt_tracking tracking.launch.py gui:=false rviz:=false`, 119 s mô phỏng):

| Chỉ số | Giá trị |
|---|---|
| Build package khi container khởi động | `da_cdt_robot_description` + `da_cdt_tracking` OK |
| Unit test | 14/14 qua |
| YOLOv8n | **18–20 ms** mỗi khung, khoảng 12 khung/s (nhanh hơn chạy thẳng trên WSL: 24–100 ms) |
| RTF | khoảng 1,0 |
| Tải từ Fuel lúc chạy | không (đã có sẵn trong image) |
| TRACKING / người trong FOV | 99,9% / 100% |
| Sai số ước lượng vị trí | RMSE 0,14 m, lớn nhất 0,33 m |
| Tắt bằng SIGINT (như Ctrl+C) | launch tắt sau 5–6 s, mọi node `finished cleanly` |

Sửa thêm khi chạy trong Docker: Ctrl+C gửi SIGINT lần thứ hai đúng lúc node đang dọn dẹp, gây traceback `KeyboardInterrupt` (kết quả vẫn ghi đủ). `run_node()` giờ bỏ qua SIGINT trong lúc dọn dẹp; nếu node bị treo, launch vẫn gửi SIGTERM/SIGKILL sau 5 s.

### 3.9. Chế độ có cửa sổ (Gazebo GUI + RViz2) trong Docker

Khi viết hướng dẫn xem người trong README, chạy thử `tracking.launch.py` với cửa sổ (trước đó chỉ chạy `gui:=false rviz:=false`) và phát hiện 2 lỗi:

1. **RViz2 không được mở.** `tracking.launch.py` include `gazebo.launch.py` với `rviz:=false` để tắt RViz mặc định bên đó. Trong ROS 2, tham số truyền cho `IncludeLaunchDescription` **rò ra ngoài** và ghi đè luôn tham số `rviz` của file cha. **Sửa:** bọc include trong `GroupAction(scoped=True)`.
2. **`rqt_image_view` và `ros2 topic hz` không nhận được `/tracking/debug_image`.** Detector publish ảnh debug với QoS *best effort*, còn hai công cụ này đăng ký *reliable*, nên không khớp. **Sửa:** publisher dùng *reliable*, depth 1 (tương thích cả RViz2 best effort lẫn subscriber reliable).

Lần đầu chạy sau khi container vừa tạo lại, cửa sổ Gazebo báo `Failed to create OpenGL context` và launch dừng; chạy lại thì bình thường (`glxinfo -B` trong container: D3D12, RTX 3060). Lỗi tạm thời này đã có trong mục *Sự cố thường gặp* của README.

Đã kiểm tra trong container với cửa sổ: đủ các node (cả `/rviz`), `/tracking/status` = `TRACKING`, `/tracking/follower_state` = `FOLLOW`, vị trí ước lượng (2,06; 0,08) so với thật (2,00; 0,00), `ros2 param set /person_follower desired_distance` có tác dụng khi đang chạy, RTF khoảng 0,8.

### 3.10. Kiểm thử

- `python3 -m pytest test -q`: **14 test qua** (PID, Kalman, quỹ đạo actor so với công thức Gazebo, độ sâu kể cả trường hợp chỉ thấy chân, letterbox/NMS của YOLO).
- `flake8 --select F,E9,E501 --max-line-length 99`: không lỗi.

## 4. Việc còn lại / hướng phát triển

- **Chỉnh PID** dựa trên log: `scripts/plot_tracking_log.py` vẽ quỹ đạo, sai số khoảng cách, góc lệch và lệnh điều khiển. Trước đó nên giảm vận tốc đỉnh của actor xuống dưới `max_linear` (xem 3.7), để sai số khoảng cách phản ánh đúng PID.
- **Thêm kịch bản thử**: người đi zig-zag, dừng đột ngột, quay đầu đi về phía robot (kiểm tra `stop_distance` và lùi), người đi ra khỏi FOV nhanh (kiểm tra PREDICTING/SEARCH).
- **Feedforward vận tốc người**: Kalman đã ước lượng vận tốc người, có thể cộng vào `v` để giảm sai số khoảng cách khi người đi đều. Ngoài phạm vi "chỉ PID" của yêu cầu hiện tại.
- **Nhiều người / người lạ đi ngang**: hiện chỉ dùng cổng Mahalanobis + người gần nhất. Có thể thêm ByteTrack hoặc đặc trưng ngoại hình (re-ID) để giữ đúng người.
- **Né vật cản**: `depthimage_to_laserscan` + Nav2, hoặc luật đơn giản dựa trên ảnh độ sâu.
- **Robot thật**: driver động cơ phải tự dừng khi không nhận `/cmd_vel` quá vài trăm ms (node không gửi được lệnh dừng nếu bị tắt đột ngột). Ảnh độ sâu của Astra thật là `16UC1` (mm), `person_detector` đã tự đổi sang mét.
- **Hiệu năng**: các node Python dùng sim time phải xử lý `/clock` ở tần số vài trăm Hz (bước vật lý 1 ms). Nếu cần giảm tải: thử bước vật lý 2 ms cho world bám người (phải kiểm tra lại động lực học), hoặc chạy YOLO bằng GPU (onnxruntime-gpu).
