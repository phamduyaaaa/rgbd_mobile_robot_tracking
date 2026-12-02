"""Node đánh giá: so ước lượng của tracker với vị trí thật của actor, ghi CSV, in thống kê.

Vị trí thật tính lại từ waypoint trong file world (xem actor_trajectory.py), theo thời gian
mô phỏng. Đổi từ world sang odom bằng tham số odom_origin = [x, y, yaw] của frame odom
trong world (robot spawn ở gốc, nhìn theo +x -> [0, 0, 0]). Bỏ qua sai số trôi của odometry
(mô phỏng trên nền phẳng, bánh bám tốt nên trôi rất nhỏ).

Ra:  /tracking/ground_truth (geometry_msgs/PoseStamped, frame odom)
     /tracking/ground_truth_marker (visualization_msgs/Marker)
     CSV: <log_dir>/tracking_YYYYmmdd_HHMMSS.csv, một dòng mỗi chu kỳ
"""
import csv
import math
import os
import time

import numpy as np
from geometry_msgs.msg import PoseStamped, Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from std_msgs.msg import String
from visualization_msgs.msg import Marker

from .actor_trajectory import load_actor_trajectory
from .person_follower_node import yaw_from_quaternion
from .ros_utils import run_node

FIELDS = ['t', 'status', 'follower_state',
          'gt_x', 'gt_y', 'gt_vx', 'gt_vy',
          'est_x', 'est_y', 'est_vx', 'est_vy', 'est_err',
          'robot_x', 'robot_y', 'robot_yaw',
          'gt_dist', 'gt_bearing', 'in_fov', 'cmd_v', 'cmd_w']


class Evaluator(Node):
    def __init__(self):
        super().__init__('tracking_evaluator')
        self.declare_parameter('world_file', '')
        self.declare_parameter('actor_name', 'person')
        self.declare_parameter('odom_origin', [0.0, 0.0, 0.0])
        self.declare_parameter('rate', 20.0)
        self.declare_parameter('desired_distance', 1.0)
        self.declare_parameter('camera_half_fov', 0.5236)  # rad, 60 độ / 2
        self.declare_parameter('log_dir', '~/.ros/tracking_logs')
        self.declare_parameter('summary_period', 15.0)

        world = self.get_parameter('world_file').value
        actor = self.get_parameter('actor_name').value
        self.traj = load_actor_trajectory(world, actor)
        self.get_logger().info(
            f'Ground truth: actor "{actor}", chu kỳ {self.traj.duration:.1f} s, '
            f'tension {self.traj.tension}')
        ox, oy, oyaw = self.get_parameter('odom_origin').value
        self.origin = (ox, oy, oyaw)

        self.target = None
        self.status = 'LOST'
        self.follower_state = ''
        self.odom = None
        self.cmd = Twist()
        self.rows = []
        self.started = False

        log_dir = os.path.expanduser(self.get_parameter('log_dir').value)
        os.makedirs(log_dir, exist_ok=True)
        self.csv_path = os.path.join(log_dir, time.strftime('tracking_%Y%m%d_%H%M%S.csv'))
        self.csv_file = open(self.csv_path, 'w', newline='')
        self.writer = csv.DictWriter(self.csv_file, fieldnames=FIELDS)
        self.writer.writeheader()
        self.get_logger().info(f'Ghi log vào {self.csv_path}')

        self.create_subscription(Odometry, '/tracking/target', self.on_target, 10)
        self.create_subscription(String, '/tracking/status',
                                 lambda m: setattr(self, 'status', m.data), 10)
        self.create_subscription(String, '/tracking/follower_state',
                                 lambda m: setattr(self, 'follower_state', m.data), 10)
        self.create_subscription(Odometry, '/odom', lambda m: setattr(self, 'odom', m), 10)
        self.create_subscription(Twist, '/cmd_vel', lambda m: setattr(self, 'cmd', m), 10)
        self.gt_pub = self.create_publisher(PoseStamped, '/tracking/ground_truth', 10)
        self.marker_pub = self.create_publisher(Marker, '/tracking/ground_truth_marker', 10)
        self.create_timer(1.0 / self.get_parameter('rate').value, self.on_timer)
        self.create_timer(self.get_parameter('summary_period').value, self.log_summary)

    def on_target(self, msg):
        self.target = msg

    def world_to_odom(self, x, y):
        ox, oy, oyaw = self.origin
        dx, dy = x - ox, y - oy
        c, s = math.cos(oyaw), math.sin(oyaw)
        return c * dx + s * dy, -s * dx + c * dy

    def on_timer(self):
        now = self.get_clock().now()
        t = now.nanoseconds * 1e-9
        if t <= 0.0:
            return  # chưa có /clock
        wx, wy, _, wyaw = self.traj.pose_at(t)
        wvx, wvy = self.traj.velocity_at(t)
        gx, gy = self.world_to_odom(wx, wy)
        c, s = math.cos(self.origin[2]), math.sin(self.origin[2])
        gvx, gvy = c * wvx + s * wvy, -s * wvx + c * wvy

        gt = PoseStamped()
        gt.header.stamp = now.to_msg()
        gt.header.frame_id = 'odom'
        gt.pose.position.x, gt.pose.position.y = gx, gy
        yaw = wyaw - self.origin[2]
        gt.pose.orientation.z = math.sin(yaw / 2)
        gt.pose.orientation.w = math.cos(yaw / 2)
        self.gt_pub.publish(gt)

        m = Marker(type=Marker.CYLINDER, action=Marker.ADD, ns='ground_truth', id=0)
        m.header = gt.header
        m.pose.position.x, m.pose.position.y, m.pose.position.z = gx, gy, 0.9
        m.pose.orientation.w = 1.0
        m.scale.x = m.scale.y = 0.15
        m.scale.z = 1.8
        m.color.r, m.color.g, m.color.b, m.color.a = 0.2, 0.4, 1.0, 0.8
        self.marker_pub.publish(m)

        if self.odom is None:
            return
        # Bắt đầu ghi từ lần đầu tracker bám được người
        if not self.started:
            if self.status != 'TRACKING':
                return
            self.started = True
            self.get_logger().info(f'Bắt đầu đánh giá tại t = {t:.1f} s')

        p = self.odom.pose.pose
        rx, ry, ryaw = p.position.x, p.position.y, yaw_from_quaternion(p.orientation)
        ddx, ddy = gx - rx, gy - ry
        dist = math.hypot(ddx, ddy)
        bearing = math.atan2(ddy, ddx) - ryaw
        bearing = math.atan2(math.sin(bearing), math.cos(bearing))

        row = dict(t=round(t, 3), status=self.status, follower_state=self.follower_state,
                   gt_x=gx, gt_y=gy, gt_vx=gvx, gt_vy=gvy,
                   est_x='', est_y='', est_vx='', est_vy='', est_err='',
                   robot_x=rx, robot_y=ry, robot_yaw=ryaw,
                   gt_dist=dist, gt_bearing=bearing,
                   in_fov=int(abs(bearing) < self.get_parameter('camera_half_fov').value),
                   cmd_v=self.cmd.linear.x, cmd_w=self.cmd.angular.z)
        if self.status != 'LOST' and self.target is not None:
            ex = self.target.pose.pose.position.x
            ey = self.target.pose.pose.position.y
            row.update(est_x=ex, est_y=ey,
                       est_vx=self.target.twist.twist.linear.x,
                       est_vy=self.target.twist.twist.linear.y,
                       est_err=math.hypot(ex - gx, ey - gy))
        self.writer.writerow({k: (f'{v:.4f}' if isinstance(v, float) else v)
                              for k, v in row.items()})
        self.csv_file.flush()
        self.rows.append(row)

    def summary(self):
        rows = self.rows
        if not rows:
            return 'Chưa có dữ liệu (tracker chưa bám được người)'
        n = len(rows)
        est = [r for r in rows if r['est_err'] != '']
        pos_err = np.array([r['est_err'] for r in est]) if est else np.array([np.nan])
        vel_err = np.array([math.hypot(r['est_vx'] - r['gt_vx'], r['est_vy'] - r['gt_vy'])
                            for r in est]) if est else np.array([np.nan])
        d_ref = self.get_parameter('desired_distance').value
        dist_err = np.array([r['gt_dist'] - d_ref for r in rows])
        bearing = np.degrees(np.array([abs(r['gt_bearing']) for r in rows]))
        pct = {s: 100.0 * sum(r['status'] == s for r in rows) / n
               for s in ('TRACKING', 'PREDICTING', 'LOST')}
        fov = 100.0 * sum(r['in_fov'] for r in rows) / n
        dur = rows[-1]['t'] - rows[0]['t']
        return (
            f'{dur:.0f} s, {n} mẫu | '
            f'ước lượng vị trí: RMSE {np.sqrt(np.mean(pos_err**2)):.3f} m, '
            f'max {np.max(pos_err):.3f} m | '
            f'vận tốc: RMSE {np.sqrt(np.mean(vel_err**2)):.3f} m/s | '
            f'khoảng cách (mong muốn {d_ref:.2f} m): sai số TB {np.mean(dist_err):+.3f} m, '
            f'RMSE {np.sqrt(np.mean(dist_err**2)):.3f} m, '
            f'min {d_ref + np.min(dist_err):.2f} m, max {d_ref + np.max(dist_err):.2f} m | '
            f'góc lệch TB {np.mean(bearing):.1f} độ | trong FOV {fov:.1f}% | '
            f'TRACKING {pct["TRACKING"]:.1f}%, PREDICTING {pct["PREDICTING"]:.1f}%, '
            f'LOST {pct["LOST"]:.1f}%')

    def write_summary(self):
        text = self.summary()
        with open(self.csv_path.replace('.csv', '_summary.txt'), 'w') as f:
            f.write(text + '\n')
        return text

    def log_summary(self):
        # Ghi file định kỳ: Ctrl+C trong terminal gửi SIGINT cho cả nhóm tiến trình (thêm một
        # lần nữa từ launch), node có thể bị ngắt giữa chừng lúc tắt
        self.get_logger().info(self.write_summary())

    def close(self):
        try:
            self.csv_file.close()
            text = self.write_summary()
            print(f'[tracking_evaluator] {text}\n[tracking_evaluator] CSV: {self.csv_path}',
                  flush=True)
        except KeyboardInterrupt:
            pass


def main():
    run_node(Evaluator, on_exit=lambda node: node.close())


if __name__ == '__main__':
    main()
