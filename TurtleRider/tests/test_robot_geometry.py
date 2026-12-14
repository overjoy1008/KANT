import math

import pytest

from robot_geometry import patch_scan_origin, scan_clearance


def test_shifted_lidar_ranges_are_measured_from_the_wheel_axle():
    values = scan_clearance([1., 1.], 0., math.pi, .05, 5., x=-.005)
    assert values['front'] == pytest.approx(.995)
    assert values['back'] == pytest.approx(1.005)


def test_rotated_lidar_does_not_reverse_front_and_back():
    values = scan_clearance([.4, 1.], 0., math.pi, .05, 5., yaw=math.pi)
    assert values['front'] == pytest.approx(1.)
    assert values['back'] == pytest.approx(.4)


def test_calibration_changes_only_scan_x_and_is_idempotent():
    text = '''<robot><joint name="${prefix}scan_joint" type="fixed">
    <parent link="${prefix}base_link"/><child link="${prefix}base_scan"/>
    <origin xyz="-0.024 0 0.122" rpy="0 0 0"/></joint>
    <joint name="joint1"><origin xyz="0.012 0 0.017"/></joint></robot>'''
    patched = patch_scan_origin(text, -.005)
    assert 'xyz="-0.005 0 0.122"' in patched
    assert '<joint name="joint1"><origin xyz="0.012 0 0.017"/>' in patched
    assert patch_scan_origin(patched, -.005) == patched
    with pytest.raises(ValueError):
        patch_scan_origin('<robot/>', -.005)
