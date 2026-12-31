"""교재 70쪽의 세 가지 검사와, 속력의 제곱을 빠뜨린 경우를 잡는 검사."""

from robot_utils.safety import compute_stop_distance


def test_stop_distance_zero_speed():
    assert compute_stop_distance(0.0) == 0.0


def test_stop_distance_increases_with_speed():
    assert compute_stop_distance(2.0) > compute_stop_distance(1.0)


def test_stop_distance_formula():
    assert abs(compute_stop_distance(1.0) - 1 / 3) < 1e-6


def test_stop_distance_at_two():
    # 0과 1에서는 v와 v²이 같으므로 2 m/s의 기댓값도 확인한다.
    assert abs(compute_stop_distance(2.0) - 4 / 3) < 1e-6
