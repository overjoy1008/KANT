import threading
import time
import pytest

import engine as engine_module
from engine import Engine
from core import Drive,ControlledStop
from test_manual_profiles import bridge_fixture
from test_recovery_limits import prepare,finish


def wait_for(predicate,seconds=1):
    end=time.monotonic()+seconds
    while not predicate() and time.monotonic()<end:time.sleep(.005)
    assert predicate()


def test_reconnect_cadence_and_success_stop_retries(tmp_path,monkeypatch):
    calls=[]
    class FakeSSH:
        ip='127.0.0.1'
        def close(self):pass
        def connect(self,host,user,ip,stage,refresh=False):
            calls.append(refresh)
            if len(calls)<3:raise ValueError('offline fixture')
            stage('verified',{'host':host,'ip':self.ip,'user':user})
    monkeypatch.setattr(engine_module,'ROOT',tmp_path);monkeypatch.setattr(engine_module,'SSH',FakeSSH)
    monkeypatch.setattr(engine_module,'interfaces',lambda:[])
    e=Engine(False,tmp_path)
    try:
        assert e.manual_profile=='bold'
        e.auto_connect=True;e.connection_tick(time.monotonic())
        wait_for(lambda:e.phase=='error');deadline=e.next_connect
        assert 4.5<deadline-time.monotonic()<=5.
        e.connection_tick(deadline-.01);assert len(calls)==1
        e.connection_tick(deadline+.01);wait_for(lambda:len(calls)==2 and e.phase=='error')
        e.connection_tick(e.next_connect+.01);wait_for(lambda:e.connected)
        assert e.phase=='lobby' and calls==[True,True,True]
        e.connection_tick(e.next_connect+100);assert len(calls)==3
    finally:e.close(save=False)


def test_inflight_connection_does_not_overlap_or_overwrite_demo(tmp_path,monkeypatch):
    release=threading.Event();started=threading.Event();calls=[]
    class FakeSSH:
        def close(self):pass
        def connect(self,*args,**kwargs):
            calls.append(1);started.set();release.wait(1);raise ValueError('late failure')
    monkeypatch.setattr(engine_module,'SSH',FakeSSH);monkeypatch.setattr(engine_module,'interfaces',lambda:[])
    e=Engine(False,tmp_path)
    try:
        e.auto_connect=True;e.connection_tick(time.monotonic());assert started.wait(1)
        e.connection_tick(time.monotonic()+20);assert len(calls)==1
        e.select_demo();release.set();time.sleep(.04)
        assert e.kind=='demo' and e.connected and e.phase=='lobby' and not e.auto_connect
    finally:release.set();e.close(save=False)


def test_driving_key_cancels_goal_and_delivers_latest_manual_input(tmp_path):
    e=Engine(True,tmp_path)
    try:
        with e.lock:
            bridge=prepare(e);e.manual_profile='safe';e.input('pilot',['w'],10,sent_at=time.time())
            assert e.mode=='canceling' and e.takeover_pending and bridge.cancels==1
            assert bridge.soft_requests and not bridge.commands and e.retry_target is None
            e.input('pilot',['w','a'],11,sent_at=time.time())
            e.nav_result(False,'canceled')
            assert e.mode=='manual' and not e.navigation['active'] and e.drive.keys==frozenset(['w','a'])
            assert e.drive.speed>0  # Preserve motion when handing over, then slew.
            e.nav_result(False,'late TF failure',error_code=102)
            assert e.mode=='manual' and e.retry_target is None
            e.phase='lobby';e.bridge=None
    finally:finish(e)


def test_released_key_before_cancel_ack_is_not_replayed(tmp_path):
    e=Engine(True,tmp_path)
    try:
        with e.lock:
            prepare(e);e.manual_profile='safe';e.input('pilot',['w'],10);e.input('pilot',[],11);e.nav_result(False,'canceled')
            assert e.mode=='manual' and not e.drive.keys
            e.phase='lobby';e.bridge=None
    finally:finish(e)


def test_profile_toggle_keeps_manual_motion_and_can_take_over_navigation(tmp_path):
    e=Engine(True,tmp_path)
    try:
        with e.lock:
            bridge=prepare(e)
            with pytest.raises(ValueError):e.set_manual_profile('safe','someone_else')
            e.set_manual_profile('safe','pilot');assert e.takeover_pending
            e.nav_result(False,'canceled');speed=e.drive.speed
            e.set_manual_profile('bold','pilot')
            assert e.mode=='manual' and e.drive.speed==speed and not e.retry_target
            e.phase='lobby';e.bridge=None
    finally:finish(e)


def test_bold_takeover_never_waits_for_navigation_cancel_result(tmp_path):
    e=Engine(True,tmp_path)
    try:
        with e.lock:
            bridge=prepare(e);e.manual_profile='bold';e.input('pilot',['w'],10)
            assert e.mode=='manual' and e.drive.keys==frozenset(['w'])
            assert e.manual_cancel_pending and bridge.cancels==1
            e.input('pilot',['w','a'],11);assert e.drive.keys==frozenset(['w','a'])
            with pytest.raises(ValueError,match='이전 목표'):e.navigate(e.markers[0]['id'])
            e.nav_result(False,'late TF failure',error_code=102)
            assert not e.manual_cancel_pending and not e.goal_in_flight
            assert e.mode=='manual' and e.drive.keys==frozenset(['w','a']) and e.retry_target is None
            e.phase='lobby';e.bridge=None
    finally:finish(e)


def test_acceleration_and_key_release_take_multiple_frames():
    d=Drive()
    for i in range(60):d.input(['w','a'],i,i*.05);d.step(.05,i*.05)
    assert d.speed==.26 and d.angular==1.82
    speeds=[];turns=[]
    for i in range(60,88):
        d.input([],i,i*.05);v,w=d.step(.05,i*.05);speeds.append(v);turns.append(w)
    assert 0<speeds[0]<.26 and speeds[10]>0 and speeds[-1]==0
    assert 0<turns[0]<1.82 and turns[4]>0 and turns[-1]==0
    assert all(a>=b for a,b in zip(speeds,speeds[1:]))


def test_sensor_loss_ramps_down_but_collision_still_stops_immediately():
    b,output,now=bridge_fixture();b.last_output=(.26,1.82);b.engine.blocked='LiDAR 수신 지연'
    values=[]
    for dt in (0.,.025,.05,.075,.10,.15,.20,.25,.30):
        b.publish_output(now+dt);values.append(output['motor'][-1])
    assert values[0]==(.26,1.82) and 0<values[2][0]<.26 and values[-1]==(0.,0.)
    assert all(a[0]>=c[0] and a[1]>=c[1] for a,c in zip(values,values[1:]))
    b,output,now=bridge_fixture();b.engine.blocked='LiDAR 수신 지연'
    b.outputs['safe']=(0.,0.,now,time.time());b.collision_states['safe']=(1,'BodyStop',now)
    b.publish_output(now);assert output['motor'][-1]==(0.,0.)


def test_controlled_stop_has_fixed_wall_clock_deadline():
    stop=ControlledStop();stop.begin((.26,1.82),10.)
    stop.begin((.26,1.82),10.2)
    assert 0<stop.step(10.1)[0]<.26
    assert stop.step(10.31)==(0.,0.)
