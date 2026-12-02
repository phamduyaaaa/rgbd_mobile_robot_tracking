"""Bộ điều khiển PID rời rạc, không phụ thuộc ROS (để test được bằng pytest).

- Khâu I có chống bão hoà (anti-windup): kẹp tích phân trong [-i_limit, i_limit] và
  không tích thêm khi đầu ra đã bão hoà cùng chiều với sai số.
- Khâu D tính trên sai số, có lọc thông thấp bậc 1 (d_filter trong [0, 1)), vì sai số
  đo từ camera nhảy theo từng khung hình.
"""
import math


class PID:
    def __init__(self, kp, ki=0.0, kd=0.0, out_min=-math.inf, out_max=math.inf,
                 i_limit=math.inf, d_filter=0.0):
        if out_min > out_max:
            raise ValueError('out_min > out_max')
        if not 0.0 <= d_filter < 1.0:
            raise ValueError('d_filter phải trong [0, 1)')
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.out_min = out_min
        self.out_max = out_max
        self.i_limit = abs(i_limit)
        self.d_filter = d_filter
        self.reset()

    def reset(self):
        self.integral = 0.0
        self.prev_error = None
        self.d_term = 0.0

    def update(self, error, dt):
        """Trả về đầu ra điều khiển. dt <= 0 thì bỏ qua khâu I và D của bước này."""
        p = self.kp * error

        if dt > 0.0 and self.prev_error is not None:
            raw_d = (error - self.prev_error) / dt
            self.d_term = self.d_filter * self.d_term + (1.0 - self.d_filter) * raw_d
        self.prev_error = error

        if dt > 0.0 and self.ki != 0.0:
            candidate = self.integral + error * dt
            candidate = max(-self.i_limit, min(self.i_limit, candidate))
            unsat = p + self.ki * candidate + self.kd * self.d_term
            # Chống bão hoà: chỉ tích tiếp nếu không đẩy đầu ra vượt giới hạn thêm nữa
            if (unsat > self.out_max and error > 0) or (unsat < self.out_min and error < 0):
                pass
            else:
                self.integral = candidate

        out = p + self.ki * self.integral + self.kd * self.d_term
        return max(self.out_min, min(self.out_max, out))


def slew(current, target, max_rate, dt):
    """Giới hạn tốc độ thay đổi (vd. gia tốc): đi từ current về target, bước tối đa max_rate*dt."""
    if dt <= 0.0:
        return current
    step = max_rate * dt
    return current + max(-step, min(step, target - current))
