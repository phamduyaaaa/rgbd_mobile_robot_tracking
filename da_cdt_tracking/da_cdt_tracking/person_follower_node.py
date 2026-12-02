"""Node điều khiển robot bám theo người bằng 2 bộ PID.

Đổi vị trí người (frame odom, từ target_tracker) sang frame robot -> khoảng cách d, góc lệch th.
  - PID góc:      omega = PID(th)            (giữ người ở giữa khung hình)
  - PID khoảng cách: v = PID(d - d_ref)     (giữ khoảng cách mong muốn)
  - v giảm dần về 0 khi |th| lớn: quay về phía người trước rồi mới tiến, vì camera chỉ có
    FOV ngang 60 độ, tiến khi lệch nhiều dễ làm người ra khỏi khung hình.
  - Giới hạn gia tốc (slew rate): robot chổng đầu nếu tăng tốc > ~1.2 m/s^2 (xem URDF).

Máy trạng thái:
  FOLLOW  tracker báo TRACKING/PREDICTING -> bám
  SEARCH  tracker báo LOST sau khi đã thấy người -> quay tại chỗ về phía thấy lần cuối
  IDLE    chưa từng thấy người, hoặc tìm quá search_timeout -> đứng yên

Tắt bám (để lái tay bằng teleop):  ros2 param set /person_follower enabled false

Vào:  /tracking/target (nav_msgs/Odometry), /tracking/status (std_msgs/String), TF
Ra:   /cmd_vel (geometry_msgs/Twist), /tracking/follower_state (std_msgs/String)
"""
import math

from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rcl_interfaces.msg import SetParametersResult
from rclpy.node import Node
from rclpy.time import Time
from std_msgs.msg import String
from tf2_ros import Buffer, TransformException, TransformListener

from .pid import PID, slew
from .ros_utils import run_node


def yaw_from_quaternion(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class PersonFollower(Node):
    def __init__(self):
        super().__init__('person_follower')
        p = self.declare_parameter
        p('enabled', True)
        p('rate', 20.0)
        p('fixed_frame', 'odom')
        p('robot_frame', 'base_footprint')
        p('desired_distance', 1.0)
        p('stop_distance', 0.5)        # gần hơn thì không tiến nữa
        p('distance_deadband', 0.05)
        p('max_linear', 0.45)
        p('max_reverse', 0.15)
        p('max_angular', 1.5)
        p('max_linear_accel', 0.8)     # < 1.2 m/s^2 để robot không chổng đầu
        p('max_angular_accel', 3.0)
        p('heading_slowdown_start', 0.35)  # rad: lệch hơn mức này thì bắt đầu giảm v
        p('heading_slowdown_stop', 0.9)    # rad: lệch hơn mức này thì v = 0 (chỉ quay)
        p('linear_kp', 0.8)
        p('linear_ki', 0.05)
        p('linear_kd', 0.1)
        p('angular_kp', 2.0)
        p('angular_ki', 0.0)
        p('angular_kd', 0.15)
        p('search_angular', 0.6)
        p('search_timeout', 15.0)
        p('target_timeout', 0.5)       # s: /tracking/target cũ hơn mức này coi như không có

        self.pid_lin = PID(0, 0, 0)
        self.pid_ang = PID(0, 0, 0)
        self.load_gains()
        self.add_on_set_parameters_callback(self.on_params)

        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.target = None
        self.target_time = None
        self.tracker_status = 'LOST'
        self.state = 'IDLE'
        self.seen_once = False
        self.last_bearing = 0.0
        self.search_start = None
        self.v = 0.0
        self.w = 0.0
        self.last_t = None
        self.was_enabled = True

        self.create_subscription(Odometry, '/tracking/target', self.on_target, 10)
        self.create_subscription(String, '/tracking/status', self.on_status, 10)
        self.cmd_pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.state_pub = self.create_publisher(String, '/tracking/follower_state', 10)
        self.create_timer(1.0 / self.get_parameter('rate').value, self.on_timer)

    def load_gains(self, overrides=None):
        g = {n: self.get_parameter(n).value for n in (
            'linear_kp', 'linear_ki', 'linear_kd', 'angular_kp', 'angular_ki', 'angular_kd',
            'max_linear', 'max_reverse', 'max_angular')}
        if overrides:
            g.update(overrides)
        self.pid_lin = PID(g['linear_kp'], g['linear_ki'], g['linear_kd'],
                           out_min=-g['max_reverse'], out_max=g['max_linear'],
                           i_limit=0.5, d_filter=0.7)
        self.pid_ang = PID(g['angular_kp'], g['angular_ki'], g['angular_kd'],
                           out_min=-g['max_angular'], out_max=g['max_angular'],
                           i_limit=0.5, d_filter=0.7)

    def on_params(self, params):
        """Cho phép chỉnh hệ số PID lúc đang chạy: ros2 param set /person_follower linear_kp 1.0"""
        changed = {pp.name: pp.value for pp in params}
        if any(n.endswith(('_kp', '_ki', '_kd')) or n.startswith('max_') for n in changed):
            self.load_gains(changed)
        return SetParametersResult(successful=True)

    def on_target(self, msg):
        self.target = msg
        self.target_time = self.get_clock().now()

    def on_status(self, msg):
        self.tracker_status = msg.data

    def set_state(self, state):
        if state != self.state:
            self.get_logger().info(f'{self.state} -> {state}')
            self.state = state
            self.pid_lin.reset()
            self.pid_ang.reset()
            self.search_start = self.get_clock().now() if state == 'SEARCH' else None

    def on_timer(self):
        now = self.get_clock().now()
        t = now.nanoseconds * 1e-9
        dt = 0.0 if self.last_t is None else t - self.last_t
        self.last_t = t

        if not self.get_parameter('enabled').value:
            if self.was_enabled:
                self.cmd_pub.publish(Twist())
                self.v = self.w = 0.0
                self.set_state('IDLE')
                self.get_logger().info('Đã tắt bám, nhường /cmd_vel cho node khác')
            self.was_enabled = False
            return
        self.was_enabled = True

        fresh = (self.target is not None and self.target_time is not None
                 and (now - self.target_time).nanoseconds * 1e-9
                 < self.get_parameter('target_timeout').value)
        have_target = fresh and self.tracker_status in ('TRACKING', 'PREDICTING')

        v_cmd, w_cmd = 0.0, 0.0
        if have_target:
            try:
                tf = self.tf_buffer.lookup_transform(
                    self.get_parameter('fixed_frame').value,
                    self.get_parameter('robot_frame').value, Time())
            except TransformException as e:
                self.get_logger().warn(f'Không có TF robot: {e}', throttle_duration_sec=2.0)
                tf = None
            if tf is not None:
                self.set_state('FOLLOW')
                self.seen_once = True
                rx = tf.transform.translation.x
                ry = tf.transform.translation.y
                ryaw = yaw_from_quaternion(tf.transform.rotation)
                gx = self.target.pose.pose.position.x - rx
                gy = self.target.pose.pose.position.y - ry
                # Vị trí người trong frame robot
                dx = math.cos(ryaw) * gx + math.sin(ryaw) * gy
                dy = -math.sin(ryaw) * gx + math.cos(ryaw) * gy
                dist = math.hypot(dx, dy)
                bearing = math.atan2(dy, dx)
                self.last_bearing = bearing

                w_cmd = self.pid_ang.update(bearing, dt)

                err = dist - self.get_parameter('desired_distance').value
                if abs(err) < self.get_parameter('distance_deadband').value:
                    err = 0.0
                v_cmd = self.pid_lin.update(err, dt)
                a0 = self.get_parameter('heading_slowdown_start').value
                a1 = self.get_parameter('heading_slowdown_stop').value
                k = min(1.0, max(0.0, (a1 - abs(bearing)) / max(1e-6, a1 - a0)))
                v_cmd *= k
                if dist < self.get_parameter('stop_distance').value:
                    v_cmd = min(v_cmd, 0.0)
        elif self.seen_once and self.state in ('FOLLOW', 'SEARCH'):
            self.set_state('SEARCH')
            elapsed = (now - self.search_start).nanoseconds * 1e-9
            if elapsed > self.get_parameter('search_timeout').value:
                self.get_logger().info('Tìm không thấy người, dừng lại')
                self.set_state('IDLE')
            else:
                w_cmd = math.copysign(self.get_parameter('search_angular').value,
                                      self.last_bearing)
        else:
            self.set_state('IDLE')

        self.v = slew(self.v, v_cmd, self.get_parameter('max_linear_accel').value, dt)
        self.w = slew(self.w, w_cmd, self.get_parameter('max_angular_accel').value, dt)
        cmd = Twist()
        cmd.linear.x = self.v
        cmd.angular.z = self.w
        self.cmd_pub.publish(cmd)
        self.state_pub.publish(String(data=self.state))


def _stop_robot(node):
    # Cố gửi lệnh dừng khi tắt node. Nếu context đã bị SIGINT shutdown thì không gửi được:
    # trong mô phỏng Gazebo tắt cùng lúc nên không sao; trên robot thật driver động cơ phải
    # tự dừng khi không nhận /cmd_vel quá vài trăm ms.
    try:
        node.cmd_pub.publish(Twist())
    except Exception:
        pass


def main():
    run_node(PersonFollower, on_exit=_stop_robot)


if __name__ == '__main__':
    main()
