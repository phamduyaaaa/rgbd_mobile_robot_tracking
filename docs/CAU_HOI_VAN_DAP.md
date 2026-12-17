# 100 câu hỏi vấn đáp: Mô phỏng robot di động vi sai gắn camera RGB-D

Cách dùng: tự trả lời thành tiếng trước, rồi bấm **Đáp án** để đối chiếu. Dấu ★ là câu khó, hoặc câu hội đồng dễ hỏi xoáy.

Số liệu lấy từ mã nguồn và `docs/LICH_SU_CONG_NGHE.md`. Các phép tính giả định robot đứng ở gốc toạ độ, hướng theo trục x.

## A. Tổng quan đồ án

**Câu 1.** Trình bày đồ án trong một phút: mục tiêu, đầu vào, đầu ra.

<details><summary>Đáp án</summary>

Đưa mô hình robot hai bánh vi sai thiết kế trên SolidWorks sang URDF/xacro, rồi mô phỏng bằng ROS 2 Jazzy và Gazebo Harmonic. Đầu vào là lệnh vận tốc `/cmd_vel`. Đầu ra là odometry, TF, trạng thái joint, ảnh màu, ảnh độ sâu và point cloud (tuỳ chọn), xem được trong RViz2.

</details>

**Câu 2.** Robot gồm những bộ phận nào?

<details><summary>Đáp án</summary>

Thân, hai bánh chủ động (động cơ JGB37-520), một cụm caster hai tầng phía trước và camera RGB-D Orbbec Astra. Trong URDF có thêm hai link không có hình học: `base_footprint` và `link_camera_optical`.

</details>

**Câu 3.** ★ Tên thư mục có chữ "tracking". Phần bám đối tượng nằm ở đâu?

<details><summary>Đáp án</summary>

Repo hiện chưa có node bám đối tượng. Đồ án mới dừng ở nền tảng mô phỏng: robot lái được, có odometry và dữ liệu RGB-D. Nên nói thẳng điều này, rồi trình bày hướng làm tiếp ở câu 94.

</details>

**Câu 4.** Vì sao cần mô phỏng trước khi làm robot thật?

<details><summary>Đáp án</summary>

Để thử động học, vị trí camera và thuật toán an toàn, rẻ, lặp lại được. Giới hạn: ma sát, nhiễu cảm biến, độ trễ và đặc tính động cơ trong mô phỏng không giống hoàn toàn thực tế.

</details>

**Câu 5.** Mô tả luồng dữ liệu từ lúc bấm phím `i` đến khi bánh xe quay.

<details><summary>Đáp án</summary>

`teleop_twist_keyboard` phát `Twist` lên `/cmd_vel` → `ros_gz_bridge` đổi sang `gz.msgs.Twist` → plugin DiffDrive giới hạn vận tốc/gia tốc và tính tốc độ hai bánh → đặt lệnh vận tốc cho hai joint → bộ vật lý cập nhật chuyển động.

</details>

**Câu 6.** Vì sao chọn ROS 2 Jazzy mà không phải Humble hoặc ROS 1?

<details><summary>Đáp án</summary>

ROS 1 Noetic hết hỗ trợ từ 5/2025. Jazzy là bản LTS hỗ trợ đến 5/2029, dài hơn Humble (5/2027), và đi cặp chính thức với Gazebo Harmonic.

</details>

**Câu 7.** Gazebo Classic và Gazebo mới (Harmonic) khác nhau thế nào đối với đồ án?

<details><summary>Đáp án</summary>

Gazebo Classic ngừng hỗ trợ từ 1/2025 và dùng plugin `gazebo_ros`. Gazebo mới tách thành nhiều thư viện, dùng gz-transport riêng nên cần `ros_gz_bridge` để nói chuyện với ROS 2. Cách spawn robot và tên plugin cũng khác.

</details>

**Câu 8.** Gazebo và RViz2 khác nhau thế nào?

<details><summary>Đáp án</summary>

Gazebo là bộ mô phỏng: tính vật lý và sinh dữ liệu cảm biến. RViz2 chỉ hiển thị dữ liệu nhận từ topic và TF, không tính vật lý. Tắt RViz2 thì robot vẫn chạy.

</details>


## B. Mô hình robot: URDF và xacro

**Câu 9.** URDF là gì? Link và joint khác nhau thế nào?

<details><summary>Đáp án</summary>

URDF là định dạng XML mô tả robot dạng cây. Link là vật rắn (quán tính, hình hiển thị, hình va chạm). Joint nối link cha với link con, quy định vị trí tương đối và bậc tự do.

</details>

**Câu 10.** Xacro giúp gì so với URDF thuần?

<details><summary>Đáp án</summary>

Xacro cho phép include, biến và macro, sau đó sinh ra URDF. Đồ án chủ yếu dùng include để tách file, chưa dùng macro.

</details>

**Câu 11.** Vì sao tách mô hình thành `core.xacro` và `gazebo.xacro`?

<details><summary>Đáp án</summary>

`core` chứa cơ khí từ SolidWorks, `gazebo` chứa plugin, cảm biến và ma sát viết tay. Tách ra để khi xuất lại từ SolidWorks không làm mất phần viết tay.

</details>

**Câu 12.** Khi xuất lại mô hình từ SolidWorks, được cập nhật gì và phải giữ gì?

<details><summary>Đáp án</summary>

Chỉ cập nhật khối lượng, quán tính, origin/axis của joint và mesh. Phải giữ `base_footprint`, hình va chạm đơn giản hoá, caster `fixed` và toàn bộ phần Gazebo. Không chép đè cả file.

</details>

**Câu 13.** Vẽ cây link của robot.

<details><summary>Đáp án</summary>

`base_footprint` → `base_link` → {`link_left_wheel`, `link_right_wheel`, `link_caster1` → `link_caster2`, `link_camera` → `link_camera_optical`}. Khi chạy mô phỏng có thêm `odom` ở trên cùng.

</details>

**Câu 14.** `base_footprint` để làm gì?

<details><summary>Đáp án</summary>

Là hình chiếu của robot xuống mặt đất, dùng làm gốc cây TF của robot và thuận tiện cho Nav2. Nó cũng làm root link không có quán tính, nhờ đó hết cảnh báo của KDL.

</details>

**Câu 15.** Con số 0,067861 m trong `joint_base_footprint` từ đâu ra?

<details><summary>Đáp án</summary>

Trục bánh nằm dưới `base_link` 0,033861 m, cộng bán kính bánh 0,034 m. Đó là độ cao của `base_link` so với mặt đất.

</details>

**Câu 16.** Joint `continuous`, `revolute` và `fixed` khác nhau thế nào? Robot dùng loại nào ở đâu?

<details><summary>Đáp án</summary>

`continuous` quay không giới hạn, `revolute` quay có giới hạn góc, `fixed` không có bậc tự do. Hai bánh chủ động dùng `continuous`; caster, camera và `base_footprint` dùng `fixed`.

</details>

**Câu 17.** ★ Joint bánh có `axis = 0 0 1`. Sao bánh không quay quanh trục đứng?

<details><summary>Đáp án</summary>

Trục được biểu diễn trong frame của joint. Frame này đã xoay `rpy = -1.5708 0 0`, nên trục z của nó trùng trục +y của `base_link`, tức trục ngang của bánh.

</details>

**Câu 18.** ★ Làm sao chứng minh bánh quay dương thì robot tiến?

<details><summary>Đáp án</summary>

Cả hai trục bánh đều hướng +y. Theo quy tắc bàn tay phải, quay dương quanh +y làm điểm thấp nhất của bánh chuyển động về −x so với tâm bánh. Lăn không trượt thì điểm đó đứng yên so với đất, nên tâm bánh đi về +x.

</details>

**Câu 19.** Vì sao mỗi link cần cả `visual` và `collision`?

<details><summary>Đáp án</summary>

`visual` để hiển thị nên giữ mesh chi tiết. `collision` để tính va chạm nên dùng hình đơn giản cho nhanh và ổn định.

</details>

**Câu 20.** Các hình va chạm đang dùng là gì?

<details><summary>Đáp án</summary>

Thân: trụ r = 0,1 m, dài 0,1099 m. Bánh: trụ r = 0,034 m, dài 0,032 m. Bánh caster: cầu r = 0,0125 m. Camera: hộp 0,06 × 0,1648 × 0,049 m. Riêng `link_caster1` vẫn dùng mesh STL.

</details>

**Câu 21.** Vì sao không dùng thẳng mesh STL để tính va chạm cho thân và bánh?

<details><summary>Đáp án</summary>

Mesh thân có khoảng 152 nghìn tam giác, rất nặng. Bánh dạng mesh là đa diện chứ không tròn tuyệt đối, nên dễ giật và nảy khi lăn.

</details>

**Câu 22.** Đơn giản hoá hình va chạm có nhược điểm gì?

<details><summary>Đáp án</summary>

Mất chính xác hình học: hình trụ bao thân có thể chiếm chỗ mà thân thật không có, nên báo va chạm sớm hơn. Chấp nhận được khi chỉ chạy trên mặt phẳng và tránh vật cản.

</details>

**Câu 23.** Ma trận quán tính có ý nghĩa gì? Nếu đặt sai thì sao?

<details><summary>Đáp án</summary>

Nó cho biết vật khó thay đổi chuyển động quay quanh từng trục đến mức nào. Đặt sai, quá nhỏ hoặc không hợp lệ vật lý thì robot có thể rung, bay hoặc mô phỏng mất ổn định. Số liệu ở đây lấy từ SolidWorks.

</details>

**Câu 24.** ★ Tổng khối lượng robot trong mô hình là bao nhiêu? Có đáng tin không?

<details><summary>Đáp án</summary>

Khoảng 1,08 kg: thân 0,780; hai bánh 2 × 0,035; camera 0,220; caster khoảng 0,007. Có thể thiếu khối lượng pin 21700 vì CSV chỉ liệt kê đế pin, nên cần cân robot thật để hiệu chỉnh.

</details>

**Câu 25.** ★ Vì sao caster được đổi thành `fixed` dù caster thật xoay được?

<details><summary>Đáp án</summary>

Với ma sát joint 0,1 N·m, mômen do tiếp đất chỉ khoảng 3·10⁻⁴ N·m nên caster không bao giờ xoay. Hai joint đó chỉ thêm bậc tự do có quán tính rất nhỏ. Đồ án thay bằng hình cầu ma sát thấp, trượt theo mọi hướng. Cách này không mô phỏng được hiệu ứng đổi hướng của caster thật.

</details>

**Câu 26.** `preserveFixedJoint` dùng để làm gì?

<details><summary>Đáp án</summary>

Khi đổi URDF sang SDF, joint `fixed` thường bị gộp vào link cha. Cờ này giữ caster thành link riêng, để ma sát 0,01 chỉ áp cho bánh caster.

</details>

**Câu 27.** `package://da_cdt_robot_description/meshes/...` được Gazebo tìm thấy bằng cách nào?

<details><summary>Đáp án</summary>

Launch thêm thư mục `share` (cha của thư mục share của package) vào `GZ_SIM_RESOURCE_PATH`. Thiếu biến này thì robot spawn được nhưng không thấy mesh.

</details>


## C. Động học và điều khiển vi sai

**Câu 28.** Viết động học thuận của robot vi sai.

<details><summary>Đáp án</summary>

v = r·(ω_phải + ω_trái)/2; ω = r·(ω_phải − ω_trái)/L, với r = 0,034 m và L = 0,1842 m.

</details>

**Câu 29.** Viết động học ngược.

<details><summary>Đáp án</summary>

ω_phải = (v + ω·L/2)/r; ω_trái = (v − ω·L/2)/r, trong đó L là khoảng cách hai bánh, ω là vận tốc góc của thân.

</details>

**Câu 30.** Tính tốc độ hai bánh khi v = 0,2 m/s, ω = 1 rad/s.

<details><summary>Đáp án</summary>

Bánh trái: (0,2 − 0,0921)/0,034 ≈ 3,17 rad/s. Bánh phải: (0,2 + 0,0921)/0,034 ≈ 8,59 rad/s. Robot rẽ trái với bán kính v/ω = 0,2 m.

</details>

**Câu 31.** Muốn robot quay tại chỗ thì điều khiển thế nào?

<details><summary>Đáp án</summary>

Cho v = 0 và ω ≠ 0; hai bánh quay ngược chiều, cùng tốc độ. Tâm quay nằm ở trung điểm trục bánh.

</details>

**Câu 32.** Vì sao robot không đi ngang được?

<details><summary>Đáp án</summary>

Có ràng buộc phi holonom: bánh lăn không trượt ngang nên vận tốc theo y của thân bằng 0. Robot vẫn đến được mọi vị trí và hướng, nhưng phải kết hợp tiến và quay.

</details>

**Câu 33.** Khoảng cách bánh 0,1842 m được xác định thế nào?

<details><summary>Đáp án</summary>

Joint đặt ở y = ±0,082187 m, tâm bề rộng bánh lệch ra ngoài thêm 0,0099 m. Vậy 2 × (0,082187 + 0,0099) ≈ 0,1842 m.

</details>

**Câu 34.** ★ Nếu bán kính bánh hoặc khoảng cách bánh khai báo sai thì odometry sai thế nào?

<details><summary>Đáp án</summary>

Sai bán kính làm sai tỷ lệ cả quãng đường lẫn góc quay. Sai khoảng cách bánh chỉ làm sai góc quay. Ví dụ bánh thật 0,033 m mà khai 0,034 m thì quãng đường báo dư khoảng 3%.

</details>

**Câu 35.** Odometry của DiffDrive được tính thế nào? Có phải vị trí thật không?

<details><summary>Đáp án</summary>

Nó tích phân từ góc quay hai bánh, tương tự encoder, nên không phải vị trí thật. Bánh trượt thì sai số tích luỹ. Muốn có vị trí chuẩn để so sánh thì dùng pose của model trong Gazebo.

</details>

**Câu 36.** Các giới hạn vận tốc và gia tốc hiện tại là gì?

<details><summary>Đáp án</summary>

v: ±0,5 m/s; ω: ±4 rad/s; gia tốc dài: ±1 m/s²; gia tốc góc: ±3 rad/s². Đây là giá trị tạm, chưa hiệu chỉnh theo động cơ thật.

</details>

**Câu 37.** ★ Vì sao giới hạn gia tốc tiến ở 1 m/s²?

<details><summary>Đáp án</summary>

Trọng tâm nằm trước trục bánh khoảng 1,7 cm và cao khoảng 10 cm. Robot nhấc đầu khi a > g·x/h ≈ 9,81 × 0,0169/0,1016 ≈ 1,6 m/s². Chọn 1,0 để có dự phòng.

</details>

**Câu 38.** ★ Giới hạn chống lật đó có áp dụng khi phanh không?

<details><summary>Đáp án</summary>

Phanh khi đang lùi tương đương gia tốc hướng về trước nên cũng có ngưỡng 1,6 m/s². Phanh khi đang tiến thì tải dồn lên caster, cách trọng tâm khoảng 6,5 cm, nên ngưỡng lật cao hơn: khoảng 6,3 m/s².

</details>

**Câu 39.** Từ 0,5 m/s phanh với 1 m/s² thì mất bao lâu, đi thêm bao xa?

<details><summary>Đáp án</summary>

t = v/a = 0,5 s; s = v²/(2a) = 0,125 m. Khi tránh vật cản phải cộng thêm quãng đường do trễ cảm biến và xử lý.

</details>

**Câu 40.** ★ Động cơ 178 rpm có đáp ứng được v = 0,5 m/s và ω = 4 rad/s cùng lúc không?

<details><summary>Đáp án</summary>

Không. Bánh ngoài cần 0,5 + 4 × 0,0921 ≈ 0,87 m/s, tức khoảng 244 rpm. Động cơ 178 rpm chỉ cho khoảng 0,63 m/s. Cần giảm giới hạn, hoặc co v và ω cùng tỷ lệ để giữ độ cong quỹ đạo.

</details>

**Câu 41.** Hệ số ma sát của các bánh là bao nhiêu và vì sao?

<details><summary>Đáp án</summary>

Bánh chủ động `mu = 1,0` để bám đường; caster `mu = 0,01` để gần như không cản. `mu1` và `mu2` là hệ số theo hai phương tiếp tuyến của mặt tiếp xúc.

</details>

**Câu 42.** ★ Caster chịu bao nhiêu phần trọng lượng robot?

<details><summary>Đáp án</summary>

Khoảng 21%. Trọng tâm cách trục bánh 1,69 cm, điểm tiếp đất của caster cách trục 8,17 cm, nên tỷ lệ là 1,69/8,17. Phần còn lại đặt lên hai bánh chủ động.

</details>

**Câu 43.** Thông điệp `Twist` có 6 thành phần. Robot dùng những thành phần nào?

<details><summary>Đáp án</summary>

Chỉ `linear.x` và `angular.z`. Robot vi sai trên mặt phẳng không thực hiện được các thành phần còn lại.

</details>

**Câu 44.** Kiểm chứng chiều quay của robot thế nào? Đồ án đã làm chưa?

<details><summary>Đáp án</summary>

Gửi `angular.z > 0`, xem yaw trong `/odom` có tăng và robot có quay trái (ngược chiều kim đồng hồ nhìn từ trên) không. Tài liệu ghi chiều tiến đã kiểm tra, còn chiều quay mới phân tích, chưa chạy thử.

</details>


## D. Camera RGB-D và xử lý ảnh

**Câu 45.** Camera RGB-D cung cấp gì hơn camera thường?

<details><summary>Đáp án</summary>

Ngoài màu, mỗi điểm ảnh có thêm độ sâu nên dựng lại được vị trí 3D của điểm đó. Camera thường chỉ cho hướng tia nhìn, không cho khoảng cách.

</details>

**Câu 46.** Astra thật đo độ sâu bằng nguyên lý gì? Trong Gazebo thì sao?

<details><summary>Đáp án</summary>

Astra dùng ánh sáng cấu trúc hồng ngoại: chiếu mẫu chấm và tính độ sâu từ độ lệch của mẫu. Gazebo lấy độ sâu từ quá trình render nên gần như lý tưởng, không có nhiễu hay vùng mất dữ liệu như thật.

</details>

**Câu 47.** Thông số camera mô phỏng là gì?

<details><summary>Đáp án</summary>

320 × 240, 30 Hz (cấu hình), góc nhìn ngang 1,047 rad ≈ 60°, dải đo 0,1–8 m, màu R8G8B8.

</details>

**Câu 48.** Vì sao dùng 320 × 240 trong khi Astra hỗ trợ 640 × 480?

<details><summary>Đáp án</summary>

Gazebo xử lý RGB-D trên CPU, ở 640 × 480 chỉ đạt khoảng 10 Hz. Giảm 4 lần số điểm ảnh thì tăng lên khoảng 22 Hz khi không mở RViz2. Đổi lại là mất chi tiết, nhất là vật nhỏ hoặc ở xa.

</details>

**Câu 49.** ★ Tính tiêu cự fx và ma trận nội tham số K.

<details><summary>Đáp án</summary>

fx = W/(2·tan(HFOV/2)) = 160/tan(0,5235) ≈ 277 pixel. Điểm ảnh vuông nên fy ≈ 277. Tâm ảnh cx ≈ 160, cy ≈ 120. K = [277 0 160; 0 277 120; 0 0 1].

</details>

**Câu 50.** ★ Góc nhìn dọc là bao nhiêu?

<details><summary>Đáp án</summary>

2·atan(120/277) ≈ 46,8°. Không phải 45° (60° × 3/4), vì góc nhìn không tỷ lệ tuyến tính với số điểm ảnh.

</details>

**Câu 51.** Viết công thức đổi điểm ảnh (u, v) có độ sâu Z thành điểm 3D.

<details><summary>Đáp án</summary>

X = (u − cx)·Z/fx; Y = (v − cy)·Z/fy; Z = Z. Kết quả nằm trong frame quang học, muốn dùng ở `base_link` hay `odom` thì phải biến đổi qua TF.

</details>

**Câu 52.** Frame quang học khác frame thân robot thế nào?

<details><summary>Đáp án</summary>

Frame thân (REP 103): x trước, y trái, z lên. Frame quang học: z ra trước, x sang phải, y xuống dưới, khớp với hệ toạ độ ảnh.

</details>

**Câu 53.** ★ Chứng minh `rpy = -1.5708 0 -1.5708` tạo ra đúng frame quang học.

<details><summary>Đáp án</summary>

R = Rz(−90°)·Rx(−90°). Trục z: Rx đưa z thành +y, Rz đưa +y thành +x, tức ra trước. Trục x: Rz đưa +x thành −y, tức sang phải. Trục y: Rx đưa +y thành −z, tức xuống dưới.

</details>

**Câu 54.** ★ Nhóm từng gặp lỗi hướng point cloud. Nguyên nhân và cách sửa?

<details><summary>Đáp án</summary>

Point cloud của Gazebo theo hệ x ra trước nhưng lại gán frame quang học, nên bị xoay 90° trong RViz2. Ban đầu nhóm thêm frame `link_camera_lens`. Sau đó bỏ frame này, không bridge point cloud của Gazebo nữa, mà tạo lại từ ảnh depth bằng `depth_image_proc`. Cách mới tài liệu ghi chưa chạy kiểm chứng.

</details>

**Câu 55.** `depth_image_proc` làm gì trong launch?

<details><summary>Đáp án</summary>

Node `point_cloud_xyzrgb_node` nhận ảnh màu, ảnh depth và camera_info, chiếu ngược từng điểm ảnh thành điểm 3D có màu rồi phát `/camera/depth/points`. Chỉ chạy khi `pointcloud:=true`.

</details>

**Câu 56.** Vì sao ảnh màu và ảnh depth dùng chung một camera_info? Robot thật có vậy không?

<details><summary>Đáp án</summary>

Trong Gazebo, hai ảnh sinh từ cùng một cảm biến nên trùng nội tham số và đã khớp điểm ảnh. Astra thật có hai ống kính riêng, nên cần hiệu chuẩn và đăng ký ảnh depth về ảnh màu.

</details>

**Câu 57.** Ảnh depth có mã hoá 32FC1 nghĩa là gì? Cần chú ý gì khi xử lý?

<details><summary>Đáp án</summary>

Một kênh số thực 32 bit, đơn vị mét. Phải lọc giá trị vô cực hoặc NaN ở các điểm ngoài dải đo. Driver camera thật thường trả 16UC1 đơn vị mm nên cần đổi đơn vị.

</details>

**Câu 58.** ★ Camera cao bao nhiêu và vùng mù trên mặt đất phía trước là bao xa?

<details><summary>Đáp án</summary>

Cao 0,067861 + 0,062839 + 0,022 ≈ 0,153 m. Camera nhìn ngang, nửa góc dọc 23,4°, nên thấy mặt đất từ 0,153/tan(23,4°) ≈ 0,35 m trở ra. Con số này khớp với giá trị x nhỏ nhất đã đo trong point cloud.

</details>

**Câu 59.** ★ Hộp đỏ đặt tại (1,0; 0,3). Tâm mặt trước của nó có độ sâu bao nhiêu, nằm ở cột nào trên ảnh?

<details><summary>Đáp án</summary>

Mặt trước ở x = 0,85 m, camera ở x = 0,083 m, nên Z ≈ 0,767 m. Hộp lệch trái 0,3 m, nên u ≈ 160 − 277 × 0,3/0,767 ≈ 52, nằm bên trái ảnh.

</details>

**Câu 60.** ★ Vì sao camera cấu hình 30 Hz mà thực tế chỉ khoảng 15 Hz? Nhóm khoanh vùng thế nào?

<details><summary>Đáp án</summary>

Đo ngay phía Gazebo thấy ảnh đã chậm, nên cầu nối không phải nguyên nhân. Real-time factor = 1 nên vật lý không chậm. GPU chỉ dùng khoảng 8%. Kết luận: nghẽn ở xử lý RGB-D trên CPU, thêm RViz2 tranh CPU. Tắt RViz2 thì đạt gần 28–29 Hz.

</details>

**Câu 61.** ★ Độ sâu Z của một điểm ảnh có phải khoảng cách từ camera đến điểm đó không?

<details><summary>Đáp án</summary>

Không. Z là khoảng cách chiếu lên trục quang. Khoảng cách thật là √(X² + Y² + Z²), luôn lớn hơn hoặc bằng Z. Hai giá trị chỉ bằng nhau tại tâm ảnh.

</details>


## E. ROS 2, TF và cầu nối

**Câu 62.** Node, topic, service và action khác nhau thế nào?

<details><summary>Đáp án</summary>

Node là tiến trình hoặc đơn vị xử lý. Topic truyền dữ liệu một chiều, liên tục. Service là hỏi–đáp ngắn. Action dành cho việc kéo dài, có phản hồi và huỷ được. Đồ án chủ yếu dùng topic.

</details>

**Câu 63.** `robot_state_publisher` làm gì?

<details><summary>Đáp án</summary>

Đọc `robot_description` và `/joint_states`, tính động học thuận rồi phát TF của các link. Joint `fixed` được phát trên `/tf_static`. Nó cũng phát topic `/robot_description`.

</details>

**Câu 64.** Ai phát từng đoạn trong cây TF?

<details><summary>Đáp án</summary>

`odom → base_footprint` do DiffDrive phát và đi qua bridge. Các bánh do `robot_state_publisher` tính từ `/joint_states`. Các khâu cố định cũng do `robot_state_publisher` phát.

</details>

**Câu 65.** ★ Nếu hai node cùng phát `odom → base_footprint` thì sao?

<details><summary>Đáp án</summary>

Hai nguồn ghi đè nhau làm robot nhảy qua lại trong RViz2. Mỗi frame con chỉ được có một cha và một nguồn phát. Ví dụ khi thêm EKF thì phải tắt TF của DiffDrive.

</details>

**Câu 66.** Vì sao cần `ros_gz_bridge`?

<details><summary>Đáp án</summary>

Gazebo dùng gz-transport và gz.msgs, ROS 2 dùng DDS và kiểu thông điệp riêng. Bridge chuyển đổi kiểu và chuyển tiếp theo chiều khai báo trong file YAML.

</details>

**Câu 67.** Những topic nào đi từ ROS sang Gazebo?

<details><summary>Đáp án</summary>

Chỉ `/cmd_vel`. Các topic còn lại (`/clock`, `/joint_states`, `/odom`, `/tf` và camera) đều đi từ Gazebo sang ROS.

</details>

**Câu 68.** `lazy: true` có tác dụng gì?

<details><summary>Đáp án</summary>

Bridge chỉ đăng ký topic phía Gazebo khi có node ROS đang nghe. Không ai xem ảnh thì không chuyển, và Gazebo cũng bỏ qua phần tính ảnh đó, đỡ tải CPU.

</details>

**Câu 69.** ★ Vì sao không đặt `lazy` cho `/clock` và `/tf`?

<details><summary>Đáp án</summary>

Đây là dữ liệu nền, gần như luôn có node dùng và có kích thước nhỏ nên `lazy` không lợi gì. Bridge kích hoạt trễ còn có thể làm node thiếu thời gian hoặc TF lúc khởi động.

</details>

**Câu 70.** `use_sim_time` là gì? Quên bật thì sao?

<details><summary>Đáp án</summary>

Node lấy thời gian từ `/clock` thay cho đồng hồ máy. Nếu có node không bật, dấu thời gian lệch nhau, dẫn đến lỗi tra TF (dữ liệu quá cũ hoặc ở tương lai) và RViz2 không hiện dữ liệu.

</details>

**Câu 71.** Vì sao đổi tên topic camera sang `/camera/color/image_raw`?

<details><summary>Đáp án</summary>

Để giống kiểu tên của driver Astra thật. Node xử lý ảnh viết cho mô phỏng có thể chuyển sang robot thật mà ít phải sửa.

</details>

**Câu 72.** ★ QoS Best Effort trong RViz2 là gì? Khi nào hai bên không kết nối được?

<details><summary>Đáp án</summary>

Best Effort chấp nhận mất gói để giảm trễ, hợp với ảnh. Bên nhận Best Effort nghe được bên phát Reliable. Ngược lại, bên nhận Reliable không kết nối được với bên phát Best Effort.

</details>

**Câu 73.** Đặt Fixed Frame trong RViz2 là `odom` hay `base_link` thì khác gì?

<details><summary>Đáp án</summary>

Với `odom`, robot di chuyển trên lưới đứng yên. Với `base_link`, robot đứng yên giữa màn hình, môi trường chuyển động quanh nó. Đồ án dùng `odom`.

</details>

**Câu 74.** Vì sao tên package cũ `urdf` là vấn đề?

<details><summary>Đáp án</summary>

Nó trùng với package `urdf` có sẵn của ROS. Workspace overlay sẽ che bản gốc, có thể làm hỏng các gói phụ thuộc.

</details>


## F. Launch, world và build

**Câu 75.** `gazebo.launch.py` khởi động những gì?

<details><summary>Đáp án</summary>

Gazebo (qua `gz_sim.launch.py`), `robot_state_publisher`, lệnh `create` để spawn robot, `parameter_bridge`, RViz2 (tuỳ chọn) và `depth_image_proc` (tuỳ chọn). Nó cũng thêm `GZ_SIM_RESOURCE_PATH`.

</details>

**Câu 76.** `display.launch.py` khác gì `gazebo.launch.py`?

<details><summary>Đáp án</summary>

Chỉ mở RViz2, `robot_state_publisher` và `joint_state_publisher_gui` để kéo thanh trượt xoay joint. Không có vật lý, cảm biến hay `/cmd_vel`.

</details>

**Câu 77.** ★ Vì sao dùng `OpaqueFunction` để dựng `gz_args`?

<details><summary>Đáp án</summary>

Giá trị launch argument chỉ biết lúc chạy. `OpaqueFunction` cho truy cập context nên dùng được `if/else` Python thường, dễ đọc hơn chuỗi `PythonExpression`. `shlex.quote` giúp đường dẫn có dấu cách không bị tách sai.

</details>

**Câu 78.** Robot được spawn vào Gazebo thế nào? Vì sao z = 0,02?

<details><summary>Đáp án</summary>

Node `create` của `ros_gz_sim` đọc `/robot_description` và tạo model `da_cdt_robot`. Gốc `base_footprint` ở mặt đất nên thả cao 2 cm để bánh không bị lún vào sàn lúc khởi tạo.

</details>

**Câu 79.** Vì sao không dùng `empty.sdf` có sẵn mà phải viết world riêng?

<details><summary>Đáp án</summary>

`empty.sdf` không có plugin Sensors nên camera không ra hình. World riêng thêm plugin này (render `ogre2`), cùng hộp đỏ và trụ xanh để camera có vật để nhìn.

</details>

**Câu 80.** Bốn plugin hệ thống trong world có vai trò gì?

<details><summary>Đáp án</summary>

Physics tính động lực học. UserCommands nhận lệnh tạo, xoá, di chuyển vật thể. SceneBroadcaster gửi trạng thái cảnh cho GUI. Sensors render và cập nhật cảm biến như camera.

</details>

**Câu 81.** ★ `max_step_size = 0.001` nghĩa là gì? Tăng lên 2 ms thì được, mất gì?

<details><summary>Đáp án</summary>

Mỗi bước vật lý là 1 ms, tức 1000 bước mỗi giây mô phỏng. Lên 2 ms thì giảm một nửa số bước nên nhẹ CPU hơn, nhưng tiếp xúc và điều khiển kém chính xác, kém ổn định hơn.

</details>

**Câu 82.** Real-time factor là gì?

<details><summary>Đáp án</summary>

Tỷ số giữa thời gian mô phỏng và thời gian thực. Bằng 1 là chạy kịp thời gian thực, 0,5 là chậm một nửa. Robot trông chậm có thể do RTF thấp chứ không phải do lệnh vận tốc.

</details>

**Câu 83.** `colcon build --symlink-install` có lợi gì?

<details><summary>Đáp án</summary>

Tạo liên kết thay vì sao chép file, nên sửa URDF, launch hay world chỉ cần chạy lại launch. Thêm file hoặc thư mục mới thì vẫn phải build lại.

</details>

**Câu 84.** `CMakeLists.txt` của package làm gì khi không có mã C++?

<details><summary>Đáp án</summary>

Chỉ cài các thư mục `config launch meshes rviz urdf worlds` vào `share/da_cdt_robot_description` và gọi `ament_package()` để ROS 2 nhận ra package.

</details>


## G. Môi trường, hiệu năng và gỡ lỗi

**Câu 85.** Ứng dụng Linux trong WSL2 dùng GPU của Windows bằng cách nào?

<details><summary>Đáp án</summary>

OpenGL → Mesa (driver d3d12) → Direct3D 12 → `/dev/dxg` → driver GPU trên Windows. Cửa sổ hiện lên desktop nhờ WSLg.

</details>

**Câu 86.** ★ Làm sao biết đang render bằng GPU hay CPU? Chênh lệch bao nhiêu?

<details><summary>Đáp án</summary>

Chạy `glxinfo -B`: thấy `D3D12 (...)` là GPU, `llvmpipe` là CPU. Khi đo, server giảm từ 292% xuống 146% CPU, GUI từ 188% xuống 106%. 100% tương ứng một luồng CPU.

</details>

**Câu 87.** ★ Vì sao GUI dùng Ogre 1 còn camera vẫn dùng Ogre 2?

<details><summary>Đáp án</summary>

GUI và server là hai tiến trình render riêng. Đổi GUI sang Ogre 1 giảm CPU từ khoảng 104% xuống 65–69%. Server giữ `ogre2` theo file world nên dữ liệu camera không đổi. Nguyên nhân Ogre 2 chậm trên WSL mới là giả thuyết.

</details>

**Câu 88.** Docker và WSL2 gốc, cái nào nhanh hơn?

<details><summary>Đáp án</summary>

Tương đương, chênh lệch nằm trong sai số đo, vì cả hai chạy trên cùng máy ảo WSL2 và cùng đường GPU. Docker lợi về đóng gói, WSL gốc tiện khi phát triển.

</details>

**Câu 89.** Vì sao Docker dùng `devices: /dev/dxg` thay cho `gpus: all`?

<details><summary>Đáp án</summary>

`/dev/dxg` là GPU ảo chung của WSL2 cho NVIDIA, AMD và Intel, đủ để render. `gpus: all` phục vụ CUDA/`nvidia-smi` và làm compose báo lỗi trên máy không có NVIDIA.

</details>

**Câu 90.** `init: true` và `healthcheck` trong `docker-compose.yml` để làm gì?

<details><summary>Đáp án</summary>

`init: true` đặt một init nhỏ làm PID 1 để thu dọn tiến trình zombie sau khi tắt launch. `healthcheck` kiểm tra file đánh dấu build xong, nên `docker compose up --wait` chờ đến khi package dùng được.

</details>

**Câu 91.** ★ `free -m` báo cột `free` chỉ còn 70 MB. Có phải thiếu RAM không?

<details><summary>Đáp án</summary>

Chưa chắc. Linux dùng RAM rỗi làm bộ nhớ đệm nên phải xem cột `available`. Trường hợp của nhóm vẫn còn khoảng 1,9 GB, và sau khi tăng RAM thì swap dùng 0 MB. Nhóm từng đọc sai chỗ này và đã đính chính.

</details>

**Câu 92.** Cảnh báo `Found additional publishers on /stats` nghĩa là gì?

<details><summary>Đáp án</summary>

Có một Gazebo khác đang chạy ngầm và phát chồng topic. Nhóm từng gặp server mồ côi chiếm 137% CPU và 630 MB RAM. Xử lý: `pkill -f "gz sim"` rồi chạy lại.

</details>

**Câu 93.** ★ Robot không chạy khi bấm phím. Bạn gỡ lỗi theo thứ tự nào?

<details><summary>Đáp án</summary>

(1) `ros2 topic echo /cmd_vel` xem lệnh có phát không. (2) `gz topic -e -t /cmd_vel` xem lệnh có qua bridge không. (3) Gazebo có đang Pause không. (4) Tên joint trong DiffDrive có khớp URDF không. (5) Xem `/joint_states` và `/odom` có đổi không.

</details>


## H. Hạn chế, phản biện và hướng phát triển

**Câu 94.** ★ Nếu phải thêm chức năng bám đối tượng, bạn thiết kế thế nào?

<details><summary>Đáp án</summary>

Phát hiện đối tượng trên ảnh màu (ngưỡng HSV hoặc mạng YOLO) → lấy trung vị độ sâu trong vùng phát hiện → tính X, Z bằng K → điều khiển ω theo góc lệch atan2(X, Z) và v theo sai số khoảng cách → giới hạn tốc độ, phát `/cmd_vel`. Cần thêm bộ lọc (ví dụ Kalman) và lệnh dừng khi mất mục tiêu.

</details>

**Câu 95.** ★ Làm sao chứng minh kết quả mô phỏng là đúng?

<details><summary>Đáp án</summary>

Đã có: gửi v = 0,2 thì `/odom` tăng theo x; hộp đỏ ở y = 0,3 đo được khoảng 0,28 trong point cloud của bản cũ. Còn thiếu: kiểm tra chiều quay, so odometry với vị trí thật trong Gazebo, và kiểm tra lại các thay đổi ở giai đoạn 7.

</details>

**Câu 96.** Những hạn chế lớn nhất của đồ án là gì?

<details><summary>Đáp án</summary>

Chưa có node xử lý ảnh hay tự hành. Thông số động cơ là giá trị tạm. Cảm biến chưa có nhiễu. Camera chỉ đạt khoảng 15 Hz khi mở đủ giao diện. Các thay đổi giai đoạn 7 chưa chạy kiểm chứng.

</details>

**Câu 97.** ★ Đưa lên robot thật thì phải thay những phần nào?

<details><summary>Đáp án</summary>

Thay DiffDrive, cảm biến Gazebo và bridge bằng driver động cơ có encoder, PID tốc độ bánh và driver Astra; tắt `use_sim_time`. URDF, TF và giao diện topic được giữ lại. Tài liệu đề xuất `diff_drive_controller` và micro-ROS trên ESP32.

</details>

**Câu 98.** Robot chỉ có camera RGB-D thì có làm SLAM và Nav2 được không?

<details><summary>Đáp án</summary>

Được ở mức cơ bản: `depthimage_to_laserscan` tạo dữ liệu laser từ ảnh depth, rồi chạy `slam_toolbox` và Nav2. Hạn chế là góc nhìn chỉ 60° và có vùng mù gần, nên khớp bản đồ kém hơn lidar 360°.

</details>

**Câu 99.** ★ README hướng dẫn chạy `setup_windows.bat` nhưng file này có trong repo không?

<details><summary>Đáp án</summary>

Không. File đã bị xoá ở commit `5833e76` nhưng README và tài liệu lịch sử vẫn nhắc đến. Hiện cài theo phương án Docker, hoặc cài ROS 2 thủ công trong WSL. Nên sửa README hoặc khôi phục file trước khi bảo vệ.

</details>

**Câu 100.** Nếu có thêm một tháng, bạn ưu tiên làm gì và vì sao?

<details><summary>Đáp án</summary>

Gợi ý: (1) chạy kiểm chứng giai đoạn 7 và chiều quay, vì mọi phần sau dựa vào đó; (2) viết node bám đối tượng bằng RGB-D; (3) thêm nhiễu cảm biến và thông số động cơ thật; (4) thử SLAM và Nav2.

</details>
