"""Day13 교재 46쪽: 로봇을 움직이지 않고 2 m 안의 물체를 확인합니다.

로봇 SSH 창: ros2 launch turtlebot3_bringup robot.launch.py
노트북 창:   cd ~/robot_math && python3 tb3_1_nearest.py

교재 tb3.py의 범위(0.25 m 초과, 2.0 m 미만)를 사용합니다.
0.25 m 이하는 로봇 자체 부품을 제외하기 위해 버립니다.
"""
import numpy as np
from sensor_msgs.msg import LaserScan
from tb3 import MAX_R, MIN_R, Watch, scan_points

HALF = 60
look = np.array([1.0, 0.0])


def show(msg):
    ranges = np.asarray(msg.ranges, dtype=float)
    valid = np.isfinite(ranges) & (ranges >= msg.range_min) & (ranges <= msg.range_max)
    # +inf는 반사점 없음이며, 빈 배열·NaN·0 등의 오류와 구별합니다.
    if not np.any(valid | np.isposinf(ranges)):
        print('LiDAR 유효 거리 없음: 물체 유무 판정 보류')
        return

    # 교재 도우미의 inf × 0 계산은 필터에서 버려지는 값입니다.
    with np.errstate(invalid='ignore'):
        P = scan_points(msg)
    P = P[np.linalg.norm(P, axis=1) <= msg.range_max]
    if len(P) == 0:
        print(f'{MAX_R:g} m 안에 물체가 없습니다 (판정 범위: {MIN_R:g} m 초과)')
        return
    arrow = P[np.argmin(np.linalg.norm(P, axis=1))]
    dist = np.linalg.norm(arrow)
    way = arrow / dist
    dot = look @ way
    cross = look[0] * way[1] - look[1] * way[0]
    seen = '시야 안' if dot > np.cos(np.radians(HALF)) else '시야 밖'
    side = '왼쪽' if cross > 0.1 else '오른쪽' if cross < -0.1 else '한가운데'
    print(f'{MAX_R:g} m 안에 물체가 있습니다 | 거리 {dist:.2f} m  '
          f'화살표 ({arrow[0]:5.2f}, {arrow[1]:5.2f})  '
          f'내적 {dot:5.2f} {seen}  외적 {cross:5.2f} {side}')


if __name__ == '__main__':
    print(f'/scan 감지 시작: {MIN_R:g} m 초과 ~ {MAX_R:g} m 미만, 0.5초 간격. Ctrl+C로 종료.', flush=True)
    Watch(LaserScan, '/scan', show)
