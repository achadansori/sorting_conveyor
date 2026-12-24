"""Start and stop of a node."""
import signal

import rclpy


def run(node_class):
    """Spin until Ctrl+C.

    rclpy ends the spin by itself. A KeyboardInterrupt in a callback would only print a traceback.
    """
    signal.signal(signal.SIGINT, lambda *_: None)
    rclpy.init()
    node = node_class()
    try:
        rclpy.spin(node)
    except Exception:
        if rclpy.ok():  # a real error; after Ctrl+C every ROS call in a running callback fails
            raise
    finally:
        node.destroy_node()
