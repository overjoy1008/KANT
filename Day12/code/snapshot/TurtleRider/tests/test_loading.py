import threading
import time
from types import SimpleNamespace

import pytest
import engine as engine_module
import manipulator_build as build
from engine import Engine


def wait(predicate):
    until=time.monotonic()+2
    while not predicate() and time.monotonic()<until:time.sleep(.005)
    assert predicate()


def test_ready_controller_only_checks_cache_and_never_builds(monkeypatch):
    _,version,workspace=build.bundle();commands=[];progress=[]
    def execute(command,timeout):commands.append(command);return SimpleNamespace(stdout=version)
    def forbidden(*args,**kwargs):raise AssertionError('Cached controller must not build or transfer files')
    monkeypatch.setattr(build.subprocess,'run',forbidden);monkeypatch.setattr(build.subprocess,'Popen',forbidden)
    assert build.ensure(SimpleNamespace(execute=execute),lambda *args:progress.append(args))==workspace
    assert len(commands)==1 and 'ready.sha256' in commands[0] and progress[-1][1]==100


def test_controller_prepares_in_lobby_and_play_reuses_it(tmp_path,monkeypatch):
    release=threading.Event();preparing=threading.Event();calls=[]
    class SSH:
        ip='127.0.0.1'
        def connect(self,*args,**kwargs):pass
        def close(self):pass
    def ensure(ssh,progress):
        calls.append(1);progress('첫 준비 중',40);preparing.set();release.wait(2)
        progress('준비 완료',100);return 'prepared-controller'
    monkeypatch.setattr(engine_module,'ROOT',tmp_path);monkeypatch.setattr(engine_module,'interfaces',lambda:[])
    monkeypatch.setattr(engine_module,'SSH',SSH);monkeypatch.setattr(engine_module,'arm_installed',lambda _:True)
    monkeypatch.setattr(engine_module,'prepare_arm_controller',ensure)
    e=Engine(False,tmp_path/'sessions')
    def start_robot():
        assert e.arm_workspace=='prepared-controller'
        with e.lock:e.phase='playing'
    monkeypatch.setattr(e,'start_robot',start_robot)
    try:
        e.connect({});assert preparing.wait(1)
        assert e.phase=='lobby' and e.arm_preparation['percent']==40 and e.folder is None
        with pytest.raises(ValueError,match='준비'):e.start('pilot')
        release.set();wait(lambda:not e.arm_preparation['busy'])
        e.start('pilot');wait(lambda:e.phase=='playing')
        e.end_session(False);wait(lambda:e.phase=='lobby')
        e.start('pilot');wait(lambda:e.phase=='playing')
        assert len(calls)==1
    finally:release.set();e.close(save=False)


def test_first_build_streams_compiler_progress(monkeypatch):
    progress=[]
    ssh=SimpleNamespace(host='tb3-52',user='tb3-52',ip='127.0.0.1',socket='/tmp/fake.sock',
                        execute=lambda *args:SimpleNamespace(stdout='',returncode=0))
    monkeypatch.setattr(build.subprocess,'run',lambda *args,**kwargs:SimpleNamespace(returncode=0))
    class Process:
        returncode=0
        def __init__(self,args,stdout,**kwargs):stdout.write(b'[ 40%] Compiling\n[100%] Linking\n');stdout.flush()
        def poll(self):return 0
    monkeypatch.setattr(build.subprocess,'Popen',Process)
    build.ensure(ssh,lambda *args:progress.append(args))
    assert [p[1] for p in progress if p[1] is not None]==[0,0,40,95,100]
