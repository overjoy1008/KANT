"""22강 회전 행렬. 각도는 라디안이며, 점은 열벡터로 곱한다."""

import numpy as np


def rot2(t):
    """평면에서 반시계 방향으로 t만큼 회전한다."""
    c, s = np.cos(t), np.sin(t)
    return np.array([[c, -s],
                     [s,  c]])


def rot_x(t):
    """x축 회전 (roll)."""
    c, s = np.cos(t), np.sin(t)
    return np.array([[1, 0,  0],
                     [0, c, -s],
                     [0, s,  c]])


def rot_y(t):
    """y축 회전 (pitch)."""
    c, s = np.cos(t), np.sin(t)
    return np.array([[ c, 0, s],
                     [ 0, 1, 0],
                     [-s, 0, c]])


def rot_z(t):
    """z축 회전 (yaw)."""
    c, s = np.cos(t), np.sin(t)
    return np.array([[c, -s, 0],
                     [s,  c, 0],
                     [0,  0, 1]])
