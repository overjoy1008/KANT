"""Transport-independent driving, mapping and the explicitly labelled demo."""
from dataclasses import dataclass,field
from pathlib import Path
import heapq
import io
import json
import math
import time
import uuid

import numpy as np
from PIL import Image
import yaml

HARDWARE_LIMITS={'forward':.26,'backward':.26,'left':1.82,'right':1.82}
MANUAL_PROFILES=('safe','bold')
BOLD_SCAN_TIMEOUT=.35
LINEAR_ACCEL=.12
LINEAR_DECEL=.20
ANGULAR_ACCEL=2.5
ANGULAR_DECEL=3.5


@dataclass
class ControlledStop:
    started: float | None = None
    initial: tuple = (0.,0.)

    def begin(self,velocity,now):
        if self.started is None:self.started=now;self.initial=tuple(velocity)

    def step(self,now):
        if self.started is None:return 0.,0.
        elapsed=max(0.,now-self.started)
        if elapsed>=.30:return 0.,0.
        return approach(self.initial[0],0.,1.2*elapsed),approach(self.initial[1],0.,8.*elapsed)

    def clear(self):self.started=None


def manual_output(filtered,requested,limits):
    """Never replay a filtered command in the opposite direction to the input."""
    v,w=filtered;rv,rw=requested
    if not all(math.isfinite(x) for x in (v,w,rv,rw)):return 0.,0.
    if v*rv<=0:v=0.
    if w*rw<=0:w=0.
    v=math.copysign(min(abs(v),abs(rv)),v)
    w=math.copysign(min(abs(w),abs(rw)),w)
    return max(-limits['backward'],min(limits['forward'],v)),max(-limits['right'],min(limits['left'],w))


def validate_limits(data):
    if set(data)!=set(HARDWARE_LIMITS):raise ValueError('전진·후진·좌회전·우회전 값을 모두 지정하세요.')
    result={key:float(data[key]) for key in HARDWARE_LIMITS}
    if any(not math.isfinite(v) or not 0<=v<=HARDWARE_LIMITS[k] for k,v in result.items()):
        raise ValueError('Waffle Pi 상한은 직진 0.26m/s, 회전 1.82rad/s입니다.')
    return result


def wrap(angle):
    return math.atan2(math.sin(angle), math.cos(angle))


def approach(value, target, delta):
    return value + max(-delta, min(delta, target - value))


def smooth_increase(value,previous,dt,acceleration):
    if value*previous<0:previous=0.
    if abs(value)>abs(previous):return approach(previous,value,acceleration*max(0.,min(.1,dt)))
    return value


@dataclass
class Drive:
    speed: float = 0.0
    angular: float = 0.0
    max_speed: float = 0.26
    max_reverse: float = 0.26
    acceleration: float = LINEAR_ACCEL
    deceleration: float = LINEAR_DECEL
    turn_speed: float = 1.82
    turn_right: float = 1.82
    smooth_turns: bool = False
    heartbeat: float = -1e9
    keys: frozenset = frozenset()
    sequence: int = -1
    loss_stop: ControlledStop = field(default_factory=ControlledStop)

    def set_limits(self,data):
        limits=validate_limits(data)
        self.max_speed=limits['forward'];self.max_reverse=limits['backward']
        self.turn_speed=limits['left'];self.turn_right=limits['right']
        self.speed=max(-self.max_reverse,min(self.max_speed,self.speed))
        self.angular=max(-self.turn_right,min(self.turn_speed,self.angular))

    def input(self, keys, sequence, now):
        if sequence <= self.sequence:
            return False
        self.sequence = sequence
        self.keys = frozenset(keys) & {'w', 's', 'a', 'd'}
        self.heartbeat = now
        self.loss_stop.clear()
        return True

    def stop(self):
        self.speed = self.angular = 0.0
        self.keys = frozenset()
        self.loss_stop.clear()

    def step(self, dt, now):
        if now - self.heartbeat > 0.45:
            self.loss_stop.begin((self.speed,self.angular),self.heartbeat+.45)
            self.keys=frozenset();self.speed,self.angular=self.loss_stop.step(now)
            return self.speed,self.angular
        direction = int('w' in self.keys) - int('s' in self.keys)
        target = self.max_speed if direction>0 else -self.max_reverse if direction<0 else 0.
        rate = self.acceleration if target * self.speed >= 0 and abs(target) > abs(self.speed) else self.deceleration
        self.speed = approach(self.speed, target, rate * min(dt, 0.1))
        steer = int('a' in self.keys) - int('d' in self.keys)
        reverse = self.speed < -0.002 or (direction < 0 and self.speed <= 0.002)
        yaw_direction = steer * (-1 if reverse else 1)
        target_turn = yaw_direction * (self.turn_speed if yaw_direction>0 else self.turn_right)
        rate=ANGULAR_ACCEL if target_turn*self.angular>=0 and abs(target_turn)>abs(self.angular) else ANGULAR_DECEL
        self.angular=approach(self.angular,target_turn,rate*min(dt,.1))
        return self.speed, self.angular


class Grid:
    def __init__(self, data, resolution, origin):
        self.data = np.asarray(data, dtype=np.int16)
        if self.data.ndim != 2 or not self.data.size:
            raise ValueError('지도 크기가 올바르지 않습니다.')
        self.resolution = float(resolution)
        self.origin = list(map(float, origin))
        if not math.isfinite(self.resolution) or self.resolution <= 0:
            raise ValueError('지도 해상도가 올바르지 않습니다.')

    def cell(self, x, y):
        dx, dy = x-self.origin[0], y-self.origin[1]
        c, s = math.cos(self.origin[2]), math.sin(self.origin[2])
        return math.floor((c*dx+s*dy)/self.resolution), math.floor((-s*dx+c*dy)/self.resolution)

    def point(self, x, y):
        dx, dy = (x+.5)*self.resolution, (y+.5)*self.resolution
        c, s = math.cos(self.origin[2]), math.sin(self.origin[2])
        return self.origin[0]+c*dx-s*dy, self.origin[1]+s*dx+c*dy

    def free(self, x, y):
        cx, cy = self.cell(x, y)
        return 0 <= cy < self.data.shape[0] and 0 <= cx < self.data.shape[1] and 0 <= self.data[cy, cx] < 20

    def image(self, display=False):
        pixels = np.full(self.data.shape, 205, dtype=np.uint8)
        pixels[(self.data >= 0) & (self.data <= 19)] = 254
        pixels[self.data >= 65] = 0
        if display:
            rgb = np.empty((*pixels.shape, 3), dtype=np.uint8)
            rgb[:] = [29, 29, 31]
            rgb[pixels == 254] = [214, 213, 207]
            rgb[pixels == 0] = [80, 80, 84]
            return Image.fromarray(np.flipud(rgb))
        return Image.fromarray(np.flipud(pixels))

    def png(self):
        b = io.BytesIO(); self.image(True).save(b, 'PNG'); return b.getvalue()

    def meta(self, revision):
        return {'width':self.data.shape[1], 'height':self.data.shape[0], 'resolution':self.resolution,
                'origin':self.origin, 'revision':revision,
                'explored':round(float(np.count_nonzero(self.data >= 0))*self.resolution**2, 2)}

    def save(self, folder):
        self.image().save(folder/'map.pgm')
        (folder/'map.yaml').write_text(yaml.safe_dump({'image':'map.pgm', 'mode':'trinary',
            'resolution':self.resolution,'origin':self.origin,'negate':0,'occupied_thresh':.65,'free_thresh':.196}))


def marker(name, pose, home=False):
    name = str(name).strip()
    if not name or len(name) > 32:
        raise ValueError('마커 이름은 1~32자로 입력하세요.')
    values = {k:float(pose[k]) for k in ('x','y','yaw')}
    if not all(math.isfinite(v) and abs(v) < 1e5 for v in values.values()):
        raise ValueError('마커 좌표가 올바르지 않습니다.')
    values['yaw'] = wrap(values['yaw'])
    return {'id':uuid.uuid4().hex[:10], 'name':name, **values, 'home':home}


def save_session(folder, grid, markers, home, mode):
    folder.mkdir(parents=True, exist_ok=True)
    if grid is not None:
        grid.save(folder)
    (folder/'markers.json').write_text(json.dumps({'frame':'map','home':home,'markers':markers}, ensure_ascii=False, indent=2))
    (folder/'session.json').write_text(json.dumps({'mode':mode,'saved_at':time.time(),'map_saved':grid is not None}, indent=2))


class Demo:
    """Small ray-cast world; no ROS imports or hardware commands."""
    def __init__(self):
        self.pose = {'x':0.,'y':0.,'yaw':0.}
        self.obstacles = [(-5,-5,5,-4.85),(-5,4.85,5,5),(-5,-5,-4.85,5),(4.85,-5,5,5),
                          (1.8,1.1,3.0,2.2),(-2.8,1.4,-1.5,2.4),(-3.1,-2.6,-1.6,-1.5),(1.6,-2.9,3.3,-1.8)]
        self.grid = Grid(np.full((200,200),-1), .05, [-5,-5,0])
        self.revision = 0
        self.path = []
        self.target = None
        self.distance = 0.
        self.last_scan = -100.

    def solid(self,x,y,padding=0):
        return any(a-padding<=x<=c+padding and b-padding<=y<=d+padding for a,b,c,d in self.obstacles)

    def scan(self, now):
        if now-self.last_scan < .18:return
        self.last_scan = now
        p=self.pose
        cx,cy=self.grid.cell(p['x'],p['y'])
        self.grid.data[max(0,cy-3):min(200,cy+4),max(0,cx-3):min(200,cx+4)]=0
        for angle in np.linspace(-math.pi,math.pi,360,endpoint=False):
            c,s=math.cos(angle+p['yaw']),math.sin(angle+p['yaw'])
            for distance in np.arange(.06,3.5,.045):
                x,y=p['x']+c*distance,p['y']+s*distance;cx,cy=self.grid.cell(x,y)
                if not (0<=cx<200 and 0<=cy<200):break
                hit=self.solid(x,y)
                self.grid.data[cy,cx]=100 if hit else 0
                if hit:break
        self.revision+=1

    def move(self,v,w,dt):
        p=self.pose;p['yaw']=wrap(p['yaw']+w*dt)
        x,y=p['x']+v*math.cos(p['yaw'])*dt,p['y']+v*math.sin(p['yaw'])*dt
        if not self.solid(x,y,.18):p['x'],p['y']=x,y
        else:v=0.
        return v,w

    def plan(self, target):
        if not self.grid.free(target['x'],target['y']):raise ValueError('확인된 빈 공간의 마커를 선택하세요.')
        start=self.grid.cell(self.pose['x'],self.pose['y']);end=self.grid.cell(target['x'],target['y'])
        queue=[(0.,start)];cost={start:0.};parent={};found=False
        while queue:
            _,p=heapq.heappop(queue)
            if p==end:found=True;break
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                q=(p[0]+dx,p[1]+dy);x,y=self.grid.point(*q)
                if not (0<=q[0]<200 and 0<=q[1]<200) or not self.grid.free(x,y) or self.solid(x,y,.2):continue
                if dx and dy:
                    if self.solid(*self.grid.point(p[0]+dx,p[1]),.2) or self.solid(*self.grid.point(p[0],p[1]+dy),.2):continue
                value=cost[p]+math.hypot(dx,dy)
                if value>=cost.get(q,float('inf')):continue
                cost[q]=value;parent[q]=p;heapq.heappush(queue,(value+math.hypot(q[0]-end[0],q[1]-end[1]),q))
        if not found:raise ValueError('현재 지도에 이동 가능한 경로가 없습니다.')
        cells=[end]
        while cells[-1]!=start:cells.append(parent[cells[-1]])
        self.path=[self.grid.point(*c) for c in reversed(cells)][::3]
        self.path.append((target['x'],target['y']));self.target=dict(target)

    def navigation(self):
        p=self.pose;t=self.target
        while len(self.path)>1 and math.hypot(self.path[0][0]-p['x'],self.path[0][1]-p['y'])<.13:self.path.pop(0)
        self.distance=math.hypot(t['x']-p['x'],t['y']-p['y'])
        if self.distance<.10:
            angle=wrap(t['yaw']-p['yaw'])
            if abs(angle)<.12:self.target=None;self.path=[];return 0.,0.,True
            return 0.,max(-1.82,min(1.82,angle*2)),False
        target=self.path[0];angle=wrap(math.atan2(target[1]-p['y'],target[0]-p['x'])-p['yaw'])
        return .26*max(0.,math.cos(angle)),max(-1.82,min(1.82,angle*2.3)),False
