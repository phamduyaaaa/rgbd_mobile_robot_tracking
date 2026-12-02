"""Chạy YOLOv8 (xuất ONNX) bằng onnxruntime trên CPU. Không phụ thuộc ROS.

Đầu ra YOLOv8 (detect): tensor (1, 4 + số lớp, N). Mỗi cột: cx, cy, w, h (pixel ảnh đầu vào
của mạng) + điểm của từng lớp (đã qua sigmoid, không có objectness riêng như YOLOv5).
"""
import cv2
import numpy as np


def letterbox(image, size):
    """Co ảnh giữ tỉ lệ vào khung size x size, phần thừa tô xám 114 (giống Ultralytics).

    Trả về (ảnh mới, tỉ lệ co, (pad_x, pad_y)).
    """
    h, w = image.shape[:2]
    scale = min(size / w, size / h)
    nw, nh = int(round(w * scale)), int(round(h * scale))
    resized = cv2.resize(image, (nw, nh), interpolation=cv2.INTER_LINEAR)
    out = np.full((size, size, 3), 114, dtype=np.uint8)
    pad_x = (size - nw) // 2
    pad_y = (size - nh) // 2
    out[pad_y:pad_y + nh, pad_x:pad_x + nw] = resized
    return out, scale, (pad_x, pad_y)


def postprocess(output, scale, pad, image_shape, class_ids, conf_thres, iou_thres):
    """Từ đầu ra thô của mạng -> list (x1, y1, x2, y2, score, class_id) theo pixel ảnh gốc."""
    pred = np.squeeze(output, axis=0).T            # (N, 4 + nc)
    boxes = pred[:, :4]
    scores_all = pred[:, 4:]
    cls = np.argmax(scores_all, axis=1)
    scores = scores_all[np.arange(len(cls)), cls]
    keep = scores >= conf_thres
    if class_ids is not None:
        keep &= np.isin(cls, class_ids)
    boxes, scores, cls = boxes[keep], scores[keep], cls[keep]
    if len(scores) == 0:
        return []

    # cx, cy, w, h (ảnh letterbox) -> x1, y1, x2, y2 (ảnh gốc)
    xyxy = np.empty_like(boxes)
    xyxy[:, 0] = boxes[:, 0] - boxes[:, 2] / 2
    xyxy[:, 1] = boxes[:, 1] - boxes[:, 3] / 2
    xyxy[:, 2] = boxes[:, 0] + boxes[:, 2] / 2
    xyxy[:, 3] = boxes[:, 1] + boxes[:, 3] / 2
    xyxy[:, [0, 2]] = (xyxy[:, [0, 2]] - pad[0]) / scale
    xyxy[:, [1, 3]] = (xyxy[:, [1, 3]] - pad[1]) / scale
    h, w = image_shape[:2]
    xyxy[:, [0, 2]] = np.clip(xyxy[:, [0, 2]], 0, w - 1)
    xyxy[:, [1, 3]] = np.clip(xyxy[:, [1, 3]], 0, h - 1)

    # NMS theo từng lớp: dịch hộp của mỗi lớp ra xa nhau để NMSBoxes không trộn lớp
    offset = cls[:, None].astype(np.float32) * 4096.0
    shifted = xyxy + offset
    rects = [[float(b[0]), float(b[1]), float(b[2] - b[0]), float(b[3] - b[1])] for b in shifted]
    idx = cv2.dnn.NMSBoxes(rects, scores.astype(float).tolist(), conf_thres, iou_thres)
    idx = np.array(idx).reshape(-1)
    return [(float(xyxy[i, 0]), float(xyxy[i, 1]), float(xyxy[i, 2]), float(xyxy[i, 3]),
             float(scores[i]), int(cls[i])) for i in idx]


class YoloOnnx:
    def __init__(self, model_path, num_threads=2):
        import onnxruntime as ort  # import muộn để test hậu xử lý không cần onnxruntime
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = num_threads
        opts.inter_op_num_threads = 1
        self.session = ort.InferenceSession(model_path, sess_options=opts,
                                            providers=['CPUExecutionProvider'])
        inp = self.session.get_inputs()[0]
        self.input_name = inp.name
        shape = inp.shape  # [1, 3, H, W]
        self.size = int(shape[2]) if isinstance(shape[2], int) else 320

    def detect(self, bgr, class_ids=(0,), conf_thres=0.4, iou_thres=0.5):
        img, scale, pad = letterbox(bgr, self.size)
        blob = img[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255.0
        output = self.session.run(None, {self.input_name: np.ascontiguousarray(blob)})[0]
        return postprocess(output, scale, pad, bgr.shape, class_ids, conf_thres, iou_thres)
