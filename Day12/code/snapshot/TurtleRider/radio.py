"""Nonblocking radio intent and acknowledgements; no audio or ROS at import."""
import math
import threading
import time

BPM=125
EIGHTH_MS=30000//BPM
PLAY,STOP,KEEPALIVE=64,65,66
PROTOCOL='turtlerider-radio-1'
MAGIC=0x31525254
SCALE=(0,2,4,5,7,9,11)
DEGREES=tuple(value for root in (1,2,4,1) for _ in range(2) for value in (root,8,5,4,11,5,10,5))


def frequency(degree):
    index=degree-1
    midi=62+12*(index//7)+SCALE[index%7]
    return round(440*2**((midi-69)/12))


class Radio:
    def __init__(self):
        self.lock=threading.RLock();self.installed=False;self.ready=False;self.desired=False
        self.status='준비 필요';self.error='';self.generation=0;self.pending=None
        self.last_sent=-math.inf;self.last_ack=0.;self.sent_stop=-1;self.installing=False

    def prepare(self,installed):
        with self.lock:
            self.installed=bool(installed);self.ready=False;self.desired=False;self.pending=None
            self.status='정지' if installed else '준비 필요';self.error=''

    def play(self):
        with self.lock:
            if not self.installed:raise ValueError('메뉴에서 부저 기능을 먼저 설치하세요.')
            if not self.ready:raise ValueError('플레이로 로봇을 준비한 뒤 라디오를 재생하세요.')
            self.generation+=1;self.desired=True;self.pending=PLAY;self.status='재생 준비';self.error=''

    def stop(self):
        with self.lock:
            self.generation+=1;was_playing=self.desired or self.status in ('재생 중','재생 준비','정지 확인 중')
            self.desired=False
            self.pending=STOP if self.installed and (was_playing or self.ready) else None
            self.status='정지 확인 중' if self.pending is not None else '정지' if self.installed else '준비 필요'

    def next_command(self,now,ready):
        with self.lock:
            self.ready=ready
            if not ready:return None
            if self.pending is not None:
                value=self.pending;self.pending=None;self.last_sent=now
                return self.generation,value
            if self.desired and self.status=='재생 중' and now-self.last_sent>=.45:
                self.last_sent=now;return self.generation,KEEPALIVE
            if self.status=='정지 확인 중' and now-self.last_sent>=.2:
                self.last_sent=now;return self.generation,STOP
            return None

    def acknowledge(self,generation,value,success,message='',now=None):
        with self.lock:
            if generation!=self.generation:return
            if not success:
                self.error=message or '부저 명령 전달 실패';self.desired=False
                self.pending=STOP if value!=STOP else None;self.status='정지 확인 중'
                return
            self.last_ack=time.monotonic() if now is None else now
            if value==STOP:self.status='정지';self.desired=False;self.pending=None
            elif self.desired:self.status='재생 중'

    def snapshot(self):
        with self.lock:
            return {'installed':self.installed,'ready':self.ready,'playing':self.desired,
                'status':self.status,'error':self.error,'installing':self.installing,
                'bpm':BPM,'eighth_ms':EIGHTH_MS,'key':'D major','root':'D4','notes':len(DEGREES)}
