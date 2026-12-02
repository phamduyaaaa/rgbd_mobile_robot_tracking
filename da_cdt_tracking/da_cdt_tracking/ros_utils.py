"""Hàm chạy node dùng chung cho các node của package."""
import signal

import rclpy
from rclpy.executors import ExternalShutdownException


def run_node(node_cls, on_exit=None):
    """rclpy.init -> spin -> dọn dẹp, tắt êm khi Ctrl+C / launch dừng.

    Khi launch gửi SIGINT, rclpy tự shutdown context; nếu lúc đó executor đang tạo wait set
    thì rclpy (Jazzy) ném RCLError "context is not valid" thay vì ExternalShutdownException.
    Lỗi này vô hại nên bỏ qua khi context đã shutdown, còn lỗi thật thì vẫn ném ra.

    Ctrl+C trong terminal gửi SIGINT cho cả nhóm tiến trình, rồi launch gửi thêm lần nữa.
    Lần thứ hai rơi vào lúc đang dọn dẹp -> KeyboardInterrupt + traceback. Vì vậy bỏ qua
    SIGINT trong lúc dọn dẹp (launch vẫn gửi SIGTERM/SIGKILL nếu node bị treo).
    """
    rclpy.init()
    node = node_cls()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except Exception:
        if rclpy.ok():
            raise
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        if on_exit is not None:
            on_exit(node)
        node.destroy_node()
        rclpy.try_shutdown()
        # try_shutdown trả lại handler SIGINT cũ của Python, bỏ qua lần nữa tới khi thoát
        signal.signal(signal.SIGINT, signal.SIG_IGN)
