"""71쪽 직선 주행 관찰용. turtlesim의 속도 명령과 자세를 구독만 한다."""

from time import monotonic

from geometry_msgs.msg import Twist
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from turtlesim.msg import Pose


class StopObserver(Node):
    def __init__(self):
        super().__init__('day15_stop_observer')
        self.x = None
        self.moving = False
        self.last = None
        self.create_subscription(Twist, '/turtle1/cmd_vel', self.on_command, 10)
        self.create_subscription(Pose, '/turtle1/pose', self.on_pose, 10)

    def on_command(self, msg):
        # 명시적으로 0을 보낸 정지는 발행이 끊긴 실험에서 제외한다.
        if msg.linear.x == 0.0 or self.x is None:
            self.last = None
            return
        self.last = monotonic(), self.x

    def on_pose(self, msg):
        now = monotonic()
        self.x = msg.x
        if msg.linear_velocity != 0.0:
            self.moving = True
            return
        if self.moving and self.last is not None:
            when, x = self.last
            print(f'마지막 속도 명령 → 첫 정지 자세 {now - when:.4f}초, '
                  f'x 변화 {self.x - x:.4f}칸', flush=True)
        self.moving = False
        self.last = None


def main():
    rclpy.init()
    node = StopObserver()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
