import queue
import subprocess
import threading
import time
from concurrent.futures import Future
from pathlib import Path
from types import SimpleNamespace

import pytest
from manipulator import Manipulator,PROTOCOL,robot_config


def hardware(m,phase='on',torque=1,now=10):
    m.update({'protocol':PROTOCOL,'valid':True,'ready':True,'managed':True,'phase':phase,
              'torque':torque,'progress':100,'lease_alive':True},now)


def test_support_required_and_no_automatic_release_after_disconnect():
    m=Manipulator();hardware(m)
    with pytest.raises(ValueError,match='받침'):m.request(False,False,10)
    generation,command=m.request(False,True,10)
    assert command=='off'
    m.hold();assert m.phase=='holding' and m.torque==1 and m.pending is None
    m.acknowledge(generation,True)
    assert m.phase=='holding'
    hardware(m,'holding',1,11)
    assert m.pending is None and m.phase=='holding'  # Fresh telemetry never replays Off.


def test_demo_is_gradual_and_off_requires_an_explicit_supported_request():
    m=Manipulator(True);m.request(True,now=0);m.demo_tick(0)
    m.demo_tick(2);assert m.phase=='engaging' and m.progress==50
    m.demo_tick(4);assert m.phase=='moving_on'
    m.demo_tick(10);assert m.phase=='on'
    m.request(False,True,10);m.demo_tick(10);m.demo_tick(16)
    assert m.phase=='releasing' and m.torque==1
    m.demo_tick(18);assert m.phase=='releasing' and m.progress==50
    m.demo_tick(20);assert m.phase=='off' and m.torque==0
    m.hold();assert m.torque==0 and m.phase=='off'


def test_unknown_or_stale_hardware_is_not_reported_as_torque_off():
    m=Manipulator();hardware(m,now=10)
    snapshot=m.snapshot(12)
    assert not snapshot['available'] and snapshot['phase']=='holding' and snapshot['torque']==1
    m.update({'protocol':PROTOCOL,'ready':True,'valid':False,'managed':True,'phase':'holding','torque':None},13)
    assert m.snapshot(13)['torque'] is None and not m.snapshot(13)['available']


def test_no_ui_arm_control_on_legacy_or_unmanaged_hardware():
    m=Manipulator()
    m.update({'protocol':0x325A314A,'ready':True,'valid':True,'managed':True,'phase':'off','torque':0},1)
    assert not m.available
    m.update({'protocol':PROTOCOL,'ready':True,'valid':True,'managed':False,'phase':'on','torque':1},2)
    assert not m.available


def test_stale_ui_request_does_not_send_off_or_keep_a_firmware_lease_alive():
    from robot import ROSBridge
    class Service:
        def __init__(self):self.sent=[]
        def service_is_ready(self):return True
        def call_async(self,request):self.sent.append(request);return Future()
        def remove_pending_request(self,f):pass
    m=Manipulator();hardware(m,now=time.monotonic());generation,command=m.request(False,True)
    published=[]
    b=object.__new__(ROSBridge)
    b.engine=SimpleNamespace(manipulator=m,lock=threading.RLock(),phase='playing',closing=threading.Event(),drive=SimpleNamespace(heartbeat=0))
    b.arm_services={k:Service() for k in ('on','off','hold')}
    b.arm_types={k:SimpleNamespace(Request=lambda:SimpleNamespace()) for k in b.arm_services}
    b.arm_requests=queue.Queue();b.arm_pending={};b.arm_lease_at=0;b.arm_lease_sequence=0
    b.ArmLease=lambda:SimpleNamespace();b.arm_lease_pub=SimpleNamespace(publish=published.append)
    b.manipulator_request(generation,command);b.manipulator_tick()
    assert b.arm_services['off'].sent==[] and published==[] and m.phase=='holding'


def test_r_hold_supersedes_a_queued_on_and_never_sends_off():
    from robot import ROSBridge
    class Service:
        def __init__(self):self.sent=[]
        def service_is_ready(self):return True
        def call_async(self,request):self.sent.append(request);return Future()
    m=Manipulator();hardware(m,'off',0,time.monotonic());generation,_=m.request(True)
    b=object.__new__(ROSBridge)
    b.engine=SimpleNamespace(manipulator=m,lock=threading.RLock(),phase='playing',closing=threading.Event(),drive=SimpleNamespace(heartbeat=time.monotonic()))
    b.arm_services={k:Service() for k in ('on','off','hold')};b.arm_types={k:SimpleNamespace(Request=lambda:SimpleNamespace()) for k in b.arm_services}
    b.arm_requests=queue.Queue();b.arm_pending={};b.arm_lease_at=time.monotonic();b.arm_lease_sequence=0
    b.ArmLease=lambda:SimpleNamespace();b.arm_lease_pub=SimpleNamespace(publish=lambda _:None)
    b.manipulator_request(generation,'on');m.hold();b.manipulator_request(m.generation,'hold');b.manipulator_tick()
    assert not b.arm_services['on'].sent and not b.arm_services['off'].sent and len(b.arm_services['hold'].sent)==1


def test_real_transition_code_with_fake_motor_bus(tmp_path):
    root=Path(__file__).resolve().parents[1]
    for source in ('test_arm_torque.cpp','test_arm_motion.cpp'):
        exe=tmp_path/source.removesuffix('.cpp')
        subprocess.run(['g++','-std=c++14','-Wall','-Wextra','-Werror',str(root/'tests'/source),'-o',str(exe)],check=True)
        subprocess.run([str(exe)],check=True)


def test_known_robot_rest_pose_and_unknown_robot_are_distinguished():
    assert robot_config('tb3-52')['neutral_pose']==[0.,-1.,.7,.3]
    assert robot_config('tb3-199') is None


def test_radio_install_cannot_replace_the_arm_firmware(tmp_path):
    from engine import Engine
    e=Engine(True,tmp_path)
    try:
        with e.lock:e.kind='robot';e.phase='lobby';e.connected=True
        with pytest.raises(ValueError,match='팔 전용'):e.install_radio(True)
    finally:e.close(save=False)
