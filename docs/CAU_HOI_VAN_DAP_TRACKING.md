# 81 câu hỏi vấn đáp: Bám người bằng camera RGB-D (`da_cdt_tracking`)

Phần tiếp theo của [CAU_HOI_VAN_DAP.md](CAU_HOI_VAN_DAP.md), đánh số từ câu 101. Cách dùng như cũ: tự trả lời thành tiếng trước, rồi bấm **Đáp án** để đối chiếu. Dấu ★ là câu khó, hoặc câu hội đồng dễ hỏi xoáy.

Số liệu đo lấy từ [BAM_DOI_TUONG.md](BAM_DOI_TUONG.md), tham số lấy từ `config/tracking.yaml` và mã nguồn. Các con số còn lại là phép tính từ tham số, không phải số đo.

> Câu 3, 94, 96 và 100 trong bộ câu hỏi cũ được viết khi chưa có package này (ghi là repo chưa có node bám đối tượng). Khi trả lời về phần bám người, dùng đáp án trong file này.

## I. Tổng quan phần bám người

**Câu 101.** Trình bày phần bám người trong một phút.

<details><summary>Đáp án</summary>

Robot dùng camera RGB-D để bám theo một người đi bộ và giữ khoảng cách 1 m. YOLOv8n tìm người trên ảnh màu, ảnh độ sâu cho khoảng cách, từ đó có vị trí 3D. Bộ lọc Kalman ước lượng vị trí và vận tốc người trong frame `odom`. Hai bộ PID tính `v` và `ω` rồi phát `/cmd_vel`. Một node riêng so ước lượng với vị trí thật và ghi CSV.

</details>

**Câu 102.** Package có mấy node? Mỗi node nhận gì, phát gì?

<details><summary>Đáp án</summary>

Bốn node:

| Node | Vào | Ra |
|---|---|---|
| `person_detector` | ảnh màu, ảnh depth, `camera_info` | `/tracking/detections`, `/tracking/debug_image` |
| `target_tracker` | `/tracking/detections`, TF | `/tracking/target`, `/tracking/status`, `/tracking/markers` |
| `person_follower` | `/tracking/target`, `/tracking/status`, TF | `/cmd_vel`, `/tracking/follower_state` |
| `tracking_evaluator` | target, status, `/odom`, `/cmd_vel`, file world | `/tracking/ground_truth`, marker, CSV |

</details>

**Câu 103.** Vì sao tách thành nhiều node thay vì viết một node duy nhất?

<details><summary>Đáp án</summary>

Mỗi khâu chạy ở nhịp riêng: YOLO khoảng 11–12 khung/s, tracker phát 30 Hz, điều khiển 20 Hz. Tách ra thì YOLO chậm không chặn vòng điều khiển, thay được từng khâu, và xem được dữ liệu trung gian qua topic để gỡ lỗi. Đổi lại có thêm độ trễ truyền tin và phải xử lý đồng bộ thời gian.

</details>

**Câu 104.** Vì sao tạo package mới mà không viết vào `da_cdt_robot_description`?

<details><summary>Đáp án</summary>

Package mô tả robot đã ổn định và có quy trình xuất lại từ SolidWorks, trộn code điều khiển vào sẽ khó bảo trì. `tracking.launch.py` chỉ include lại `gazebo.launch.py`, truyền world mới và tắt RViz2 mặc định.

</details>

**Câu 105.** Vì sao PID, Kalman, hậu xử lý YOLO nằm ở module riêng không phụ thuộc ROS?

<details><summary>Đáp án</summary>

Để kiểm thử bằng `pytest` mà không cần chạy Gazebo hay ROS. Node ROS chỉ là lớp vỏ: nhận tin, gọi hàm, phát tin. Hiện có 14 test trong `test/test_core.py`.

</details>

**Câu 106.** Hệ thống này là vòng kín hay vòng hở? Tín hiệu phản hồi là gì?

<details><summary>Đáp án</summary>

Vòng kín. Đại lượng điều khiển là khoảng cách và góc lệch tới người; phản hồi đến từ camera (qua tracker) và TF của robot. Robot di chuyển làm ảnh thay đổi, ảnh lại quyết định lệnh tiếp theo.

</details>

## J. Phát hiện người bằng YOLOv8n

**Câu 107.** YOLO là gì? Khác bộ phát hiện hai giai đoạn như Faster R-CNN ở điểm nào?

<details><summary>Đáp án</summary>

YOLO dự đoán hộp và lớp của mọi vật trong một lần chạy mạng. Faster R-CNN đề xuất vùng trước rồi mới phân loại từng vùng. YOLO nhanh hơn nên hợp với xử lý thời gian thực trên robot.

</details>

**Câu 108.** Vì sao chọn bản `n` (nano)?

<details><summary>Đáp án</summary>

Đây là bản nhỏ nhất của YOLOv8, file ONNX khoảng 12 MB, chạy được trên CPU trong khi Gazebo cũng dùng nhiều CPU. Bản lớn hơn chính xác hơn nhưng chậm hơn. Ở đây chỉ cần nhận một người khá lớn trong khung hình nên bản `n` đủ dùng.

</details>

**Câu 109.** ★ Nhóm có tự huấn luyện mô hình không?

<details><summary>Đáp án</summary>

Không. Nhóm dùng trọng số có sẵn, đã huấn luyện trên COCO (80 lớp), chỉ giữ lớp 0 là `person`. Nên nói thẳng điều này. Phần nhóm tự làm là tiền/hậu xử lý, lấy toạ độ 3D, ước lượng, điều khiển và đánh giá.

</details>

**Câu 110.** ONNX là gì? Vì sao không chạy thẳng bằng thư viện `ultralytics`?

<details><summary>Đáp án</summary>

ONNX là định dạng mô hình trung gian, chạy được mà không cần framework huấn luyện. Cài `ultralytics` kéo theo PyTorch (vài GB) và numpy 2.x, làm hỏng `cv_bridge` và các gói ROS đang dùng numpy 1.26. `onnxruntime` chỉ khoảng 15 MB. OpenCV DNN cũng bị loại vì bản 4.6 của Ubuntu 24.04 đọc YOLOv8 không ổn định.

</details>

**Câu 111.** ★ Đầu ra của mạng có kích thước `(1, 84, 2100)`. Giải thích từng con số.

<details><summary>Đáp án</summary>

1 là số ảnh. 84 = 4 toạ độ hộp (cx, cy, w, h) + 80 điểm lớp COCO. 2100 là số ô dự đoán ở ba mức bước 8, 16, 32 trên ảnh 320 × 320: 40² + 20² + 10² = 1600 + 400 + 100. YOLOv8 không có điểm objectness riêng như YOLOv5.

</details>

**Câu 112.** Letterbox là gì? Với ảnh 320 × 240 thì kết quả ra sao?

<details><summary>Đáp án</summary>

Co ảnh giữ nguyên tỉ lệ rồi đệm xám (114) cho thành hình vuông, để vật không bị méo. Ảnh 320 × 240 đưa vào khung 320 × 320 có tỉ lệ co bằng 1, đệm 40 pixel ở trên và 40 pixel ở dưới. Hậu xử lý phải trừ phần đệm và chia tỉ lệ để về pixel ảnh gốc.

</details>

**Câu 113.** Trước khi đưa vào mạng, ảnh được biến đổi thế nào?

<details><summary>Đáp án</summary>

Letterbox → đổi BGR sang RGB → đổi trục từ H×W×C sang C×H×W → thêm chiều batch → đổi sang `float32` và chia 255 để về khoảng [0, 1].

</details>

**Câu 114.** ★ NMS dùng để làm gì? Tính IoU của hai hộp trong unit test.

<details><summary>Đáp án</summary>

Một người thường sinh nhiều hộp chồng nhau. NMS giữ hộp điểm cao nhất, bỏ các hộp có IoU với nó vượt 0,5. Trong test, hai hộp (cx, cy, w, h) là (100, 140, 40, 120) và (102, 141, 40, 118): phần giao 38 × 118 = 4484, phần hợp 4800 + 4720 − 4484 = 5036, nên IoU ≈ 0,89 và hộp điểm thấp bị bỏ.

</details>

**Câu 115.** Ngưỡng tin cậy đang là 0,4. Tăng hoặc giảm thì sao?

<details><summary>Đáp án</summary>

Tăng thì ít báo nhầm nhưng dễ bỏ sót người, nhất là khi chỉ thấy chân. Giảm thì ngược lại. Báo nhầm ở xa vị trí dự đoán còn được cổng Mahalanobis phía sau loại bớt. Giá trị 0,4 là chọn ban đầu, nhóm chưa khảo sát có hệ thống.

</details>

**Câu 116.** YOLO chạy nhanh bao nhiêu? `max_rate` để làm gì?

<details><summary>Đáp án</summary>

Trong Docker: 18–20 ms mỗi khung, khoảng 12 khung/s. Chạy thẳng trên WSL: 24–100 ms tuỳ tải CPU. `max_rate = 15` bỏ bớt khung để không chiếm hết CPU của Gazebo. Giới hạn này tính theo thời gian thực (`time.monotonic`), không theo thời gian mô phỏng, vì mục đích là giới hạn tải CPU.

</details>

**Câu 117.** ★ Suy luận chỉ mất 20 ms, sao không đạt 50 khung/s?

<details><summary>Đáp án</summary>

Camera cấu hình 30 Hz và thực tế thường thấp hơn, `max_rate` chặn ở 15 Hz. Khung đến sớm hơn 1/15 s kể từ lần chạy trước bị bỏ, nên với ảnh đến theo từng nhịp rời rạc thì tốc độ thật rơi xuống dưới 15, đo được khoảng 12.

</details>

## K. Từ hộp 2D ra toạ độ 3D

**Câu 118.** Ảnh màu và ảnh depth được ghép với nhau thế nào?

<details><summary>Đáp án</summary>

`ApproximateTimeSynchronizer` ghép hai ảnh có dấu thời gian lệch không quá 0,02 s. Mức này nhỏ hơn chu kỳ khung 33 ms nên không ghép nhầm sang khung kế tiếp. Trong Gazebo hai ảnh sinh từ cùng một cảm biến. Với Astra thật hai luồng có thể lệch nhau, khi đó phải xem lại `slop`.

</details>

**Câu 119.** Vì sao không lấy luôn độ sâu tại tâm hộp?

<details><summary>Đáp án</summary>

Một điểm ảnh có thể rơi vào nền, khe giữa hai chân, hoặc không có giá trị hợp lệ. Dùng thống kê trên cả vùng thì bền hơn nhiều.

</details>

**Câu 120.** Trình bày thuật toán `estimate_depth`.

<details><summary>Đáp án</summary>

(1) Lấy 50% giữa theo bề ngang, từ 10% đến 90% chiều cao hộp. (2) Bỏ NaN, vô cực và giá trị ngoài 0,1–8 m; còn dưới 10 điểm thì trả `None`. (3) Lấy phân vị 20% làm mốc z₀. (4) Lấy trung vị các điểm cách z₀ dưới 0,3 m.

</details>

**Câu 121.** ★ Vì sao dùng phân vị 20% mà không dùng trung vị cả vùng?

<details><summary>Đáp án</summary>

Người là vật gần nhất trong hộp, nhưng nền có thể chiếm quá nửa số điểm, khi đó trung vị rơi vào nền. Phân vị 20% nghiêng về phía gần nên vẫn trúng người, và không nhạy với vài điểm nhiễu như giá trị nhỏ nhất. Sau đó lấy trung vị quanh mốc để ra giá trị ổn định.

</details>

**Câu 122.** ★ Khi nào thuật toán lấy độ sâu này cho kết quả sai?

<details><summary>Đáp án</summary>

Khi có vật che phía trước chiếm hơn khoảng 20% vùng lấy mẫu: phân vị rơi vào vật che và robot tưởng người ở gần hơn. Cũng sai khi người chiếm dưới 20% vùng. World hiện không có vật che nên chưa kiểm tra tình huống này. Cách cải thiện: dùng mạng phân đoạn để chỉ lấy điểm thuộc người.

</details>

**Câu 123.** ★ Robot ở sát người thì camera thấy gì? Tính ra con số.

<details><summary>Đáp án</summary>

Camera cao 0,153 m, nhìn ngang, nửa góc nhìn dọc khoảng 23,4°. Mép trên khung hình ở cách camera d mét có độ cao 0,153 + 0,433·d. Ở d = 1 m chỉ thấy tới khoảng 0,59 m, tức là chỉ thấy chân. Muốn thấy trọn người cao 1,8 m phải đứng cách khoảng 3,8 m.

</details>

**Câu 124.** `surface_to_center = 0,12` m là gì?

<details><summary>Đáp án</summary>

Depth đo tới bề mặt quần áo, còn ta cần vị trí tâm người. Điểm 3D được đẩy ra xa thêm 0,12 m dọc tia nhìn. Khi robot đứng yên, đo thấy ước lượng lệch theo phương nhìn khoảng +0,05 đến +0,1 m, nên tham số này còn tinh chỉnh được.

</details>

**Câu 125.** ★ Người có tâm hộp ở cột u = 200, độ sâu 2 m. Người ở đâu so với robot?

<details><summary>Đáp án</summary>

X = (200 − 160)·2/277 ≈ 0,29 m sang phải, Z = 2 m ra trước. Camera nằm trước `base_footprint` khoảng 0,083 m, nên người ở x ≈ 2,08 m, y ≈ −0,29 m, góc lệch khoảng −7,9° (bên phải). Phép tính này chưa cộng 0,12 m bù tâm người.

</details>

**Câu 126.** ★ Code lấy điểm ở 40% chiều cao hộp để chiếu ngược. Chọn 40% hay 60% có ảnh hưởng nhiều không?

<details><summary>Đáp án</summary>

Gần như không. Camera nhìn ngang và tracker bỏ trục z, chỉ dùng x, y trên mặt phẳng. Toạ độ hàng v chủ yếu ảnh hưởng độ cao Y, và ảnh hưởng rất nhỏ đến phép bù 0,12 m.

</details>

**Câu 127.** Chuyển sang Astra thật thì `person_detector` có phải sửa gì không?

<details><summary>Đáp án</summary>

Đơn vị depth đã được xử lý: nếu ảnh là `16UC1` (mm) thì tự chia 1000. Còn phải bật đăng ký ảnh depth về ảnh màu, dùng `camera_info` hiệu chuẩn thật, kiểm tra độ lệch thời gian hai ảnh và chấp nhận nhiễu, vùng mất dữ liệu mà mô phỏng không có.

</details>

## L. Bộ lọc Kalman và ghép dữ liệu

**Câu 128.** Đã có vị trí từ camera, sao còn cần bộ lọc Kalman?

<details><summary>Đáp án</summary>

Phép đo có nhiễu, rời rạc (khoảng 12 lần/s) và có lúc mất. Kalman làm mượt vị trí, suy ra vận tốc dù không đo trực tiếp, dự đoán khi mất người, và cho hiệp phương sai để biết một phát hiện mới có hợp lý không.

</details>

**Câu 129.** Viết vector trạng thái và mô hình của bộ lọc.

<details><summary>Đáp án</summary>

x = [px, py, vx, vy]ᵀ. Mô hình vận tốc không đổi: p(k+1) = p + v·dt, v(k+1) = v + nhiễu. Đo được z = [px, py]ᵀ, nên H = [1 0 0 0; 0 1 0 0].

</details>

**Câu 130.** Viết các phương trình dự đoán và cập nhật.

<details><summary>Đáp án</summary>

Dự đoán: x⁻ = F·x; P⁻ = F·P·Fᵀ + Q.

Cập nhật: y = z − H·x⁻; S = H·P⁻·Hᵀ + R; K = P⁻·Hᵀ·S⁻¹; x = x⁻ + K·y; P = (I − KH)·P⁻·(I − KH)ᵀ + K·R·Kᵀ.

</details>

**Câu 131.** ★ Công thức P = (I − KH)P ngắn hơn. Vì sao dùng dạng Joseph?

<details><summary>Đáp án</summary>

Về lý thuyết hai công thức bằng nhau khi K tối ưu. Khi tính số thực có làm tròn, dạng ngắn có thể làm P mất đối xứng hoặc mất xác định dương. Dạng Joseph là tổng của hai ma trận đối xứng nửa xác định dương nên bền hơn.

</details>

**Câu 132.** Người không đi với vận tốc không đổi. Vậy mô hình có sai không?

<details><summary>Đáp án</summary>

Mô hình chỉ là gần đúng trong khoảng thời gian ngắn giữa hai phép đo. Phần sai lệch được đưa vào nhiễu quá trình Q, coi gia tốc là nhiễu trắng có độ lệch chuẩn `sigma_a = 1,5 m/s²`. Nhờ vậy bộ lọc vẫn theo kịp khi người dừng hoặc rẽ.

</details>

**Câu 133.** ★ `sigma_a` lớn hay nhỏ thì khác nhau thế nào? Giá trị 1,5 có hợp lý không?

<details><summary>Đáp án</summary>

Lớn thì tin phép đo hơn: bám nhanh nhưng vận tốc nhiễu. Nhỏ thì mượt nhưng trễ khi người đổi hướng. Trong world này gia tốc lớn nhất của người khi đi thẳng chỉ khoảng 6 × 3/7,5² ≈ 0,32 m/s², nên 1,5 là khá rộng tay. Nó chừa dự phòng cho người thật, nhưng có thể góp phần làm RMSE vận tốc còn 0,23 m/s. Nên thử giá trị nhỏ hơn và đo lại.

</details>

**Câu 134.** Nhiễu đo R được đặt thế nào?

<details><summary>Đáp án</summary>

Độ lệch chuẩn = 0,08 + 0,03·d (m), tăng theo khoảng cách. Ở 2 m là 0,14 m, ở 5 m là 0,23 m. Các hệ số này chọn theo kinh nghiệm, chưa được nhận dạng từ dữ liệu. R coi nhiễu hai trục bằng nhau, thực tế nhiễu dọc tia nhìn và ngang tia nhìn khác nhau.

</details>

**Câu 135.** ★ Tính thử một bước cập nhật trên một trục: σ dự đoán 0,2 m, người cách 2 m, phép đo lệch dự đoán 0,3 m.

<details><summary>Đáp án</summary>

P = 0,04; R = 0,14² = 0,0196; S = 0,0596. K = 0,04/0,0596 ≈ 0,67. Vị trí được sửa 0,67 × 0,3 ≈ 0,20 m. P mới = (1 − 0,67)·0,04 ≈ 0,013, tức σ giảm từ 0,2 còn khoảng 0,115 m.

</details>

**Câu 136.** Vì sao ước lượng trong frame `odom` mà không trong frame camera?

<details><summary>Đáp án</summary>

Khi robot quay, toạ độ người trong frame camera thay đổi dù người đứng yên, nên mô hình vận tốc không đổi bị sai. Trong `odom`, người đứng yên thì toạ độ đứng yên. Đổi lại, kết quả phụ thuộc vào chất lượng odometry của robot.

</details>

**Câu 137.** ★ Odometry bị trôi dần thì việc bám có hỏng không?

<details><summary>Đáp án</summary>

Ít ảnh hưởng. Cả người và robot đều biểu diễn trong `odom`, bộ điều khiển chỉ dùng hiệu hai vị trí, nên phần trôi chậm gần như triệt tiêu. Chỉ trôi nhanh hoặc nhảy đột ngột trong vài giây bộ lọc còn nhớ mới gây lỗi. Trôi lại ảnh hưởng rõ đến số liệu đánh giá, vì vị trí thật tính theo world.

</details>

**Câu 138.** ★ Vì sao phải tra TF tại đúng thời điểm chụp ảnh? Tính thử sai số nếu bỏ qua.

<details><summary>Đáp án</summary>

Phát hiện đến trễ, trong lúc đó robot đã quay. Trễ 100 ms, robot quay 1,5 rad/s thì góc sai 0,15 rad; với người cách 2 m, vị trí lệch khoảng 0,3 m. Sai số này đủ làm hỏng ước lượng vận tốc.

</details>

**Câu 139.** Khoảng cách Mahalanobis là gì? Vì sao không dùng khoảng cách Euclid?

<details><summary>Đáp án</summary>

d² = yᵀ·S⁻¹·y: khoảng cách có tính đến độ bất định. Lệch 0,5 m là bất thường khi bộ lọc đang chắc chắn, nhưng bình thường khi vừa mất người 1 giây. Ngưỡng Euclid cố định không phân biệt được hai trường hợp này.

</details>

**Câu 140.** Ngưỡng 9,21 từ đâu ra?

<details><summary>Đáp án</summary>

Nếu mô hình đúng, d² theo phân phối chi bình phương 2 bậc tự do (đo x và y). Phân vị 99% là −2·ln(0,01) ≈ 9,21. Nghĩa là phép đo đúng bị loại nhầm khoảng 1%.

</details>

**Câu 141.** Có nhiều người trong khung hình thì robot chọn ai?

<details><summary>Đáp án</summary>

Chưa có track: chọn người gần robot nhất, trong vòng 6 m. Đã có track: chọn phát hiện có d² nhỏ nhất và dưới 9,21. Hệ thống chỉ giữ một track và không nhận dạng ngoại hình, nên hai người đi sát hoặc cắt qua nhau thì có thể bám nhầm.

</details>

**Câu 142.** TRACKING, PREDICTING và LOST khác nhau thế nào?

<details><summary>Đáp án</summary>

TRACKING: phép đo được ghép gần nhất cách đây không quá 0,5 s. PREDICTING: quá 0,5 s, vị trí suy ra từ vận tốc cuối. LOST: quá 3 s, xoá track. Mốc tính từ dấu thời gian của ảnh nên đã gồm cả độ trễ xử lý.

</details>

**Câu 143.** Vì sao cần cơ chế bắt lại với bán kính 1,5 m khi đã có cổng Mahalanobis?

<details><summary>Đáp án</summary>

Nếu track khởi tạo từ một phép đo sai mà các phát hiện tiếp theo vẫn đến đều, chúng bị cổng loại liên tục và track trôi đi cho tới LOST. Đây là lỗi đã gặp lúc chạy thử. Khi PREDICTING mà có người cách vị trí dự đoán dưới 1,5 m thì khởi tạo lại bộ lọc tại đó và giữ vận tốc cũ.

</details>

**Câu 144.** ★ Mất người hoàn toàn 2 giây rồi có một người khác xuất hiện thì sao?

<details><summary>Đáp án</summary>

Rất có thể bị nhận nhầm. Không có phép đo thì bộ lọc ngoại suy một bước dài, σ vị trí do nhiễu gia tốc là 1,5·dt²/2 = 3 m sau 2 s, nên cổng 99% rộng tới khoảng 9 m. Cổng lúc này gần như không loại ai. Muốn chặn phải thêm giới hạn khoảng cách cứng hoặc đặc trưng ngoại hình (re-ID).

</details>

**Câu 145.** ★ `predict()` và `predicted()` khác nhau thế nào? Vì sao cần cả hai?

<details><summary>Đáp án</summary>

`predict()` dời hẳn bộ lọc tới thời điểm mới. `predicted()` chỉ tính trạng thái ngoại suy rồi trả về, không đổi bộ lọc. Timer 30 Hz dùng `predicted()` để phát vị trí hiện tại. Nếu dùng `predict()`, bộ lọc đã chạy tới hiện tại và phép đo từ ảnh cũ hơn sẽ bị lệch thời gian.

</details>

**Câu 146.** ★ Nhóm từng mất 30 s mới bắt được người. Nguyên nhân và cách sửa?

<details><summary>Đáp án</summary>

Tracker gọi `lookup_transform` có chờ 0,1 s ngay trong callback. `TransformListener` mặc định nhận `/tf` trên cùng luồng, nên đang chờ thì TF mới không vào được: chờ là chắc chắn thất bại, node tụt lại 1–1,5 s. Sửa: đưa phát hiện vào hàng đợi, kiểm tra `can_transform` không chờ, có TF mới xử lý, quá 0,5 s thì bỏ. RTF cũng tăng từ khoảng 0,4–0,6 lên khoảng 1,0.

</details>

## M. Điều khiển bám: PID và máy trạng thái

**Câu 147.** Hai bộ PID điều khiển những gì?

<details><summary>Đáp án</summary>

ω = PID(θ), giữ người ở giữa khung hình (Kp = 2,0; Ki = 0; Kd = 0,15). v = PID(d − 1,0), giữ khoảng cách (Kp = 0,8; Ki = 0,05; Kd = 0,1). Trong đó d và θ là khoảng cách và góc lệch tới người, tính trong `base_footprint`.

</details>

**Câu 148.** ★ Robot ở (1; 1), hướng 90°, người ở (0; 3). Tính d, θ và lệnh điều khiển (chỉ xét khâu P).

<details><summary>Đáp án</summary>

Hiệu vị trí: (−1; 2). Trong frame robot: dx = 2, dy = 1. d ≈ 2,24 m, θ = atan2(1, 2) ≈ 0,464 rad (26,6°, bên trái). ω = 2 × 0,464 ≈ 0,93 rad/s. v = 0,8 × 1,24 ≈ 0,99, kẹp còn 0,45. Hệ số giảm k = (0,9 − 0,464)/0,55 ≈ 0,79, nên v ≈ 0,36 m/s. Đây là lệnh đích, còn phải qua giới hạn gia tốc.

</details>

**Câu 149.** Vì sao phải giảm `v` khi góc lệch lớn?

<details><summary>Đáp án</summary>

Góc nhìn ngang chỉ ±30°, vừa lệch nhiều vừa tiến thì người dễ ra khỏi khung hình. Hệ số k bằng 1 khi |θ| ≤ 0,35 rad (20°), giảm tuyến tính về 0 tại 0,9 rad (52°). Robot quay về phía người trước rồi mới tiến.

</details>

**Câu 150.** Khâu I và D ở đây có vai trò gì? Vì sao PID góc có Ki = 0?

<details><summary>Đáp án</summary>

I khử sai số xác lập, D giảm vọt lố. Đối tượng góc đã có khâu tích phân tự nhiên (ω tích phân thành góc), nên người đứng yên thì khâu P đã đủ đưa góc lệch về 0. Khi người liên tục đi ngang thì vẫn còn một góc trễ nhỏ, đo được trung bình 4,7°.

</details>

**Câu 151.** ★ Người đi đều 0,4 m/s thì robot giữ đúng 1 m không?

<details><summary>Đáp án</summary>

Không. Muốn chạy 0,4 m/s thì khâu P cần sai số 0,4/0,8 = 0,5 m, tức khoảng cách khoảng 1,5 m. Khâu I không bù được nhiều: tích phân kẹp ở 0,5 nên đóng góp tối đa 0,05 × 0,5 = 0,025 m/s, chỉ giảm khoảng 3 cm. Cách xử lý đúng là cộng vận tốc người do Kalman ước lượng vào `v` (feedforward).

</details>

**Câu 152.** ★ Đo được khoảng cách dao động khoảng 1,0–1,6 m. Nguyên nhân là gì?

<details><summary>Đáp án</summary>

Có hai nguyên nhân. Một, người đi theo dạng smoothstep, đỉnh 1,5 × 0,4 = 0,6 m/s, vượt `max_linear` 0,45 m/s của robot. Hai, PID gần như chỉ có khâu P nên sai số tỉ lệ với vận tốc người. Tài liệu phát triển nhấn mạnh nguyên nhân đầu, nhưng giảm tốc độ người xuống dưới 0,45 m/s vẫn còn sai số do nguyên nhân thứ hai.

</details>

**Câu 153.** Anti-windup là gì? Code làm thế nào?

<details><summary>Đáp án</summary>

Khi đầu ra đã bão hoà mà tích phân vẫn cộng dồn, robot sẽ vọt lố lúc sai số đổi dấu. Code kẹp tích phân trong ±0,5 và ngừng tích khi đầu ra đã bão hoà cùng chiều với sai số.

</details>

**Câu 154.** ★ Anti-windup này còn kẽ hở nào?

<details><summary>Đáp án</summary>

PID chỉ biết giới hạn `out_min/out_max` của chính nó. Sau PID, `v` còn bị nhân hệ số giảm theo góc và qua giới hạn gia tốc; PID không biết nên có thể tích trong lúc robot thật ra chưa chạy được như lệnh. Tác hại nhỏ vì khâu I đóng góp tối đa 0,025 m/s.

</details>

**Câu 155.** Vì sao khâu D cần lọc thông thấp?

<details><summary>Đáp án</summary>

Đạo hàm khuếch đại nhiễu, mà sai số đo từ camera nhảy theo từng khung. Bộ lọc bậc 1 với hệ số 0,7 ở 20 Hz có hằng số thời gian khoảng 0,14 s: mượt hơn, đổi lại trễ thêm một chút.

</details>

**Câu 156.** Giới hạn gia tốc 0,8 m/s² nằm ở đâu và vì sao cần?

<details><summary>Đáp án</summary>

Hàm `slew` cho `v` đổi tối đa 0,8 × 0,05 = 0,04 m/s mỗi chu kỳ, mất khoảng 0,56 s để lên 0,45 m/s. Robot nhấc đầu khi gia tốc vượt khoảng 1,6 m/s² (câu 37), nên 0,8 có dự phòng. Giới hạn này chặt hơn mức 1,0 của DiffDrive.

</details>

**Câu 157.** ★ Động cơ có đáp ứng được `v = 0,45` và `ω = 1,5` cùng lúc không?

<details><summary>Đáp án</summary>

Bánh ngoài cần 0,45 + 1,5 × 0,0921 ≈ 0,59 m/s, tức khoảng 165 vòng/phút. Nếu động cơ đúng là loại 178 vòng/phút thì vừa đủ, dự phòng rất ít. Thông số động cơ thật cần kiểm tra lại khi có tải.

</details>

**Câu 158.** Mô tả máy trạng thái của `person_follower`.

<details><summary>Đáp án</summary>

FOLLOW: tracker báo TRACKING hoặc PREDICTING thì bám. SEARCH: đã từng thấy người rồi LOST, quay tại chỗ 0,6 rad/s về phía thấy lần cuối. IDLE: chưa từng thấy người hoặc tìm quá 15 s, đứng yên. Ở bất kỳ trạng thái nào, có người trở lại là chuyển sang FOLLOW. Mỗi lần đổi trạng thái thì reset PID.

</details>

**Câu 159.** ★ Tìm 15 s với 0,6 rad/s có đủ quét hết xung quanh không?

<details><summary>Đáp án</summary>

Đủ: 0,6 × 15 = 9 rad, khoảng 1,4 vòng. Một vòng mất khoảng 10,5 s. Người đứng yên nằm trong góc nhìn 60° khoảng 1,75 s, tức chừng 20 khung YOLO, đủ để phát hiện.

</details>

**Câu 160.** Người đi về phía robot thì robot làm gì?

<details><summary>Đáp án</summary>

Khi khoảng cách dưới 1 m, sai số âm nên robot lùi, tối đa 0,15 m/s. `stop_distance = 0,5` m là lớp bảo vệ thêm: gần hơn mức này thì không cho lệnh tiến. Người đi nhanh hơn 0,15 m/s vẫn đuổi kịp robot, và phía sau robot không có cảm biến. Kịch bản này chưa được chạy thử.

</details>

**Câu 161.** Chỉnh PID khi đang chạy bằng cách nào?

<details><summary>Đáp án</summary>

`ros2 param set /person_follower angular_kp 2.5`. Callback tham số tạo lại hai bộ PID với hệ số mới nên tích phân cũng về 0. Giá trị tốt phải chép vào `config/tracking.yaml`, nếu không sẽ mất khi khởi động lại.

</details>

**Câu 162.** ★ Điều gì xảy ra nếu từng node bị chết giữa chừng?

<details><summary>Đáp án</summary>

`person_detector` chết: sau 0,5 s là PREDICTING, sau 3 s là LOST, robot quay tìm 15 s rồi dừng. `target_tracker` chết: sau 0,5 s không có `/tracking/target`, robot cũng chuyển sang tìm rồi dừng. `person_follower` chết đột ngột: không ai gửi lệnh dừng, DiffDrive giữ lệnh cuối nên robot chạy tiếp. Robot thật bắt buộc có watchdog ở driver động cơ.

</details>

## N. Mô phỏng, đánh giá và kết quả

**Câu 163.** Người trong mô phỏng là gì, đi thế nào?

<details><summary>Đáp án</summary>

Là actor của Gazebo dùng mesh `walk.dae`, đi vòng hình vuông 3 m × 3 m, góc đầu tại (2; 0), ngược chiều kim đồng hồ. Mỗi cạnh mất 7,5 s (trung bình 0,4 m/s), mỗi góc dừng 1 s để quay, chu kỳ 34 s.

</details>

**Câu 164.** Lấy vị trí thật của người bằng cách nào?

<details><summary>Đáp án</summary>

Gazebo Harmonic không phát pose của actor chạy theo `<script>`. Nhóm đọc waypoint trong file world và tính lại vị trí theo thời gian mô phỏng, dùng đúng công thức nội suy của Gazebo. Với `tension = 1`, người đi thẳng giữa hai waypoint, quãng đường theo 3s² − 2s³.

</details>

**Câu 165.** ★ Nếu coi người đi đều giữa hai waypoint thì sai bao nhiêu?

<details><summary>Đáp án</summary>

Sai lớn nhất của |3s² − 2s³ − s| khoảng 0,096, nhân cạnh 3 m ra khoảng 0,29 m. Mức này gấp đôi RMSE ước lượng 0,14 m, nên sẽ làm sai hẳn kết luận đánh giá.

</details>

**Câu 166.** ★ Vị trí thật do nhóm tự tính. Làm sao tin được?

<details><summary>Đáp án</summary>

Cho robot đứng yên khoảng 6 vòng quỹ đạo và so với ước lượng từ camera: ở mọi pha người nằm trong khung hình, sai số trung vị chỉ 0,05–0,13 m, kể cả giữa các đoạn thẳng. Hai nguồn độc lập mà khớp nhau thì công thức đúng. Ngoài ra có unit test. Hạn chế: đây vẫn là kiểm chứng gián tiếp.

</details>

**Câu 167.** Nêu các kết quả đo chính.

<details><summary>Đáp án</summary>

Chạy 158 s: RMSE vị trí 0,14 m, lớn nhất 0,30 m; RMSE vận tốc 0,23 m/s; khoảng cách trung bình 1,33 m so với mong muốn 1,00 m, RMSE 0,44 m; góc lệch trung bình 4,7°; TRACKING 100%. Chạy lại trong Docker 119 s: RMSE vị trí 0,14 m, TRACKING 99,9%.

</details>

**Câu 168.** RMSE là gì? Vì sao báo cáo cả giá trị lớn nhất?

<details><summary>Đáp án</summary>

RMSE = √(trung bình của bình phương sai số), phạt nặng sai số lớn. Nhưng nó vẫn là số trung bình nên có thể che một lần sai rất lớn trong thời gian ngắn, trong khi một lần đó đủ làm mất người. Vì vậy cần thêm giá trị lớn nhất.

</details>

**Câu 169.** ★ TRACKING 100% có nghĩa hệ thống không bao giờ mất người?

<details><summary>Đáp án</summary>

Không. Đó là một lần chạy, một người, một quỹ đạo lặp lại, không vật che, ánh sáng cố định. Node đánh giá cũng chỉ bắt đầu ghi từ lần đầu tracker bám được, nên không tính thời gian chờ ban đầu. Muốn kết luận mạnh hơn phải thử nhiều kịch bản và nhiều lần.

</details>

**Câu 170.** ★ Sai số trong bảng kết quả còn lẫn những gì ngoài sai số của Kalman?

<details><summary>Đáp án</summary>

Độ trôi của odometry (coi `odom` trùng world), sai số bù tâm người 0,12 m, dao động của mesh khi bước đi, và độ lệch thời gian giữa các tin vì node đánh giá lấy tin mới nhất. Cột `in_fov` cũng chỉ xét góc ngang tính từ `base_footprint`, không xét che khuất.

</details>

**Câu 171.** Unit test kiểm tra những gì? Không kiểm tra được gì?

<details><summary>Đáp án</summary>

14 test: PID và giới hạn gia tốc, Kalman, quỹ đạo actor, lấy độ sâu (cả trường hợp chỉ thấy hai chân), chiếu ngược, letterbox/NMS. Chưa kiểm tra tự động các node ROS, TF, máy trạng thái và độ ổn định của cả vòng kín; những phần đó chỉ chạy thử trong Gazebo.

</details>

**Câu 172.** ★ Vì sao `tracking.launch.py` bọc phần include trong `GroupAction(scoped=True)`?

<details><summary>Đáp án</summary>

Tham số truyền cho file include rò ra ngoài và ghi đè tham số cùng tên của file cha. Nhóm truyền `rviz:=false` để tắt RViz2 mặc định thì RViz2 của phần bám người cũng không mở. `scoped=True` giới hạn tham số trong nhóm đó.

</details>

## O. Hạn chế và câu hỏi phản biện

**Câu 173.** Phần nào là của nhóm, phần nào dùng sẵn?

<details><summary>Đáp án</summary>

Dùng sẵn: trọng số YOLOv8n, onnxruntime, OpenCV, ROS 2, Gazebo, mesh người. Viết trong đồ án: tiền/hậu xử lý YOLO, lấy độ sâu, bộ lọc Kalman và ghép dữ liệu, PID, máy trạng thái, tính vị trí thật và node đánh giá. Mỗi thành viên nên chuẩn bị chỉ đúng file mình phụ trách.

</details>

**Câu 174.** Robot có tránh vật cản không?

<details><summary>Đáp án</summary>

Không. `person_follower` chỉ biết vị trí người và đi hướng thẳng về đó, có thể đâm vật nằm giữa. World hiện đặt vật ra ngoài đường đi. Hướng làm: đổi ảnh depth thành laser bằng `depthimage_to_laserscan`, rồi dùng Nav2 hoặc luật dừng khi có vật gần phía trước.

</details>

**Câu 175.** Vì sao dùng PID mà không dùng MPC hoặc Lyapunov?

<details><summary>Đáp án</summary>

PID đơn giản, dễ chỉnh, đủ để chứng minh cả chuỗi từ cảm biến đến điều khiển và là yêu cầu đã chốt. Nhược điểm: hai vòng thiết kế tách rời, không chứng minh được ổn định toàn cục, không xử lý ràng buộc góc nhìn một cách tường minh. MPC làm được điều đó nhưng cần mô hình và tính toán nặng hơn.

</details>

**Câu 176.** ★ Có thể bỏ Kalman, đưa thẳng phát hiện vào PID không?

<details><summary>Đáp án</summary>

Chạy được khi người luôn trong khung hình, nhưng lệnh sẽ giật theo nhiễu, chỉ cập nhật theo nhịp YOLO, không có vận tốc người và mất phương hướng ngay khi mất một vài khung. Nhóm chưa chạy so sánh có và không có Kalman; đây là thí nghiệm nên bổ sung.

</details>

**Câu 177.** Vì sao không dùng ByteTrack hay DeepSORT?

<details><summary>Đáp án</summary>

Bài toán hiện chỉ có một người nên một bộ lọc và cổng ghép là đủ. ByteTrack giữ ID nhiều người trên ảnh 2D, DeepSORT thêm đặc trưng ngoại hình nhưng phải chạy thêm một mạng. Khi có nhiều người thì nên thêm, vẫn giữ Kalman 3D phía sau cho điều khiển.

</details>

**Câu 178.** ★ Những gì trong mô phỏng dễ hơn thực tế?

<details><summary>Đáp án</summary>

Depth gần như không nhiễu, ánh sáng cố định, nền trống, một người đi đều, sàn phẳng ít trượt. Actor cũng không có phần va chạm nên robot chạm vào người sẽ không thấy phản lực. Vì vậy các con số đo được là mức lạc quan so với robot thật.

</details>

**Câu 179.** ★ Giấy phép của YOLOv8 có vấn đề gì không?

<details><summary>Đáp án</summary>

Có điểm cần biết: YOLOv8 của Ultralytics theo AGPL-3.0, còn package khai báo BSD-3-Clause và kèm file `yolov8n.onnx`. Dùng học tập và công khai mã nguồn thì ít vướng. Nếu làm sản phẩm đóng thì phải mua giấy phép thương mại hoặc đổi sang mô hình có giấy phép thoáng hơn.

</details>

**Câu 180.** ★ Robot không bám theo người. Bạn gỡ lỗi theo thứ tự nào?

<details><summary>Đáp án</summary>

(1) Xem `/tracking/debug_image` có khung quanh người không. (2) `ros2 topic hz /tracking/detections` có tin không. (3) `/tracking/status` có phải TRACKING không; nếu LOST thì xem log TF. (4) `/tracking/follower_state` có phải FOLLOW không, tham số `enabled` có đang `false` không. (5) `/cmd_vel` có lệnh không, có node teleop nào gửi chồng không.

</details>

**Câu 181.** Nếu có thêm thời gian, bạn cải tiến phần bám người theo thứ tự nào?

<details><summary>Đáp án</summary>

(1) Cộng feedforward vận tốc người để giảm sai số khoảng cách, vì dữ liệu đã có sẵn. (2) Thử thêm kịch bản: zig-zag, dừng đột ngột, đi ngược về robot, có vật che. (3) Dừng khi có vật cản. (4) Phân biệt nhiều người. (5) Đưa lên robot thật với watchdog cho `/cmd_vel`.

</details>
