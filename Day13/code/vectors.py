"""21강에서 완성한 벡터 함수 다섯 개."""
import numpy as np

def angle_between(u, v):
    """두 벡터 사이 각도(도). 0 벡터에는 방향이 없어 ValueError를 냅니다."""
    u = np.asarray(u, dtype=float)
    v = np.asarray(v, dtype=float)
    denominator = np.linalg.norm(u) * np.linalg.norm(v)
    if denominator == 0:
        raise ValueError('0 벡터와의 각도는 정의할 수 없습니다.')
    cosine = np.dot(u, v) / denominator
    # 소수 계산 오차로 arccos의 입력이 [-1, 1]을 벗어나지 않게 합니다.
    return float(np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0))))


def unit(v):
    """같은 방향의 단위벡터. 0 벡터는 방향이 없어 ValueError를 냅니다."""
    v = np.asarray(v, dtype=float)
    length = np.linalg.norm(v)
    if length == 0:
        raise ValueError('0 벡터는 방향이 없어 단위벡터를 만들 수 없습니다.')
    return v / length


def project(u, v):
    """u를 v 방향으로 투영합니다. 투영 방향 v가 0이면 ValueError를 냅니다."""
    u = np.asarray(u, dtype=float)
    v = np.asarray(v, dtype=float)
    denominator = np.dot(v, v)
    if denominator == 0:
        raise ValueError('0 벡터 위로는 방향을 정해 투영할 수 없습니다.')
    return (np.dot(u, v) / denominator) * v


def plane_normal(P1, P2, P3):
    """세 점의 평면에 수직인 단위벡터. 세 점이 일직선이면 ValueError입니다."""
    P1 = np.asarray(P1, dtype=float)
    P2 = np.asarray(P2, dtype=float)
    P3 = np.asarray(P3, dtype=float)
    edge1 = P2 - P1
    edge2 = P3 - P1
    return unit(np.cross(edge1, edge2))


def turn_to_goal(x, y, theta, gx, gy):
    """목표를 볼 회전각(도)과 left/right/straight 방향을 돌려줍니다."""
    h = np.array([np.cos(theta), np.sin(theta)])
    g = np.array([gx - x, gy - y], dtype=float)
    if np.linalg.norm(g) == 0:
        return 0.0, 'straight'                  # 이미 목표에 도착
    angle = angle_between(h, g)                # 내적으로 회전각의 크기
    cross = h[0] * g[1] - h[1] * g[0]         # 외적의 부호로 회전 방향
    if np.isclose(angle, 0.0):
        return 0.0, 'straight'
    return angle, 'left' if cross >= 0 else 'right'
