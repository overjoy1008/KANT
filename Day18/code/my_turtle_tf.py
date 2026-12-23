"""114쪽. turtle1의 평면 자세를 TF로 발행한다."""
from math import sin, cos
import rclpy
from rclpy.node import Node
from tf2_ros import TransformBroadcaster
from geometry_msgs.msg import TransformStamped
from turtlesim.msg import Pose


class TurtleFrame(Node):
    def __init__(self):
        super().__init__('my_turtle_tf')
        self.br = TransformBroadcaster(self)
        self.sub = self.create_subscription(Pose, '/turtle1/pose', self.broadcast, 10)

    def broadcast(self, pose):
        t = TransformStamped()
        t.header.stamp = self.get_clock().now().to_msg()
        t.header.frame_id = 'world'
        t.child_frame_id = 'my_turtle'
        t.transform.translation.x = pose.x
        t.transform.translation.y = pose.y
        t.transform.rotation.z = sin(pose.theta / 2)
        t.transform.rotation.w = cos(pose.theta / 2)
        self.br.sendTransform(t)


def main(args=None):
    rclpy.init(args=args)
    node = TurtleFrame()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
