"""Bộ lọc Kalman mô hình vận tốc không đổi (constant velocity) trên mặt phẳng.

Trạng thái x = [px, py, vx, vy] trong frame cố định (odom). Đo được z = [px, py].
Nhiễu quá trình: gia tốc trắng với độ lệch chuẩn sigma_a (m/s^2), ma trận Q rời rạc chuẩn.
Không phụ thuộc ROS.
"""
import numpy as np

H = np.array([[1.0, 0.0, 0.0, 0.0],
              [0.0, 1.0, 0.0, 0.0]])


def transition(dt):
    F = np.eye(4)
    F[0, 2] = dt
    F[1, 3] = dt
    return F


def process_noise(dt, sigma_a):
    q = sigma_a ** 2
    dt2 = dt * dt
    dt3 = dt2 * dt
    dt4 = dt3 * dt
    Q1 = np.array([[dt4 / 4.0, dt3 / 2.0],
                   [dt3 / 2.0, dt2]]) * q
    Q = np.zeros((4, 4))
    # Ghép 2 trục độc lập: chỉ số (p, v) của trục x là (0, 2), trục y là (1, 3)
    for axis in (0, 1):
        idx = [axis, axis + 2]
        Q[np.ix_(idx, idx)] = Q1
    return Q


class ConstantVelocityKF:
    def __init__(self, position, stamp, pos_std, vel_std=1.0, sigma_a=1.0):
        self.x = np.array([position[0], position[1], 0.0, 0.0], dtype=float)
        self.P = np.diag([pos_std ** 2, pos_std ** 2, vel_std ** 2, vel_std ** 2])
        self.stamp = stamp
        self.sigma_a = sigma_a

    def predicted(self, stamp):
        """Trạng thái và hiệp phương sai dự đoán tới thời điểm stamp, KHÔNG thay đổi bộ lọc."""
        dt = stamp - self.stamp
        if dt <= 0.0:
            return self.x.copy(), self.P.copy()
        F = transition(dt)
        return F @ self.x, F @ self.P @ F.T + process_noise(dt, self.sigma_a)

    def predict(self, stamp):
        """Đưa bộ lọc tới thời điểm stamp. Bỏ qua nếu stamp cũ hơn (đo đến trễ)."""
        if stamp > self.stamp:
            self.x, self.P = self.predicted(stamp)
            self.stamp = stamp

    def innovation(self, z, meas_std):
        """Trả về (y, S): sai lệch đo và hiệp phương sai của nó, ở trạng thái hiện tại."""
        R = np.eye(2) * meas_std ** 2
        y = np.asarray(z, dtype=float) - H @ self.x
        S = H @ self.P @ H.T + R
        return y, S

    def mahalanobis2(self, z, meas_std):
        y, S = self.innovation(z, meas_std)
        return float(y @ np.linalg.solve(S, y))

    def update(self, z, meas_std):
        y, S = self.innovation(z, meas_std)
        K = self.P @ H.T @ np.linalg.inv(S)
        self.x = self.x + K @ y
        # Dạng Joseph: giữ P đối xứng, xác định dương
        I_KH = np.eye(4) - K @ H
        R = np.eye(2) * meas_std ** 2
        self.P = I_KH @ self.P @ I_KH.T + K @ R @ K.T
