import numpy as np
from scipy.spatial.transform import Rotation
from transform import make_T


def camera_point_to_base(p_cam, T_base_cam):
    """카메라 기준 점(길이 3)을 base 기준 점(길이 3)으로 옮깁니다."""
    p_homo = np.append(p_cam, 1.0)    # [x, y, z, 1]
    return (T_base_cam @ p_homo)[:3]


def camera_points_to_base(pts_cam, T_base_cam):
    """(N, 3) 점 배열을 한 번에 base 기준 (N, 3)으로 옮깁니다. for 를 쓰지 않습니다."""
    pts = np.atleast_2d(pts_cam)
    homo = np.hstack([pts, np.ones((len(pts), 1))])      # (N, 4)
    return (T_base_cam @ homo.T).T[:, :3]


def T_from_pose(position, quat_xyzw):
    """위치 [x, y, z] 와 쿼터니언 [x, y, z, w] 로 4x4 변환을 만듭니다."""
    R = Rotation.from_quat(quat_xyzw).as_matrix()
    return make_T(R, position)


def pose_from_T(T):
    """4x4 변환에서 위치 [x, y, z] 와 쿼터니언 [x, y, z, w] 를 꺼냅니다."""
    position = T[:3, 3].copy()
    quat_xyzw = Rotation.from_matrix(T[:3, :3]).as_quat()
    return position, quat_xyzw
