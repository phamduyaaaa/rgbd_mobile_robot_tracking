"""Test các module thuần Python (không cần ROS đang chạy).

Chạy:  colcon test --packages-select da_cdt_tracking
hoặc:  cd da_cdt_tracking && python3 -m pytest test -q
"""
import math
import os

import numpy as np
import pytest

from da_cdt_tracking.actor_trajectory import ActorTrajectory, load_actor_trajectory
from da_cdt_tracking.kalman import ConstantVelocityKF
from da_cdt_tracking.perception import backproject, estimate_depth
from da_cdt_tracking.pid import PID, slew
from da_cdt_tracking.yolo_onnx import letterbox, postprocess

WORLD = os.path.join(os.path.dirname(__file__), '..', 'worlds', 'tracking_world.sdf')


# ------------------------------------------------------------------ PID
def test_pid_proportional_and_limits():
    pid = PID(2.0, out_min=-1.0, out_max=1.0)
    assert pid.update(0.3, 0.05) == pytest.approx(0.6)
    assert pid.update(5.0, 0.05) == 1.0
    assert pid.update(-5.0, 0.05) == -1.0


def test_pid_integral_antiwindup():
    pid = PID(0.0, ki=1.0, out_min=-1.0, out_max=1.0)
    for _ in range(1000):
        pid.update(1.0, 0.1)   # bão hoà rất lâu
    # Tích phân không được phình vô hạn: đổi dấu sai số thì ra khỏi bão hoà nhanh
    assert pid.integral <= 1.0 + 1e-9
    out = None
    for _ in range(15):
        out = pid.update(-1.0, 0.1)
    assert out < 0.0


def test_slew():
    assert slew(0.0, 1.0, 0.8, 0.1) == pytest.approx(0.08)
    assert slew(0.5, 0.0, 0.8, 0.1) == pytest.approx(0.42)
    assert slew(0.5, 0.52, 0.8, 0.1) == pytest.approx(0.52)


# ------------------------------------------------------------------ Kalman
def test_kalman_estimates_constant_velocity():
    rng = np.random.default_rng(0)
    # Dữ liệu vận tốc không đổi -> nhiễu gia tốc nhỏ là đúng mô hình
    kf = ConstantVelocityKF((0.0, 0.0), 0.0, pos_std=0.1, sigma_a=0.1)
    v = np.array([0.4, -0.2])
    for k in range(1, 200):
        t = k / 15.0
        z = v * t + rng.normal(0, 0.05, 2)
        kf.predict(t)
        kf.update(z, 0.05)
    assert kf.x[2:] == pytest.approx(v, abs=0.05)
    x_pred, _ = kf.predicted(kf.stamp + 1.0)
    assert x_pred[:2] == pytest.approx(v * (kf.stamp + 1.0), abs=0.1)


def test_kalman_predicted_does_not_mutate():
    kf = ConstantVelocityKF((1.0, 2.0), 0.0, pos_std=0.1)
    x0, P0 = kf.x.copy(), kf.P.copy()
    kf.predicted(3.0)
    assert np.array_equal(kf.x, x0) and np.array_equal(kf.P, P0)


def test_kalman_gate_rejects_far_detection():
    kf = ConstantVelocityKF((0.0, 0.0), 0.0, pos_std=0.1)
    assert kf.mahalanobis2((0.05, 0.0), 0.1) < 9.21
    assert kf.mahalanobis2((2.0, 0.0), 0.1) > 9.21


# ------------------------------------------------------------------ quỹ đạo actor
def test_trajectory_tension1_straight_smoothstep():
    tr = ActorTrajectory([0, 10], [[0, 0, 1], [4, 0, 1]], [0, 0], tension=1.0, loop=False)
    for t in np.linspace(0, 10, 21):
        x, y, z, _ = tr.pose_at(t)
        s = t / 10
        assert y == pytest.approx(0.0)
        assert x == pytest.approx(4 * (3 * s * s - 2 * s ** 3))
    assert tr.velocity_at(0.0)[0] == pytest.approx(0.0, abs=1e-2)  # đứng yên tại waypoint


def test_trajectory_loop_and_delay():
    tr = ActorTrajectory([0, 5, 10], [[0, 0, 1], [1, 0, 1], [0, 0, 1]], [0, 0, 0],
                         tension=1.0, loop=True, delay_start=2.0)
    assert tr.pose_at(1.0)[:2] == pytest.approx((0.0, 0.0))
    assert tr.pose_at(7.0)[0] == pytest.approx(1.0)
    assert tr.pose_at(17.0)[0] == pytest.approx(tr.pose_at(7.0)[0])


def test_load_world_trajectory():
    tr = load_actor_trajectory(WORLD, 'person')
    assert tr.duration == pytest.approx(34.0)
    assert tr.tension == 1.0
    assert tr.pose_at(0.0)[:2] == pytest.approx((2.0, 0.0))
    assert tr.pose_at(7.5)[:2] == pytest.approx((5.0, 0.0))
    assert tr.pose_at(16.0)[:2] == pytest.approx((5.0, 3.0))
    # Giữa cạnh dưới: đi thẳng, y = 0
    assert tr.pose_at(3.75)[1] == pytest.approx(0.0)
    assert tr.pose_at(3.75)[0] == pytest.approx(3.5)


# ------------------------------------------------------------------ hình học
def test_estimate_depth_ignores_background():
    depth = np.full((240, 320), 6.0, dtype=np.float32)   # tường phía sau
    depth[60:200, 140:180] = 2.0                         # người
    depth[0:5, :] = np.nan
    z = estimate_depth(depth, (120, 50, 200, 230))        # bbox rộng hơn người
    assert z == pytest.approx(2.0)


def test_estimate_depth_legs_only():
    """Người đứng gần, camera thấp: chỉ thấy 2 chân, giữa 2 chân là nền xa (lỗi gặp khi chạy)."""
    depth = np.full((240, 320), 7.0, dtype=np.float32)   # nền xa
    depth[0:150, 70:100] = 1.35                          # chân trái
    depth[0:150, 115:140] = 1.35                         # chân phải
    z = estimate_depth(depth, (40, 0, 148, 152))         # bbox như ảnh debug thật
    assert z == pytest.approx(1.35)


def test_estimate_depth_none_when_invalid():
    depth = np.full((240, 320), np.inf, dtype=np.float32)
    assert estimate_depth(depth, (100, 50, 200, 230)) is None


def test_backproject_center():
    assert backproject(160, 120, 2.0, 277.0, 277.0, 160, 120) == pytest.approx((0, 0, 2.0))
    X, _, _ = backproject(160 + 277, 120, 2.0, 277.0, 277.0, 160, 120)
    assert X == pytest.approx(2.0)


# ------------------------------------------------------------------ hậu xử lý YOLO
def test_letterbox_and_postprocess_roundtrip():
    img = np.zeros((240, 320, 3), dtype=np.uint8)
    lb, scale, pad = letterbox(img, 320)
    assert lb.shape == (320, 320, 3) and scale == 1.0 and pad == (0, 40)
    # Giả lập đầu ra 84 x N: 1 hộp người, 1 hộp trùng (bị NMS bỏ), 1 hộp xe hơi
    out = np.zeros((1, 84, 3), dtype=np.float32)
    out[0, :4, 0] = [100, 140, 40, 120]   # cx, cy, w, h trong ảnh letterbox
    out[0, 4, 0] = 0.9
    out[0, :4, 1] = [102, 141, 40, 118]
    out[0, 4, 1] = 0.8
    out[0, :4, 2] = [250, 200, 60, 40]
    out[0, 4 + 2, 2] = 0.95               # lớp 2 = car
    dets = postprocess(out, scale, pad, img.shape, [0], 0.4, 0.5)
    assert len(dets) == 1
    x1, y1, x2, y2, score, cls = dets[0]
    assert (x1, y1, x2, y2) == pytest.approx((80, 40, 120, 160))
    assert score == pytest.approx(0.9) and cls == 0
    assert math.isclose(len(postprocess(out, scale, pad, img.shape, None, 0.4, 0.5)), 2)
