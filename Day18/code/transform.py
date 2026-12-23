"""23강 강체 변환. 점은 [x, y, z, 1]인 열벡터로 계산한다."""

import numpy as np


def make_T(R, t):
    """회전 행렬 R과 이동 벡터 t로 4×4 동차 변환 행렬을 만든다."""
    T = np.eye(4)
    T[:3, :3] = R
    T[:3, 3] = t
    return T


def inv_T(T):
    """회전 R을 전치하고 이동 t를 역회전시켜 원래 좌표계로 되돌린다."""
    R = T[:3, :3]
    t = T[:3, 3]
    return make_T(R.T, -R.T @ t)
