"""Node phát hiện người bằng YOLOv8n (ONNX) trên ảnh màu + lấy toạ độ 3D từ ảnh độ sâu.

Vào:  /camera/color/image_raw, /camera/depth/image_raw (đồng bộ xấp xỉ theo stamp),
      /camera/color/camera_info
Ra:   /tracking/detections  vision_msgs/Detection3DArray, frame quang học của camera
      /tracking/debug_image sensor_msgs/Image (bbox + khoảng cách; chỉ vẽ khi có node xem)
"""
import os
import time

import cv2
import message_filters
from ament_index_python.packages import get_package_share_directory
from cv_bridge import CvBridge
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CameraInfo, Image
from vision_msgs.msg import Detection3D, Detection3DArray, ObjectHypothesisWithPose

from .perception import backproject, estimate_depth
from .ros_utils import run_node
from .yolo_onnx import YoloOnnx


class PersonDetector(Node):
    def __init__(self):
        super().__init__('person_detector')
        default_model = os.path.join(get_package_share_directory('da_cdt_tracking'),
                                     'models', 'yolov8n.onnx')
        self.declare_parameter('model_path', default_model)
        self.declare_parameter('conf_threshold', 0.4)
        self.declare_parameter('iou_threshold', 0.5)
        self.declare_parameter('class_ids', [0])          # 0 = person (COCO)
        self.declare_parameter('max_rate', 15.0)          # Hz, giới hạn tải CPU
        self.declare_parameter('num_threads', 2)
        self.declare_parameter('surface_to_center', 0.12)  # m, từ bề mặt áo tới tâm người
        self.declare_parameter('max_depth', 8.0)

        model_path = self.get_parameter('model_path').value
        if not os.path.isfile(model_path):
            raise FileNotFoundError(
                f'Không thấy model {model_path}. Chạy scripts/export_yolov8n_onnx.sh, '
                'xem docs/BAM_DOI_TUONG.md')
        self.yolo = YoloOnnx(model_path, self.get_parameter('num_threads').value)
        self.get_logger().info(f'Đã nạp {model_path} (đầu vào {self.yolo.size}x{self.yolo.size})')

        self.bridge = CvBridge()
        self.K = None
        self.last_run = 0.0
        self.stats_t0 = time.monotonic()
        self.stats_n = 0
        self.stats_ms = 0.0

        self.create_subscription(CameraInfo, '/camera/color/camera_info',
                                 self.on_info, qos_profile_sensor_data)
        color_sub = message_filters.Subscriber(self, Image, '/camera/color/image_raw',
                                               qos_profile=qos_profile_sensor_data)
        depth_sub = message_filters.Subscriber(self, Image, '/camera/depth/image_raw',
                                               qos_profile=qos_profile_sensor_data)
        self.sync = message_filters.ApproximateTimeSynchronizer(
            [color_sub, depth_sub], queue_size=5, slop=0.02)
        self.sync.registerCallback(self.on_images)

        self.det_pub = self.create_publisher(Detection3DArray, '/tracking/detections', 10)
        # Reliable, depth 1: tương thích cả subscriber best effort (RViz) lẫn reliable
        # (rqt_image_view, ros2 topic hz). Publisher best effort thì 2 công cụ sau không nhận được.
        self.debug_pub = self.create_publisher(Image, '/tracking/debug_image', 1)

    def on_info(self, msg):
        self.K = msg.k  # fx = k[0], cx = k[2], fy = k[4], cy = k[5]

    def on_images(self, color_msg, depth_msg):
        if self.K is None:
            return
        now = time.monotonic()
        max_rate = self.get_parameter('max_rate').value
        if max_rate > 0 and now - self.last_run < 1.0 / max_rate:
            return
        self.last_run = now

        color = self.bridge.imgmsg_to_cv2(color_msg, desired_encoding='bgr8')
        depth = self.bridge.imgmsg_to_cv2(depth_msg, desired_encoding='passthrough')
        if depth_msg.encoding == '16UC1':  # driver thật (mm) -> m
            depth = depth.astype('float32') / 1000.0

        t0 = time.perf_counter()
        boxes = self.yolo.detect(color,
                                 class_ids=list(self.get_parameter('class_ids').value),
                                 conf_thres=self.get_parameter('conf_threshold').value,
                                 iou_thres=self.get_parameter('iou_threshold').value)
        self.stats_ms += (time.perf_counter() - t0) * 1000.0
        self.stats_n += 1

        fx, cx, fy, cy = self.K[0], self.K[2], self.K[4], self.K[5]
        offset = self.get_parameter('surface_to_center').value
        out = Detection3DArray()
        out.header = color_msg.header
        drawn = []
        for i, (x1, y1, x2, y2, score, cls) in enumerate(boxes):
            z = estimate_depth(depth, (x1, y1, x2, y2),
                               max_depth=self.get_parameter('max_depth').value)
            drawn.append((x1, y1, x2, y2, score, z))
            if z is None:
                continue
            u = 0.5 * (x1 + x2)
            v = y1 + 0.4 * (y2 - y1)
            X, Y, Z = backproject(u, v, z, fx, fy, cx, cy)
            # Độ sâu đo tới bề mặt người; dời điểm ra sau theo tia nhìn để gần tâm người hơn
            norm = (X * X + Y * Y + Z * Z) ** 0.5
            k = (norm + offset) / norm
            X, Y, Z = X * k, Y * k, Z * k

            det = Detection3D()
            det.header = color_msg.header
            det.id = str(i)
            det.bbox.center.position.x = X
            det.bbox.center.position.y = Y
            det.bbox.center.position.z = Z
            det.bbox.center.orientation.w = 1.0
            det.bbox.size.x = (x2 - x1) * Z / fx
            det.bbox.size.y = (y2 - y1) * Z / fy
            det.bbox.size.z = 0.3
            hyp = ObjectHypothesisWithPose()
            hyp.hypothesis.class_id = str(cls)
            hyp.hypothesis.score = score
            hyp.pose.pose = det.bbox.center
            det.results.append(hyp)
            out.detections.append(det)
        self.det_pub.publish(out)

        if self.debug_pub.get_subscription_count() > 0:
            for x1, y1, x2, y2, score, z in drawn:
                color_box = (0, 200, 0) if z is not None else (0, 0, 255)
                cv2.rectangle(color, (int(x1), int(y1)), (int(x2), int(y2)), color_box, 1)
                label = f'{score:.2f} ' + (f'{z:.2f}m' if z is not None else 'no depth')
                cv2.putText(color, label, (int(x1), max(10, int(y1) - 3)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.35, color_box, 1)
            dbg = self.bridge.cv2_to_imgmsg(color, encoding='bgr8')
            dbg.header = color_msg.header
            self.debug_pub.publish(dbg)

        if now - self.stats_t0 > 10.0:
            fps = self.stats_n / (now - self.stats_t0)
            self.get_logger().info(
                f'YOLO: {fps:.1f} khung/s, suy luận trung bình '
                f'{self.stats_ms / max(1, self.stats_n):.1f} ms')
            self.stats_t0, self.stats_n, self.stats_ms = now, 0, 0.0


def main():
    run_node(PersonDetector)


if __name__ == '__main__':
    main()
