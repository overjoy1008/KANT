"""turtlesim 예제가 함께 쓰는 도우미. 거북이 만들기, 위치 받기, 속도 보내기, 순간 이동, 그리기."""
import sys

import numpy as np
import rclpy
from geometry_msgs.msg import Twist
from rclpy.signals import SignalHandlerOptions
from std_srvs.srv import Empty
from turtlesim.msg import Pose
from turtlesim.srv import SetPen, Spawn, TeleportAbsolute

AUTO = '--auto' in sys.argv          # 키보드 대신 turtle1이 스스로 움직임
DT = 0.05                            # 한 번 계산하는 간격 (초)


class Sim:
    def __init__(self, name):
        rclpy.init(args=[], signal_handler_options=SignalHandlerOptions.NO)
        self.node = rclpy.create_node(name)
        self.log = self.node.get_logger()
        self._pose, self._pub, self._srv, self._last = {}, {}, {}, 0.0
        self.call(Empty, '/reset', Empty.Request())               # 화면을 처음 상태로
        self._join('turtle1')

    def call(self, kind, name, req):
        c = self._srv.get(name) or self._srv.setdefault(name, self.node.create_client(kind, name))
        if not c.wait_for_service(timeout_sec=5.0):
            sys.exit('turtlesim이 보이지 않습니다. 터미널 1에서 ros2 run turtlesim turtlesim_node 를 켭니다.')
        f = c.call_async(req)
        rclpy.spin_until_future_complete(self.node, f, timeout_sec=5.0)
        return f.result()

    def _join(self, name):
        self._pose[name] = None
        self.node.create_subscription(Pose, f'/{name}/pose', lambda m: self._pose.__setitem__(name, m), 10)
        self._pub[name] = self.node.create_publisher(Twist, f'/{name}/cmd_vel', 10)
        while self._pose[name] is None:
            rclpy.spin_once(self.node, timeout_sec=0.1)

    def spawn(self, name, x, y, theta=0.0):
        self.call(Spawn, '/spawn', Spawn.Request(x=float(x), y=float(y), theta=float(theta), name=name))
        self._join(name)

    def pos(self, name='turtle1'):
        return np.array([self._pose[name].x, self._pose[name].y])

    def theta(self, name='turtle1'):
        return self._pose[name].theta

    def drive(self, name, v, w):
        m = Twist()
        m.linear.x, m.angular.z = float(v), float(w)
        self._pub[name].publish(m)

    def go(self, name, way, speed):
        """way(길이 1인 화살표) 쪽으로 몸을 돌리며 speed의 빠르기로 갑니다."""
        look = heading(self.theta(name))
        turn = np.arctan2(cross(look, way), look @ way)
        self.drive(name, speed if abs(turn) < 0.8 else 0.2, 4 * turn)

    def put(self, name, x, y, theta=0.0):
        """순간 이동."""
        self.call(TeleportAbsolute, f'/{name}/teleport_absolute', TeleportAbsolute.Request(x=float(x), y=float(y), theta=float(theta)))

    def pen(self, name, color=(255, 255, 255), width=3, on=True):
        r, g, b = color
        self.call(SetPen, f'/{name}/set_pen', SetPen.Request(r=r, g=g, b=b, width=width, off=0 if on else 1))

    def draw(self, points, color=(255, 255, 255), width=3, name='turtle1', close=False):
        """점을 차례로 이어 선을 그립니다."""
        points = [np.asarray(p, float)[:2] for p in points]
        self.pen(name, on=False)
        self.put(name, *points[0])
        self.pen(name, color, width)
        for p in points[1:] + ([points[0]] if close else []):
            self.put(name, *p)
        self.pen(name, on=False)

    def dot(self, p, color=(255, 255, 255), width=5, name='turtle1'):
        self.draw([p, np.asarray(p) + [0.03, 0]], color, width, name)

    def say(self, text, every=0.5):
        """0.5초에 한 번만 적습니다."""
        now = self.node.get_clock().now().nanoseconds / 1e9
        if now - self._last >= every:
            self._last = now
            self.log.info(text)

    def spin(self, sec):
        """sec초 동안 위치를 새로 받으며 기다립니다."""
        end = self.node.get_clock().now().nanoseconds / 1e9 + sec
        while (left := end - self.node.get_clock().now().nanoseconds / 1e9) > 0:
            rclpy.spin_once(self.node, timeout_sec=left)

    def run(self, step):
        """step(지난 시간)을 1초에 20번 부릅니다. step이 True를 돌려주거나 Ctrl+C를 누르면 멈춥니다."""
        t, clock = 0.0, self.node.get_clock()
        nxt = clock.now().nanoseconds / 1e9
        try:
            while not step(t):
                t, nxt = t + DT, nxt + DT
                while (left := nxt - clock.now().nanoseconds / 1e9) > 0:
                    rclpy.spin_once(self.node, timeout_sec=left)
                rclpy.spin_once(self.node, timeout_sec=0)
        except KeyboardInterrupt:
            pass
        finally:
            for n in self._pub:
                self.drive(n, 0, 0)
            rclpy.spin_once(self.node, timeout_sec=0.2)
            self.node.destroy_node()
            rclpy.shutdown()


def unit(v):
    """방향만 남긴 길이 1인 화살표."""
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else v * 0.0


def heading(theta):
    """보는 방향의 화살표."""
    return np.array([np.cos(theta), np.sin(theta)])


def cross(a, b):
    """외적의 z 성분. 양수면 b가 a의 왼쪽."""
    return a[0] * b[1] - a[1] * b[0]


def rot(theta):
    c, s = np.cos(theta), np.sin(theta)
    return np.array([[c, -s], [s, c]])
