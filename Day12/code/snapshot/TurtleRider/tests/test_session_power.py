import io
import pathlib
import socket
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

import pytest
import engine as engine_module

from engine import Engine
import robot_power


def wait(predicate):
    until=time.monotonic()+3
    while not predicate() and time.monotonic()<until:time.sleep(.01)
    assert predicate()


@pytest.mark.parametrize('save',[True,False])
def test_session_return_preserves_ssh_and_can_play_again(tmp_path,save):
    e=Engine(True,tmp_path);closed=[]
    e.ssh=SimpleNamespace(close=lambda:closed.append(True))
    try:
        e.start('pilot');wait(lambda:e.phase=='playing' and e.grid is not None)
        e.add_marker({'name':'마지막 위치'});draft=e.folder
        e.end_session(save);wait(lambda:e.phase=='lobby')
        assert not closed and not e.closed.is_set() and e.thread.is_alive()
        assert e.connected and e.pilot is None and e.folder is None and not e.markers
        assert not draft.exists()
        assert (tmp_path/draft.name/'markers.json').exists()==save
        e.start('pilot');wait(lambda:e.phase=='playing' and e.grid is not None)
        assert e.folder!=draft and len(e.markers)==1
    finally:e.close(save=False)


@pytest.mark.parametrize('action',['reboot','shutdown'])
@pytest.mark.parametrize('live_peer',[False,True])
def test_power_requires_confirmation_and_never_retries(tmp_path,monkeypatch,action,live_peer):
    addresses=[];old_closed=[]
    class FreshSSH:
        ip='10.2.161.52';host='tb3-52'
        def connect(self,host,user,address,stage,refresh=False):
            addresses.append(address);assert refresh and address==('10.2.161.52' if live_peer else '')
            stage('address',self.ip)
        def close(self):pass
    monkeypatch.setattr(engine_module,'ROOT',tmp_path);monkeypatch.setattr(engine_module,'SSH',FreshSSH)
    e=Engine(False,tmp_path);calls=[];release=threading.Event()
    def power(*args):calls.append(args);release.wait(2)
    monkeypatch.setattr(robot_power,'request',power)
    def current_address():
        if not live_peer:raise ValueError('Disconnected fixture')
        return '10.2.161.52'
    e.ssh=SimpleNamespace(ip='10.2.160.71',current_address=current_address,close=lambda:old_closed.append(True))
    try:
        e.connected=True;e.connection['ssh']=True
        e.profile['ip']='10.2.160.71';e.connection['address']='10.2.160.71'
        for confirmed,supported in [(False,True),('true',True),(True,False)]:
            with pytest.raises(ValueError):e.request_power(action,confirmed,supported)
        assert not calls
        e.request_power(action,True,True)
        wait(lambda:bool(calls))
        with pytest.raises(ValueError):e.request_power(action,True,True)
        release.set();wait(lambda:not e.power['busy'])
        assert len(calls)==1 and calls[0][1:]==('tb3-52',action,True)
        assert addresses==['10.2.161.52' if live_peer else ''] and old_closed==[True] and calls[0][0].ip=='10.2.161.52'
        assert e.profile['ip']==e.connection['address']=='10.2.161.52'
        assert e.phase=='lobby' and not e.connected and not e.closed.is_set()
        assert e.auto_connect==(action=='reboot')
    finally:release.set();e.close(save=False)


@pytest.mark.parametrize('host,torque,allowed',[
    ('another-robot',0,False),('tb3-52',1,False),('tb3-52',0,True)])
@pytest.mark.parametrize('action,flag',[('shutdown','-h'),('reboot','-r')])
def test_remote_power_checks_identity_and_off_before_any_sudo(monkeypatch,host,torque,allowed,action,flag):
    """Run the remote program with fake serial and sudo; no robot or OS action."""
    commands=[];original_exists=pathlib.Path.exists
    monkeypatch.setattr(pathlib.Path,'exists',lambda p:True if str(p)=='/dev/ttyACM0' else original_exists(p))
    monkeypatch.setattr(socket,'gethostname',lambda:host)
    monkeypatch.setattr(sys,'argv',['power','tb3-52',action,'1'])
    monkeypatch.setattr(sys,'stdin',io.StringIO('fixture-password\n'))
    monkeypatch.setattr(sys,'path',sys.path[:])
    class Port:
        def openPort(self):return True
        def setBaudRate(self,baud):assert baud==1000000;return True
        def closePort(self):pass
    class Packet:
        def read1ByteTxRx(self,port,device,address):return {408:1,411:2,199:torque}[address],0,0
        def read4ByteTxRx(self,port,device,address):assert address==400;return 0x345A314A,0,0
    monkeypatch.setitem(sys.modules,'dynamixel_sdk',SimpleNamespace(
        PortHandler=lambda _:Port(),PacketHandler=lambda _:Packet(),COMM_SUCCESS=0))
    def run(command,**kwargs):
        commands.append(command)
        return SimpleNamespace(returncode=1 if command[0]=='fuser' else 0,stdout='',stderr='')
    monkeypatch.setattr(subprocess,'run',run)
    if allowed:exec(compile(robot_power.REMOTE,'<fake-robot-power>','exec'),{})
    else:
        with pytest.raises(SystemExit):exec(compile(robot_power.REMOTE,'<fake-robot-power>','exec'),{})
    sudo=[c for c in commands if c[0]=='sudo']
    assert bool(sudo)==allowed
    if allowed:assert sudo[0][-3:]==['/usr/sbin/shutdown',flag,'now']


def test_live_ssh_peer_replaces_stale_cached_ip():
    import json
    from robot import SSH
    ssh=SSH();ssh.host='tb3-52';ssh.ip='10.2.160.71'
    ssh.execute=lambda *args:SimpleNamespace(returncode=0,stdout=json.dumps({'host':'tb3-52','ip':'10.2.161.52'}))
    assert ssh.current_address()=='10.2.161.52' and ssh.ip=='10.2.161.52'
    ssh.execute=lambda *args:SimpleNamespace(returncode=0,stdout=json.dumps({'host':'another-robot','ip':'10.2.161.53'}))
    with pytest.raises(ValueError,match='이름'):ssh.current_address()
    assert ssh.ip=='10.2.161.52'
