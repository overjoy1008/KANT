"""91~94쪽. target에서 본 source의 최신 위치와 쿼터니언."""
import rclpy
from rclpy.node import Node
from tf2_ros import Buffer, TransformListener, TransformException


class FrameLookup(Node):
    def __init__(self):
        super().__init__('frame_lookup')
        self.declare_parameter('target', 'base')
        self.declare_parameter('source', 'cam')
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.timer = self.create_timer(1.0, self.tick)

    def tick(self):
        target = self.get_parameter('target').value
        source = self.get_parameter('source').value
        try:
            t = self.tf_buffer.lookup_transform(target, source, rclpy.time.Time())
        except TransformException as exc:
            self.get_logger().info(f'아직 변환을 찾지 못했습니다. {exc}')
            return
        p, q = t.transform.translation, t.transform.rotation
        self.get_logger().info(
            f'T_{target}_{source}  위치 ({p.x:.3f}, {p.y:.3f}, {p.z:.3f}) '
            f'쿼터니언 ({q.x:.3f}, {q.y:.3f}, {q.z:.3f}, {q.w:.3f})')


def main(args=None):
    rclpy.init(args=args)
    node = FrameLookup()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
