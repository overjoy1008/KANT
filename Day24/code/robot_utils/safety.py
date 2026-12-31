"""Day18의 등감속 제동 거리 계산을 ROS 2 없이 테스트하기 위한 예제."""


def compute_stop_distance(speed, decel=1.5):
    """속력(m/s)과 일정한 감속도의 크기(m/s², 양수)로 제동 거리(m)를 구한다."""
    return speed ** 2 / (2 * decel)
