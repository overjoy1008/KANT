import json
import time
from types import SimpleNamespace

import numpy as np
import pytest

from core import Drive,Grid,marker,HARDWARE_LIMITS,validate_limits
from engine import Engine
from nav_config import configure_navigation


def test_four_direction_limits_and_hardware_bounds():
    limits={'forward':.12,'backward':.08,'left':.4,'right':.7}
    d=Drive();d.set_limits(limits)
    for i in range(30):d.input(['w'],i,i*.1);d.step(.1,i*.1)
    assert d.speed==pytest.approx(.12)
    d.stop()
    for i in range(30,60):d.input(['s'],i,i*.1);d.step(.1,i*.1)
    assert d.speed==pytest.approx(-.08)
    sequence=60
    for keys,target in [(['a'],.4),(['d'],-.7),(['s','a'],-.7),(['s','d'],.4)]:
        d.stop()
        for _ in range(10):
            sequence+=1;d.input(keys,sequence,sequence*.1);d.step(.1,sequence*.1)
        assert d.angular==target
    for key in limits:
        with pytest.raises(ValueError):validate_limits({**limits,key:HARDWARE_LIMITS[key]+.01})
        with pytest.raises(ValueError):validate_limits({**limits,key:float('nan')})


class Bridge:
    def __init__(self):self.commands=[];self.targets=[];self.cancels=0;self.soft_requests=[];self.last_output=(.1,.2)
    def command(self,v,w,brake=False):self.commands.append((v,w,brake))
    def cancel(self):self.cancels+=1
    def navigate(self,target):self.targets.append(target['id'])
    def request_soft_stop(self,message):self.soft_requests.append(message)
    def clear_outputs(self,reset_output=True):pass


def prepare(e):
    e.kind='robot';e.phase='playing';e.bridge=Bridge()
    e.grid=Grid(np.zeros((5,5)),1.,[-2,-2,0]);e.markers=[marker('HOME',{'x':0,'y':0,'yaw':0},True)]
    e.navigation={'active':True,'status':'이동 중','target':e.markers[0]['id'],'distance':2.}
    e.mode='navigation';e.goal_in_flight=True;e.pilot='pilot';e.blocked=''
    return e.bridge


def finish(e):
    e.phase='lobby';e.bridge=None;e.close(save=False)


def test_tf_failure_waits_for_stability_then_retries_same_goal(tmp_path):
    e=Engine(True,tmp_path)
    try:
        with e.lock:
            bridge=prepare(e);e.nav_result(False,'TF error',error_code=102)
            assert e.mode=='waiting_tf' and e.navigation['active']
            assert bridge.soft_requests and not bridge.commands and not bridge.targets
            t=e.retry_after+1;e.drive.heartbeat=t;e.recovery_tick(t)
            e.drive.heartbeat=t+1;e.recovery_tick(t+1);assert not bridge.targets
            e.drive.heartbeat=t+1.6;e.recovery_tick(t+1.6)
            assert bridge.targets==[e.markers[0]['id']] and e.mode=='navigation'
            assert e.retry_attempt==1
            e.nav_result(False,'TF again',error_code=102)
            assert e.mode=='waiting_tf' and e.retry_attempt==1
            assert all(v==w==0 for v,w,_ in bridge.commands)
            e.phase='lobby';e.bridge=None
    finally:finish(e)


@pytest.mark.parametrize('reason',['R · 즉시 정지','ESC · 일시정지','창 포커스 이탈'])
def test_explicit_stop_cancels_pending_automatic_retry(tmp_path,reason):
    e=Engine(True,tmp_path)
    try:
        with e.lock:
            bridge=prepare(e);e.nav_result(False,'TF',error_code=102);e.stop(reason)
            e.drive.heartbeat=time.monotonic()+30;e.recovery_tick(e.drive.heartbeat)
            assert e.retry_target is None and not bridge.targets and not e.navigation['active']
            e.phase='lobby';e.bridge=None
    finally:finish(e)


def test_sensor_wait_does_not_overlap_goal_cancel_or_ignore_deadman(tmp_path):
    e=Engine(True,tmp_path)
    try:
        with e.lock:
            bridge=prepare(e);e.wait_for_tf('위치 TF 수신 지연')
            assert bridge.cancels==1 and e.goal_in_flight
            t=e.retry_after+3;e.drive.heartbeat=t;e.recovery_tick(t)
            assert not bridge.targets
            e.nav_result(False,'canceled');assert not e.goal_in_flight and e.mode=='waiting_tf'
            e.drive.heartbeat=t-1;e.recovery_tick(t)
            assert e.retry_target is None and e.mode=='paused' and not bridge.targets
            e.phase='lobby';e.bridge=None
    finally:finish(e)


def test_other_navigation_errors_do_not_auto_retry(tmp_path):
    e=Engine(True,tmp_path)
    try:
        with e.lock:
            bridge=prepare(e);e.nav_result(False,'no path',error_code=208)
            assert e.mode=='paused' and e.retry_target is None and not bridge.targets
            e.phase='lobby';e.bridge=None
    finally:finish(e)


def test_nav_configuration_covers_local_costmap_and_tf_receivers():
    data={k:{'ros__parameters':{}} for k in ('controller_server','collision_monitor')}
    data['local_costmap']={'local_costmap':{'ros__parameters':{}}}
    result=configure_navigation(data)
    assert result['local_costmap']['local_costmap']['ros__parameters']['transform_tolerance']==.5
    for node in [result['controller_server'],result['collision_monitor'],result['local_costmap']['local_costmap']]:
        assert node['ros__parameters']['qos_overrides']['/tf']['subscription']['reliability']=='best_effort'
