"""TurtleBot3 예제가 함께 쓰는 도우미. 센서 값을 받기만 하고, 로봇을 움직이지 않습니다."""
import sys
import time

import numpy as np
import rclpy
from rclpy.qos import qos_profile_sensor_data
from rclpy.signals import SignalHandlerOptions
from sensor_msgs.msg import LaserScan

MIN_R = 0.25                         # 이보다 가까운 값은 버림 (로봇 자신의 부품이 잡히면 키웁니다)
MAX_R = 2.0                          # 이보다 먼 값도 버림 (m)


class Watch:
    """토픽 하나를 받아 0.5초에 한 번 show(메시지)를 부릅니다. Ctrl+C로 끝냅니다."""

    def __init__(self, kind, topic, show, every=0.5):
        rclpy.init(args=[], signal_handler_options=SignalHandlerOptions.NO)
        node = rclpy.create_node('tb3_watch')
        box = [None]
        node.create_subscription(kind, topic, lambda m: box.__setitem__(0, m), qos_profile_sensor_data)
        last = time.monotonic()
        try:
            while True:
                rclpy.spin_once(node, timeout_sec=0.1)
                now = time.monotonic()
                if box[0] is not None and now - last >= every:
                    show(box[0])
                    sys.stdout.flush()
                    box[0], last = None, now
                elif now - last > 3:
                    print(f'{topic}을 기다리는 중입니다. 로봇의 bringup이 켜져 있나요?', flush=True)
                    last = now
        except KeyboardInterrupt:
            pass
        finally:
            node.destroy_node()
            rclpy.shutdown()


def scan_points(msg: LaserScan):
    """/scan의 거리들을 LiDAR 기준 점 (앞, 왼쪽) 으로 바꿉니다."""
    r = np.asarray(msg.ranges, float)
    a = msg.angle_min + msg.angle_increment * np.arange(len(r))
    ok = np.isfinite(r) & (r > max(MIN_R, msg.range_min)) & (r < MAX_R)
    return np.column_stack([r * np.cos(a), r * np.sin(a)])[ok]


def nearest_group(P, gap=0.12):
    """가장 가까운 점에서 시작해, gap(m) 안에 이어진 점들을 모읍니다."""
    group = [int(np.argmin(np.linalg.norm(P, axis=1)))]
    left = set(range(len(P))) - set(group)
    for i in group:
        near = [j for j in left if np.linalg.norm(P[i] - P[j]) < gap]
        group += near
        left -= set(near)
    return P[group]
