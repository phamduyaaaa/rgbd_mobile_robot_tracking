"""Hàm hình học cho khâu phát hiện: lấy độ sâu của người trong bbox, chiếu điểm ảnh ra 3D.
Không phụ thuộc ROS.
"""
import numpy as np


def person_roi(box, image_shape):
    """Vùng lấy độ sâu trong bbox: 50% giữa theo bề ngang, từ 10% đến 90% chiều cao.

    Không lấy riêng "vùng thân": camera của robot chỉ cao ~0,15 m nên khi người đứng gần
    (< ~2 m) khung hình chỉ chứa chân, vùng giữa bbox rơi vào khe giữa hai chân.
    Trả về (u0, v0, u1, v1) nguyên, u1/v1 không tính.
    """
    x1, y1, x2, y2 = box
    w, h = x2 - x1, y2 - y1
    u0 = int(np.floor(x1 + 0.25 * w))
    u1 = int(np.ceil(x2 - 0.25 * w))
    v0 = int(np.floor(y1 + 0.1 * h))
    v1 = int(np.ceil(y1 + 0.9 * h))
    H, W = image_shape[:2]
    u0, u1 = max(0, u0), min(W, max(u1, u0 + 1))
    v0, v1 = max(0, v0), min(H, max(v1, v0 + 1))
    return u0, v0, u1, v1


def estimate_depth(depth, box, min_depth=0.1, max_depth=8.0, band=0.3, min_valid=10,
                   near_percentile=20.0):
    """Độ sâu (m) của người trong bbox, None nếu không đủ điểm hợp lệ.

    Người là vật GẦN NHẤT chiếm phần đáng kể của bbox, còn nền (tường, sàn xa, khoảng giữa
    hai chân) ở xa hơn. Vì vậy lấy phân vị near_percentile làm điểm khởi đầu (không lấy
    trung vị, vì nền có thể chiếm quá nửa bbox), rồi lấy trung vị của các điểm trong +-band
    quanh điểm đó.
    """
    u0, v0, u1, v1 = person_roi(box, depth.shape)
    roi = depth[v0:v1, u0:u1].astype(np.float32).ravel()
    roi = roi[np.isfinite(roi) & (roi > min_depth) & (roi < max_depth)]
    if roi.size < min_valid:
        return None
    z0 = float(np.percentile(roi, near_percentile))
    near = roi[np.abs(roi - z0) < band]
    if near.size < min_valid:
        return z0
    return float(np.median(near))


def backproject(u, v, z, fx, fy, cx, cy):
    """Điểm ảnh (u, v) với độ sâu z -> (X, Y, Z) trong frame quang học (z ra trước)."""
    return (u - cx) * z / fx, (v - cy) * z / fy, z
