import threading
import time
from pathlib import Path

import pytest

import engine as engine_module
import robot as robot_module
from discovery import number_profile,parse_robot_rows,prime_wifi_neighbours
from engine import Engine
from robot import SSH


def test_number_profile_resets_another_robots_cached_ip():
    old={'host':'tb3-52','user':'tb3-52','ip':'10.2.161.52','domain':82}
    assert number_profile('52',old)==old
    assert number_profile('53',old)=={'host':'tb3-53','user':'tb3-53','ip':'','domain':83}
    assert number_profile('1')['host']=='tb3-01'
    for invalid in ('',0,203,'52;echo hello','tb3-52',True):
        with pytest.raises(ValueError):number_profile(invalid)


def test_course_output_requires_exact_name_and_complete_valid_row():
    output='''이 PC: 10.2.160.174/23 (wlp128s20f3)
IP               NAME       MAC                 NOTE
10.2.161.49      tb3-49     2c:cf:67:47:4d:6c
10.2.161.52      tb3-52     2c:cf:67:47:4d:69   전에 접속한 로봇
10.2.160.71      tb3-52     2c:cf:67:47:4d:69
10.2.161.52      tb3-52     2c:cf:67:47:4d:69
999.2.161.52     tb3-52     2c:cf:67:47:4d:69
10.2.161.53      tb3-520    2c:cf:67:47:4d:70
  10.2.161.54 tb3-52
'''
    assert [r['ip'] for r in parse_robot_rows(output,'tb3-52')]==['10.2.161.52','10.2.160.71']
    assert parse_robot_rows(output,'tb3')==[]


def test_discovery_invokes_course_script_with_exact_number(monkeypatch):
    calls=[];stages=[]
    class Process:
        def __init__(self,args,**kwargs):calls.append(args)
        def communicate(self,timeout=60):return '10.2.161.52 tb3-52 2c:cf:67:47:4d:69\n',''
    monkeypatch.setattr(robot_module,'discovery_script',lambda:Path('/course/find_robot.sh'))
    monkeypatch.setattr(robot_module.subprocess,'Popen',Process)
    ssh=SSH()
    assert ssh.discover('tb3-52',lambda *args:stages.append(args))=='10.2.161.52'
    assert calls==[['bash','/course/find_robot.sh','tb3-52']]
    assert stages[-1][1]['status']=='found'


def test_icmp_fallback_stays_within_wifi_and_bounds_scan():
    visited=[]
    prime_wifi_neighbours('192.168.4.2/30',visited.append)
    assert visited==['192.168.4.1']
    with pytest.raises(ValueError):prime_wifi_neighbours('10.2.160.174/16',visited.append)


def test_canceled_search_cannot_start_later(monkeypatch):
    monkeypatch.setattr(robot_module,'discovery_script',lambda:Path('/course/find_robot.sh'))
    monkeypatch.setattr(robot_module.subprocess,'Popen',lambda *a,**k:pytest.fail('Canceled search was launched'))
    ssh=SSH();ssh.close()
    with pytest.raises(ValueError,match='취소'):ssh.discover('tb3-52',lambda *args:None)


def test_number_change_ignores_old_inflight_results(tmp_path,monkeypatch):
    started=threading.Event();release=threading.Event()
    class FakeSSH:
        ip=''
        def close(self):pass
        def connect(self,host,user,ip,stage,refresh=False):
            if host=='tb3-52':started.set();release.wait(2)
            self.ip='10.2.161.'+host.split('-')[1]
            stage('verified',{'host':host,'ip':self.ip,'user':user})
    monkeypatch.setattr(engine_module,'ROOT',tmp_path);monkeypatch.setattr(engine_module,'SSH',FakeSSH)
    monkeypatch.setattr(engine_module,'interfaces',lambda:[])
    e=Engine(False,tmp_path)
    try:
        e.configure_robot('52');assert started.wait(1)
        e.configure_robot('53')
        deadline=time.monotonic()+2
        while not e.connected and time.monotonic()<deadline:time.sleep(.01)
        release.set();time.sleep(.06)
        assert e.connected and e.profile['host']=='tb3-53' and e.profile['ip']=='10.2.161.53'
        assert e.snapshot()['robot_number']==53 and e.profile['domain']==83
    finally:release.set();e.close(save=False)
