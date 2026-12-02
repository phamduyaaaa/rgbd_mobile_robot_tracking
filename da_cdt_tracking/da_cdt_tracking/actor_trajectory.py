"""Tính lại vị trí thật (ground truth) của actor Gazebo chạy theo <script><trajectory>.

Gazebo Harmonic không publish pose của actor kiểu này (pose chỉ được tính ở phía render),
nên ta đọc waypoint từ file world và nội suy giống hệt Gazebo:
- gz-common PoseAnimation: tìm 2 keyframe kề nhau, t = (time - t1) / (t2 - t1) tuyến tính.
- gz-math Spline: đường cong Hermite bậc 3 giữa 2 waypoint, tiếp tuyến kiểu Catmull-Rom
  nhân (1 - tension). tension = 1 -> tiếp tuyến bằng 0 -> đi THẲNG giữa 2 waypoint,
  vận tốc dạng smoothstep (bằng 0 tại mỗi waypoint).
- gz-sim SceneManager: trước delay_start giữ waypoint đầu; loop thì quay vòng theo tổng
  thời gian quỹ đạo.
Chỉ hỗ trợ actor có 1 trajectory (đủ cho world của đồ án). Không phụ thuộc ROS.
"""
import math
import xml.etree.ElementTree as ET

import numpy as np


class ActorTrajectory:
    def __init__(self, times, positions, yaws, tension=0.0, loop=True, delay_start=0.0):
        if len(times) < 2:
            raise ValueError('Cần ít nhất 2 waypoint')
        order = np.argsort(times)
        self.times = np.asarray(times, dtype=float)[order]
        self.points = np.asarray(positions, dtype=float)[order]
        self.yaws = np.asarray(yaws, dtype=float)[order]
        # Gazebo đặt keyframe tại (time - thời điểm waypoint đầu)
        self.times = self.times - self.times[0]
        self.duration = float(self.times[-1])
        self.tension = min(max(tension, 0.0), 1.0)
        self.loop = loop
        self.delay_start = delay_start
        self.tangents = self._tangents()

    def _tangents(self):
        """Giống gz::math::Spline::RecalcTangents()."""
        p = self.points
        n = len(p)
        k = 1.0 - self.tension
        closed = np.allclose(p[0], p[-1])
        tan = np.zeros_like(p)
        for i in range(n):
            if i == 0:
                tan[i] = (0.5 * (p[1] - p[n - 2]) if closed else 0.5 * (p[1] - p[0])) * k
            elif i == n - 1:
                tan[i] = tan[0] if closed else 0.5 * (p[i] - p[i - 1]) * k
            else:
                tan[i] = 0.5 * (p[i + 1] - p[i - 1]) * k
        return tan

    def _local_time(self, sim_time):
        t = sim_time - self.delay_start
        if t <= 0.0:
            return 0.0
        if self.loop and self.duration > 0.0:
            return math.fmod(t, self.duration)
        return min(t, self.duration)

    def pose_at(self, sim_time):
        """Trả về (x, y, z, yaw) của actor tại thời gian mô phỏng sim_time (giây)."""
        t = self._local_time(sim_time)
        i = int(np.searchsorted(self.times, t, side='right')) - 1
        i = min(max(i, 0), len(self.times) - 2)
        t1, t2 = self.times[i], self.times[i + 1]
        s = 0.0 if t2 <= t1 else (t - t1) / (t2 - t1)
        s = min(max(s, 0.0), 1.0)
        s2, s3 = s * s, s * s * s
        h00 = 2 * s3 - 3 * s2 + 1
        h10 = s3 - 2 * s2 + s
        h01 = -2 * s3 + 3 * s2
        h11 = s3 - s2
        p = (h00 * self.points[i] + h10 * self.tangents[i]
             + h01 * self.points[i + 1] + h11 * self.tangents[i + 1])
        # Hướng: nội suy góc ngắn nhất (chỉ dùng để vẽ, không ảnh hưởng vị trí)
        dyaw = math.atan2(math.sin(self.yaws[i + 1] - self.yaws[i]),
                          math.cos(self.yaws[i + 1] - self.yaws[i]))
        yaw = self.yaws[i] + dyaw * s
        return float(p[0]), float(p[1]), float(p[2]), math.atan2(math.sin(yaw), math.cos(yaw))

    def velocity_at(self, sim_time, h=1e-3):
        x1, y1, _, _ = self.pose_at(sim_time - h)
        x2, y2, _, _ = self.pose_at(sim_time + h)
        return (x2 - x1) / (2 * h), (y2 - y1) / (2 * h)


def _floats(text):
    return [float(v) for v in text.split()]


def load_actor_trajectory(world_file, actor_name):
    """Đọc trajectory đầu tiên của <actor name=actor_name> trong file SDF."""
    root = ET.parse(world_file).getroot()
    for actor in root.iter('actor'):
        if actor.get('name') != actor_name:
            continue
        script = actor.find('script')
        if script is None:
            raise ValueError(f'Actor "{actor_name}" không có <script>')
        loop = (script.findtext('loop', 'true').strip().lower() in ('true', '1'))
        delay = float(script.findtext('delay_start', '0'))
        traj = script.find('trajectory')
        if traj is None:
            raise ValueError(f'Actor "{actor_name}" không có <trajectory>')
        tension = float(traj.get('tension', '0'))
        times, positions, yaws = [], [], []
        for wp in traj.findall('waypoint'):
            times.append(float(wp.findtext('time')))
            pose = _floats(wp.findtext('pose'))
            positions.append(pose[0:3])
            yaws.append(pose[5])
        return ActorTrajectory(times, positions, yaws, tension, loop, delay)
    raise ValueError(f'Không tìm thấy actor "{actor_name}" trong {world_file}')
