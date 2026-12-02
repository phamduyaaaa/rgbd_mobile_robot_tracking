"""Node ước lượng trạng thái người cần bám trong frame cố định (odom) bằng bộ lọc Kalman.

- Đổi các phát hiện từ frame camera sang odom (TF tại đúng stamp của ảnh), bỏ trục z.
- Ghép phát hiện với track bằng khoảng cách Mahalanobis (cổng chi-square 2 bậc tự do).
  Chưa có track: khởi tạo từ người GẦN ROBOT NHẤT. Đang PREDICTING mà có người cách vị
  trí dự đoán < reacquire_radius: khởi tạo lại track tại đó (bắt lại).
- Trạng thái: TRACKING (vừa có phát hiện), PREDICTING (mất phát hiện, đang dự đoán theo
  vận tốc), LOST (quá lost_timeout, xoá track).

Vào:  /tracking/detections (vision_msgs/Detection3DArray)
Ra:   /tracking/target  nav_msgs/Odometry (vị trí + vận tốc + hiệp phương sai, frame odom)
      /tracking/status  std_msgs/String: TRACKING | PREDICTING | LOST
      /tracking/markers visualization_msgs/MarkerArray (RViz)
"""
from collections import deque
import math

from geometry_msgs.msg import Point, PointStamped
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.time import Time
from std_msgs.msg import String
from tf2_geometry_msgs import do_transform_point
from tf2_ros import Buffer, TransformException, TransformListener
from visualization_msgs.msg import Marker, MarkerArray
from vision_msgs.msg import Detection3DArray

from .kalman import ConstantVelocityKF
from .ros_utils import run_node


class TargetTracker(Node):
    def __init__(self):
        super().__init__('target_tracker')
        self.declare_parameter('fixed_frame', 'odom')
        self.declare_parameter('robot_frame', 'base_footprint')
        self.declare_parameter('publish_rate', 30.0)
        self.declare_parameter('sigma_a', 1.5)          # m/s^2, nhiễu gia tốc của người
        self.declare_parameter('meas_std_base', 0.08)   # m, nhiễu đo ở khoảng cách 0
        self.declare_parameter('meas_std_per_m', 0.03)  # m nhiễu thêm cho mỗi mét khoảng cách
        self.declare_parameter('gate_chi2', 9.21)       # chi2(2 bậc tự do, 99%)
        self.declare_parameter('tracking_timeout', 0.5)  # s không có phát hiện -> PREDICTING
        self.declare_parameter('lost_timeout', 3.0)     # s không có phát hiện -> LOST
        self.declare_parameter('max_init_range', 6.0)   # m, chỉ khởi tạo track trong tầm này
        self.declare_parameter('reacquire_radius', 1.5)  # m, bắt lại khi đang PREDICTING
        self.declare_parameter('max_tf_wait', 0.5)      # s, chờ TF tối đa cho một phát hiện

        self.fixed = self.get_parameter('fixed_frame').value
        self.robot_frame = self.get_parameter('robot_frame').value
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)

        self.kf = None
        self.pending = deque(maxlen=30)  # phát hiện chờ TF
        self.last_meas = None   # thời điểm (giây) của phát hiện gần nhất được ghép
        self.status = 'LOST'

        self.create_subscription(Detection3DArray, '/tracking/detections', self.on_detections, 10)
        self.target_pub = self.create_publisher(Odometry, '/tracking/target', 10)
        self.status_pub = self.create_publisher(String, '/tracking/status', 10)
        self.marker_pub = self.create_publisher(MarkerArray, '/tracking/markers', 10)
        self.create_timer(1.0 / self.get_parameter('publish_rate').value, self.on_timer)

    # ---------------------------------------------------------------- đo
    def meas_std(self, rng):
        return (self.get_parameter('meas_std_base').value
                + self.get_parameter('meas_std_per_m').value * rng)

    def on_detections(self, msg):
        if msg.detections:
            self.pending.append(msg)
            self.process_pending()

    def process_pending(self):
        """Xử lý các phát hiện đang chờ khi đã có TF tại đúng stamp của ảnh.

        KHÔNG dùng lookup_transform(timeout=...): TransformListener của Jazzy mặc định nhận /tf
        trên cùng luồng với node này, chờ trong callback thì TF mới không bao giờ tới được
        (đã gặp: TF tụt lại 1-1,5 s, mất 30 s mới bắt được người).
        """
        max_wait = self.get_parameter('max_tf_wait').value
        while self.pending:
            msg = self.pending[0]
            stamp = Time.from_msg(msg.header.stamp)
            if (self.tf_buffer.can_transform(self.fixed, msg.header.frame_id, stamp)
                    and self.tf_buffer.can_transform(self.fixed, self.robot_frame, stamp)):
                self.pending.popleft()
                try:
                    tf_cam = self.tf_buffer.lookup_transform(
                        self.fixed, msg.header.frame_id, stamp)
                    tf_robot = self.tf_buffer.lookup_transform(
                        self.fixed, self.robot_frame, stamp)
                except TransformException as e:
                    self.get_logger().warn(f'Lỗi TF: {e}', throttle_duration_sec=2.0)
                    continue
                self.handle_detections(msg, tf_cam, tf_robot)
                continue
            age = (self.get_clock().now() - stamp).nanoseconds * 1e-9
            if age <= max_wait:
                break  # chờ TF tới, giữ đúng thứ tự thời gian
            self.pending.popleft()
            self.get_logger().warn(
                f'Bỏ phát hiện cũ {age:.2f} s: chưa có TF {self.fixed} tại thời điểm ảnh',
                throttle_duration_sec=2.0)

    def handle_detections(self, msg, tf_cam, tf_robot):
        stamp = Time.from_msg(msg.header.stamp)
        rx = tf_robot.transform.translation.x
        ry = tf_robot.transform.translation.y

        points = []
        for det in msg.detections:
            p = PointStamped()
            p.header = msg.header
            p.point = det.bbox.center.position
            q = do_transform_point(p, tf_cam).point
            rng = math.hypot(q.x - rx, q.y - ry)
            points.append((q.x, q.y, rng))

        t = stamp.nanoseconds * 1e-9
        if self.kf is None:
            x, y, rng = min(points, key=lambda pt: pt[2])
            if rng > self.get_parameter('max_init_range').value:
                return
            self.kf = ConstantVelocityKF((x, y), t, pos_std=self.meas_std(rng),
                                         vel_std=1.0,
                                         sigma_a=self.get_parameter('sigma_a').value)
            self.last_meas = t
            self.get_logger().info(f'Bắt đầu bám người tại ({x:.2f}, {y:.2f}), cách {rng:.2f} m')
            return

        self.kf.predict(t)
        gate = self.get_parameter('gate_chi2').value
        best = None
        for x, y, rng in points:
            d2 = self.kf.mahalanobis2((x, y), self.meas_std(rng))
            if d2 < gate and (best is None or d2 < best[0]):
                best = (d2, x, y, rng)
        if best is not None:
            _, x, y, rng = best
            self.kf.update((x, y), self.meas_std(rng))
            self.last_meas = t
            return

        # Không phát hiện nào lọt cổng. Nếu track đã mất cập nhật một lúc (đang PREDICTING),
        # rất có thể dự đoán đã trôi (vd. người đổi hướng/tốc độ, hoặc track khởi tạo từ
        # một phép đo lệch): bắt lại người gần vị trí dự đoán nhất thay vì chờ tới LOST.
        if t - self.last_meas < self.get_parameter('tracking_timeout').value:
            return
        px, py = self.kf.x[0], self.kf.x[1]
        x, y, rng = min(points, key=lambda pt: math.hypot(pt[0] - px, pt[1] - py))
        jump = math.hypot(x - px, y - py)
        if jump > self.get_parameter('reacquire_radius').value:
            return
        vx, vy = self.kf.x[2], self.kf.x[3]
        self.kf = ConstantVelocityKF((x, y), t, pos_std=self.meas_std(rng), vel_std=1.0,
                                     sigma_a=self.get_parameter('sigma_a').value)
        self.kf.x[2], self.kf.x[3] = vx, vy
        self.last_meas = t
        self.get_logger().info(f'Bắt lại người tại ({x:.2f}, {y:.2f}), lệch dự đoán {jump:.2f} m')

    # ---------------------------------------------------------------- xuất
    def on_timer(self):
        self.process_pending()
        now = self.get_clock().now()
        t = now.nanoseconds * 1e-9
        if self.kf is not None:
            age = t - self.last_meas
            if age > self.get_parameter('lost_timeout').value:
                self.get_logger().info('Mất dấu người (LOST)')
                self.kf = None
            elif age > self.get_parameter('tracking_timeout').value:
                self.status = 'PREDICTING'
            else:
                self.status = 'TRACKING'
        if self.kf is None:
            self.status = 'LOST'

        self.status_pub.publish(String(data=self.status))
        markers = MarkerArray()
        if self.kf is None:
            m = Marker(action=Marker.DELETEALL)
            markers.markers.append(m)
            self.marker_pub.publish(markers)
            return

        x, P = self.kf.predicted(t)
        odom = Odometry()
        odom.header.stamp = now.to_msg()
        odom.header.frame_id = self.fixed
        odom.child_frame_id = 'tracked_person'
        odom.pose.pose.position.x = float(x[0])
        odom.pose.pose.position.y = float(x[1])
        odom.pose.pose.orientation.w = 1.0
        cov = [0.0] * 36
        cov[0], cov[1], cov[6], cov[7] = P[0, 0], P[0, 1], P[1, 0], P[1, 1]
        cov[14] = cov[21] = cov[28] = cov[35] = 1e6  # z, roll, pitch, yaw: không ước lượng
        odom.pose.covariance = [float(c) for c in cov]
        odom.twist.twist.linear.x = float(x[2])
        odom.twist.twist.linear.y = float(x[3])
        tcov = [0.0] * 36
        tcov[0], tcov[1], tcov[6], tcov[7] = P[2, 2], P[2, 3], P[3, 2], P[3, 3]
        odom.twist.covariance = [float(c) for c in tcov]
        self.target_pub.publish(odom)

        color = (0.1, 0.9, 0.1) if self.status == 'TRACKING' else (1.0, 0.6, 0.0)
        sphere = Marker(type=Marker.CYLINDER, action=Marker.ADD, ns='target', id=0)
        sphere.header = odom.header
        sphere.pose.position.x, sphere.pose.position.y = float(x[0]), float(x[1])
        sphere.pose.position.z = 0.9
        sphere.pose.orientation.w = 1.0
        # Đường kính = 2 sigma theo trục lớn hơn, tối thiểu 0.3 m
        sigma = math.sqrt(max(P[0, 0], P[1, 1]))
        sphere.scale.x = sphere.scale.y = max(0.3, 4 * sigma)
        sphere.scale.z = 1.8
        sphere.color.r, sphere.color.g, sphere.color.b = color
        sphere.color.a = 0.35
        markers.markers.append(sphere)

        arrow = Marker(type=Marker.ARROW, action=Marker.ADD, ns='target', id=1)
        arrow.header = odom.header
        arrow.points = [Point(x=float(x[0]), y=float(x[1]), z=0.05),
                        Point(x=float(x[0] + x[2]), y=float(x[1] + x[3]), z=0.05)]
        arrow.scale.x, arrow.scale.y, arrow.scale.z = 0.04, 0.08, 0.1
        arrow.color.r, arrow.color.g, arrow.color.b = color
        arrow.color.a = 1.0
        markers.markers.append(arrow)
        self.marker_pub.publish(markers)


def main():
    run_node(TargetTracker)


if __name__ == '__main__':
    main()
