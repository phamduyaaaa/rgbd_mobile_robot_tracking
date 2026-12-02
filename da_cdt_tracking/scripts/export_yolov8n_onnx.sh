#!/usr/bin/env bash
# Xuất YOLOv8n sang ONNX (đầu vào 320x320) vào da_cdt_tracking/models/yolov8n.onnx.
#
# Chỉ cần chạy khi muốn xuất lại model (đổi kích thước đầu vào, đổi sang yolov8s, ...);
# repo đã có sẵn models/yolov8n.onnx.
#
# Cài ultralytics + PyTorch CPU (~1 GB) vào thư mục tạm bằng pip --target, KHÔNG đụng tới
# Python hệ thống (ROS 2 dùng numpy 1.x của Ubuntu, ultralytics kéo numpy 2.x).
# Không cần sudo. Xoá thư mục tạm sau khi xong.
#
# Lưu ý: ultralytics phải cài --no-deps. Nếu để pip tự giải phụ thuộc, nó không thấy bản
# torch CPU vừa cài trong --target và đi tải torch bản CUDA từ PyPI (vài GB).
#
# Dùng:  bash scripts/export_yolov8n_onnx.sh [model=yolov8n] [imgsz=320]
set -euo pipefail

MODEL="${1:-yolov8n}"
IMGSZ="${2:-320}"
PKG_DIR="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d /tmp/yolo_export.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
PIP=(pip3 install -q --break-system-packages --target "$TMP/pkgs")

echo "== Cài PyTorch CPU + ultralytics vào $TMP (vài phút)"
"${PIP[@]}" torch torchvision --index-url https://download.pytorch.org/whl/cpu
"${PIP[@]}" --no-deps ultralytics ultralytics-thop
"${PIP[@]}" numpy matplotlib opencv-python-headless pillow pyyaml requests scipy psutil \
  polars onnx onnxslim

echo "== Xuất $MODEL.pt -> ONNX, imgsz=$IMGSZ"
cd "$TMP"
PYTHONPATH="$TMP/pkgs" python3 - <<EOF
from ultralytics import YOLO
YOLO('$MODEL.pt').export(format='onnx', imgsz=$IMGSZ, opset=12, simplify=True)
EOF

mkdir -p "$PKG_DIR/models"
cp "$TMP/$MODEL.onnx" "$PKG_DIR/models/$MODEL.onnx"
echo "== Xong: $PKG_DIR/models/$MODEL.onnx"
echo "   Model khác yolov8n thì đặt tham số model_path của person_detector."
