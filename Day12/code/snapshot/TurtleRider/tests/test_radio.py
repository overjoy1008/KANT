from radio import Radio,DEGREES,BPM,EIGHTH_MS,frequency,PLAY,STOP,KEEPALIVE


def test_user_score_and_eighth_note_timing():
    assert BPM==125 and EIGHTH_MS==240 and len(DEGREES)==64
    assert [DEGREES[i] for i in (0,8,16,24,32,40,48,56)]==[1,1,2,2,4,4,1,1]
    assert [frequency(n) for n in (1,2,4,5,8,10,11)]==[294,330,392,440,587,740,784]


def test_no_automatic_play_even_after_install_and_connect():
    r=Radio();r.prepare(True)
    for i in range(20):assert r.next_command(i,True) is None
    assert not r.snapshot()['playing'] and r.snapshot()['status']=='정지'


def test_stop_discards_queued_play_and_ignores_late_start_ack():
    r=Radio();r.prepare(True);r.ready=True;r.play();r.stop()
    generation,value=r.next_command(1,True);assert value==STOP
    r.acknowledge(generation,value,True)
    r.play();old_generation,value=r.next_command(2,True);assert value==PLAY
    r.stop();generation,value=r.next_command(2.01,True);assert value==STOP
    r.acknowledge(generation,value,True);r.acknowledge(old_generation,PLAY,True)
    assert not r.snapshot()['playing'] and r.snapshot()['status']=='정지'
    assert r.next_command(5,True) is None


def test_keepalive_is_lightweight_and_never_a_start_command():
    r=Radio();r.prepare(True);r.ready=True;r.play();generation,value=r.next_command(0,True)
    assert value==PLAY;r.acknowledge(generation,value,True)
    assert r.next_command(.2,True) is None
    assert r.next_command(.5,True)==(generation,KEEPALIVE)
    r.stop();assert r.next_command(.51,True)[1]==STOP


def test_firmware_stop_is_synchronous_without_any_real_audio(tmp_path):
    import subprocess
    from pathlib import Path
    root=Path(__file__).resolve().parents[1];exe=tmp_path/'fake-radio'
    subprocess.run(['g++','-std=c++11','-Wall','-Wextra','-Werror',str(root/'tests/test_radio_firmware.cpp'),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)


def test_stop_bypasses_an_unanswered_play_request():
    from concurrent.futures import Future
    from types import SimpleNamespace
    from robot import ROSBridge
    class Client:
        def __init__(self):self.sent=[];self.futures=[]
        def service_is_ready(self):return True
        def call_async(self,request):
            future=Future();self.sent.append(request.value);self.futures.append(future);return future
        def remove_pending_request(self,f):pass
    r=Radio();r.prepare(True);r.ready=True;r.play()
    b=object.__new__(ROSBridge);b.engine=SimpleNamespace(radio=r);b.sound=Client();b.sound_pending={};b.Sound=SimpleNamespace(Request=lambda:SimpleNamespace(value=0))
    b.radio_tick();assert b.sound.sent==[PLAY]
    r.stop();b.radio_tick();assert b.sound.sent==[PLAY,STOP]
    b.sound.futures[1].set_result(SimpleNamespace(success=True,message=''))
    b.sound.futures[0].set_result(SimpleNamespace(success=True,message='late'))
    assert not r.snapshot()['playing'] and r.snapshot()['status']=='정지'


def test_firmware_install_requires_explicit_button_confirmation(tmp_path,monkeypatch):
    import pytest,time
    import engine as module
    from engine import Engine
    calls=[];monkeypatch.setattr(module.firmware_install,'bundle',lambda:{})
    monkeypatch.setattr(module.firmware_install,'install',lambda *args:calls.append('install'))
    e=Engine(True,tmp_path)
    try:
        with pytest.raises(ValueError,match='확인'):e.install_radio(False)
        assert calls==[]
        with e.lock:
            e.kind='robot';e.connected=True;e.phase='lobby'
            e.manipulator.prepare(False,False)  # This test installs on a Waffle without an arm.
        e.install_radio(True)
        deadline=time.monotonic()+2
        while not calls and time.monotonic()<deadline:time.sleep(.01)
        assert calls==['install'] and not e.radio.snapshot()['playing']
    finally:e.close(save=False)


def test_built_upload_container_matches_raw_firmware_and_source():
    from pathlib import Path
    import hashlib,struct
    from firmware_install import bundle
    root=Path(__file__).resolve().parents[1]/'firmware';m=bundle();data=(root/m['binary']).read_bytes()
    magic,name,version,length,reserved=struct.unpack('<I128s128sI1024s',data[:1288])
    assert magic==0x5555AAAA and length==len(data)-1288 and name.startswith(b'turtlerider')
    assert data[1288:]==(root/'turtlerider_waffle_radio.bin').read_bytes()
    assert hashlib.sha256(data[1288:]).hexdigest()==m['payload_sha256']
    assert hashlib.sha256((root/'TurtleRiderRadio.h').read_bytes()).hexdigest()==m['header_sha256']
    stack,reset=struct.unpack('<II',data[1288:1296])
    assert 0x20000000<=stack<0x20050000 and 0x08040000<=reset<0x08100000
