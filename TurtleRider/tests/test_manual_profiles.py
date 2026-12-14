import time
import threading
from types import SimpleNamespace

import pytest

from core import Drive,manual_output,smooth_increase,BOLD_SCAN_TIMEOUT,ControlledStop
from engine import Engine
from nav_config import manual_collision_config
from robot import ROSBridge


def test_bold_manual_ignores_sensor_latency_and_monitor_readiness(tmp_path):
    e=Engine(True,tmp_path);ages={'scan':.05,'odom':.05,'tf':30.,'camera':30.}
    try:
        with e.lock:
            e.kind='robot';e.manual_profile='bold'
            e.bridge=SimpleNamespace(thread=SimpleNamespace(is_alive=lambda:True),manual_ready=lambda p:True,
                ready=lambda:False,ages=lambda:ages)
            assert e.health_issue(manual=True)==''
            assert e.health_issue()!=''
            ages['scan']=BOLD_SCAN_TIMEOUT+.01
            assert e.health_issue(manual=True)==''
            ages['scan']=.05;e.bridge.manual_ready=lambda p:False
            ages.update(scan=40.,odom=40.,tf=40.,camera=40.)
            assert e.health_issue(manual=True)==''
            e.manual_profile='safe';assert e.health_issue(manual=True)!=''
            e.bridge=None
    finally:e.bridge=None;e.close(save=False)


def test_filtered_manual_command_cannot_reverse_or_exceed_request():
    limits={'forward':.26,'backward':.26,'left':1.82,'right':1.82}
    assert manual_output((-.2,-1.),(.1,.4),limits)==(0.,0.)
    assert manual_output((.26,1.82),(.1,.4),limits)==(.1,.4)
    assert manual_output((.1,.3),(0.,0.),limits)==(0.,0.)
    assert manual_output((float('nan'),.1),(.1,.1),limits)==(0.,0.)


def test_bold_steering_and_collision_recovery_accelerate_smoothly():
    d=Drive(smooth_turns=True);d.input(['w','a'],1,0.)
    v,w=d.step(.05,.05);assert 0<v<.02 and 0<w<.2
    d.input(['w'],2,.1);assert d.step(.05,.1)[1]==0.
    assert smooth_increase(.26,0.,.05,.18)==pytest.approx(.009)
    assert smooth_increase(0.,.26,.05,.18)==0.
    assert smooth_increase(-.26,.26,.05,.18)==pytest.approx(-.009)


def test_mode_switch_and_old_input_cannot_resume_movement(tmp_path):
    e=Engine(True,tmp_path)
    try:
        with e.lock:
            e.pilot='pilot';e.phase='playing';e.mode='manual'
            e.input('pilot',['w'],1);e.drive.step(.1,time.monotonic())
            assert e.drive.speed>0
            e.set_manual_profile('bold')
            assert e.mode=='manual' and e.drive.speed>0 and e.drive.smooth_turns
            with pytest.raises(ValueError):e.set_manual_profile('unsafe')
            before=e.drive.heartbeat;e.input('pilot',['w'],2,sent_at=time.time()-2)
            assert e.drive.heartbeat==before
            e.phase='lobby'
    finally:e.phase='lobby';e.close(save=False)


def test_bold_collision_path_keeps_body_and_approach_detection_enabled():
    p=manual_collision_config()['turtlerider_manual_collision_monitor']['ros__parameters']
    assert not p['base_shift_correction']
    assert p['scan']['enabled'] and 0<p['scan']['source_timeout']<=.35
    assert p['BodyStop']['enabled'] and p['BodyStop']['action_type']=='stop'
    assert p['Approach']['enabled'] and p['Approach']['time_before_collision']>0


def bridge_fixture():
    def message():
        return SimpleNamespace(header=SimpleNamespace(stamp=SimpleNamespace(sec=int(time.time()),nanosec=0),frame_id=''),
            twist=SimpleNamespace(linear=SimpleNamespace(x=0.),angular=SimpleNamespace(z=0.)))
    now=time.monotonic();b=object.__new__(ROSBridge);captured={'safe':[],'bold':[],'motor':[]}
    b.engine=SimpleNamespace(lock=threading.RLock(),mode='manual',manual_profile='safe',blocked='',brake_until=0.,
        drive=SimpleNamespace(heartbeat=now,speed=.1,angular=.2),limits={'forward':.26,'backward':.26,'left':1.82,'right':1.82})
    b.Twist=message;b.node=SimpleNamespace(get_clock=lambda:SimpleNamespace(now=lambda:SimpleNamespace(to_msg=lambda:message().header.stamp)))
    for field,key in [('pub','safe'),('manual_pub','bold'),('brake','motor')]:
        setattr(b,field,SimpleNamespace(publish=lambda m,key=key:captured[key].append((m.twist.linear.x,m.twist.angular.z))))
    b.outputs={};b.last_output=(.1,.2);b.output_at=now-.05;b.rejected_outputs=0
    b.controlled_stop=ControlledStop();b.collision_states={};b.soft_stop_reason='';b.output_reason='';b.ages=lambda:{'scan':.01,'odom':.01,'tf':.01,'camera':.01}
    return b,captured,now


def test_motor_output_chooses_one_filtered_source_and_obeys_deadman():
    b,output,now=bridge_fixture();stamp=time.time()
    b.outputs={'safe':(.1,.2,now,stamp),'bold':(0.,0.,now,stamp)}
    b.publish_output(now);assert output['motor'][-1]==(.1,.2)
    b.engine.manual_profile='bold';b.publish_output(now+.01);assert output['motor'][-1]==(.1,.2)
    b.engine.mode='navigation';b.publish_output(now+.02);assert 0<output['motor'][-1][0]<=.1
    b.publish_output(now+1);assert output['motor'][-1]==(0.,0.)


def test_emergency_stop_never_publishes_nonzero_unfiltered_command():
    b,output,now=bridge_fixture();b.command(.26,1.82,brake=True)
    assert all(packet==(0.,0.) for stream in output.values() for packet in stream)


def test_bold_direct_input_wins_over_collision_and_all_stale_telemetry():
    b,output,now=bridge_fixture();b.engine.manual_profile='bold';b.engine.blocked='LiDAR 수신 지연 · 정지'
    b.outputs={'safe':(0.,0.,now,time.time()),'bold':(0.,0.,now,time.time())}
    b.collision_states={'bold':(1,'BodyStop',now),'safe':(1,'BodyStop',now)}
    b.ages=lambda:{'scan':100.,'odom':100.,'tf':100.,'camera':100.}
    b.publish_output(now);assert output['motor'][-1]==(.1,.2)
    assert not b.output_reason
    b.engine.brake_until=now+1;b.publish_output(now+.05);assert output['motor'][-1]==(0.,0.)


def test_bold_keeps_input_disconnect_stop_despite_ignoring_sensors():
    b,output,now=bridge_fixture();b.engine.manual_profile='bold'
    b.engine.drive.heartbeat=now-.6;b.publish_output(now)
    assert output['motor'][-1]==(.1,.2) and b.controlled_stop.started is not None
    b.publish_output(now+.1);assert output['motor'][-1]==(0.,0.)


def test_opposite_and_old_filtered_packets_cannot_overwrite_good_packet():
    b,output,now=bridge_fixture();m=b.Twist();stamp=time.time();m.header.stamp.sec=int(stamp);m.header.stamp.nanosec=int((stamp-int(stamp))*1e9)
    m.twist.linear.x=.1;m.twist.angular.z=.2;b.filtered('safe',m);good=b.outputs['safe']
    m.twist.linear.x=-.2;b.filtered('safe',m);assert b.outputs['safe']==good
    m.twist.linear.x=.26;m.header.stamp.sec-=5;b.filtered('safe',m)
    assert b.outputs['safe']==good and b.rejected_outputs==2
