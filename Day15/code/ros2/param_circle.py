"""ROS 2 원운동 실습. speed와 turn을 읽고 /pause 요청을 처리한다."""

import math

from geometry_msgs.msg import Twist, TwistStamped
from rcl_interfaces.msg import ParameterDescriptor, SetParametersResult
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_srvs.srv import SetBool


class ParamCircle(Node):
    """turtlesim과 시각이 필요한 TurtleBot3 메시지에 같은 정지 규칙을 쓴다."""

    def __init__(self, stamped=False):
        super().__init__('param_circle')
        self.stamped = stamped
        self.paused = False
        limits = {'speed': 0.1, 'turn': 0.5} if stamped else {'speed': 3.0, 'turn': 3.0}
        for name, cap in limits.items():
            limit = self.declare_parameter(
                'max_' + name, cap, ParameterDescriptor(read_only=True)).value
            if not math.isfinite(limit) or not 0 <= limit <= cap:
                raise ValueError(f'max_{name} 허용 범위는 0부터 {cap}까지입니다.')
            self.declare_parameter(name, 0.0 if stamped else 1.0)
        result = self.check(self.get_parameters(['speed', 'turn']))
        if not result.successful:
            raise ValueError(result.reason)
        self.add_on_set_parameters_callback(self.check)
        kind = TwistStamped if stamped else Twist
        self.pub = self.create_publisher(kind, '/turtle1/cmd_vel', 10)
        self.srv = self.create_service(SetBool, 'pause', self.on_pause)
        self.timer = self.create_timer(0.05, self.tick)

    def check(self, params):
        for param in params:
            if param.name in ('speed', 'turn'):
                limit = self.get_parameter('max_' + param.name).value
                if not isinstance(param.value, float) or not math.isfinite(param.value) \
                        or abs(param.value) > limit:
                    return SetParametersResult(
                        successful=False, reason=f'{param.name} 허용 범위 ±{limit}')
        return SetParametersResult(successful=True)

    def on_pause(self, request, response):
        self.paused = request.data
        self.tick()
        response.success = True
        response.message = '멈춤' if self.paused else '다시 출발'
        return response

    def tick(self):
        msg = TwistStamped() if self.stamped else Twist()
        if self.stamped:
            msg.header.stamp = self.get_clock().now().to_msg()
        velocity = msg.twist if self.stamped else msg
        if not self.paused:
            velocity.linear.x = self.get_parameter('speed').value
            velocity.angular.z = self.get_parameter('turn').value
        self.pub.publish(msg)


def main(args=None, *, stamped=False):
    rclpy.init(args=args)
    node = None
    try:
        node = ParamCircle(stamped=stamped)
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            if rclpy.ok():
                node.paused = True
                node.tick()
            node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
