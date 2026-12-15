import subprocess
import time
from pathlib import Path

import pytest
from manipulator import Manipulator,PROTOCOL
from engine import Engine


def test_slider_bounds_busy_lock_and_demo_completion():
    m=Manipulator(True)
    with pytest.raises(ValueError):m.request_move('gripper',50,0)
    m.phase='on';m.torque=1
    for axis,value in [('rotation',91),('gripper',101),('gripper',True),('rotation',float('nan'))]:
        with pytest.raises(ValueError):m.request_move(axis,value,0)
    m.request_move('gripper',90,0);m.demo_tick(0);m.demo_tick(1)
    assert m.busy and not m.snapshot(1)['slider_ready']
    with pytest.raises(ValueError):m.request_move('rotation',10,1)
    m.demo_tick(20);assert m.gripper==90 and m.phase=='on' and m.snapshot(20)['slider_ready']


def test_old_telemetry_cannot_unlock_a_new_slider_move():
    m=Manipulator()
    data={'protocol':PROTOCOL,'valid':True,'ready':True,'managed':True,'phase':'on',
          'torque':1,'sliders':True,'move_id':0,'rotation':0,'gripper':40}
    m.update(data,10);generation=m.request_move('rotation',30,10)
    m.acknowledge(generation,True);m.update(data,10.1)
    assert m.busy and not m.snapshot(10.1)['slider_ready']
    m.update(dict(data,move_id=generation,phase='moving_slider'),10.2);assert m.busy
    m.update(dict(data,move_id=generation,rotation=30),12)
    assert m.snapshot(12)['slider_ready'] and m.rotation==30


def test_demo_off_uses_zero_rotation_and_eighty_percent_open():
    m=Manipulator(True);m.phase='on';m.torque=1;m.rotation=35;m.gripper=10
    m.request(False,True,0);m.demo_tick(0);m.demo_tick(6);m.demo_tick(10)
    assert m.phase=='off' and m.torque==0 and m.rotation==0 and m.gripper==80


def test_slider_rejects_driving_and_another_pilot(tmp_path):
    e=Engine(True,tmp_path)
    try:
        e.start('pilot');until=time.monotonic()+3
        while e.phase!='playing' and time.monotonic()<until:time.sleep(.01)
        with e.lock:
            e.input('pilot',[],1,time.time());e.manipulator.phase='on';e.manipulator.torque=1
            with pytest.raises(ValueError):e.move_manipulator('another','gripper',80)
            e.actual['linear']=.1
            with pytest.raises(ValueError,match='주행'):e.move_manipulator('pilot','gripper',80)
            e.actual['linear']=0
            e.move_manipulator('pilot','gripper',80)
            assert e.manipulator.busy and e.mode=='paused'
    finally:e.close(save=False)


def test_robot_side_slider_motion_and_lease_hold(tmp_path):
    source=Path(__file__).with_suffix('.cpp');binary=tmp_path/'arm-sliders'
    subprocess.run(['g++','-std=c++14','-Wall','-Wextra','-Werror',str(source),'-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True)
