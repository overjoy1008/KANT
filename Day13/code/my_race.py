"""Day13 교재 44쪽: 외적으로 다섯 경유점을 지나는 turtlesim 거북이.

터미널 1: ros2 run turtlesim turtlesim_node
터미널 2: cd ~/robot_math && python3 my_race.py
"""
import numpy as np
from sim import Sim, cross, heading, unit

COURSE = [(9, 2), (9, 9), (5.5, 6), (2, 9), (2, 2)]


def main():
    s = Sim('race')
    s.put('turtle1', 4, 2)
    k = 0

    def step(t):
        nonlocal k
        d = np.array(COURSE[k]) - s.pos()       # 다음 경유점까지의 화살표
        if np.linalg.norm(d) < 0.6:            # 도착하면 다음 경유점
            k += 1
            s.log.info(f'경유점 {k}/{len(COURSE)} 통과')
            return k == len(COURSE)           # 다섯 곳을 지나면 정지·종료
        z = cross(heading(s.theta()), unit(d)) # 양수: 왼쪽, 음수: 오른쪽
        s.drive('turtle1', 2.0, 4 * z)
        s.say(f'외적 {z:.2f}')

    s.run(step)


if __name__ == '__main__':
    main()
