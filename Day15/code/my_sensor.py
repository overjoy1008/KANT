"""교재 33~34쪽. python3 my_sensor.py 는 앞쪽, --left 는 왼쪽 센서."""

import argparse

import numpy as np
from sim import Sim, rot


def sensor_position(pos, theta, point):
    """로봇 기준 [앞, 왼쪽, 높이, 1]을 지도 좌표로 바꾼다."""
    T = np.eye(4)
    T[:2, :2] = rot(theta)  # 거북이가 보는 방향만큼 돌린다.
    T[:2, 3] = pos          # 네 번째 열에 거북이의 지도 위치를 넣는다.
    return T @ point


def main():
    parser = argparse.ArgumentParser(description="거북이와 함께 움직이는 센서")
    parser.add_argument("--left", action="store_true", help="센서를 왼쪽 1칸에 부착")
    args = parser.parse_args()
    point = [1.0, 0.0, 0.0, 1.0]  # 기본은 로봇 앞 1칸
    if args.left:
        point = [0.0, 1.0, 0.0, 1.0]

    s = Sim("sensor")
    x, y, z, w = sensor_position(s.pos(), s.theta(), point)
    s.spawn("sensor", x, y, s.theta())
    s.pen("sensor", (255, 220, 80), 2)

    def step(t):
        theta = s.theta()
        x, y, z, w = sensor_position(s.pos(), theta, point)
        s.put("sensor", x, y, theta)
        s.say(f"센서는 지도의 ({x:.2f}, {y:.2f})")

    s.run(step)


if __name__ == "__main__":
    main()
