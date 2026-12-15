"""OpenSSH connection, owned processes, and the Jazzy ROS adapter."""
from pathlib import Path
import json
import math
import os
import re
import shlex
import signal
import subprocess
import threading
import time
import uuid
import socket

from core import Grid,manual_output,smooth_increase,ControlledStop,LINEAR_ACCEL,ANGULAR_ACCEL,BOLD_SCAN_TIMEOUT
from discovery import discovery_script,parse_robot_rows,prime_wifi_neighbours

ROOT = Path(__file__).resolve().parent


def run(args, timeout=8, **kwargs):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout, **kwargs)


def interfaces():
    result=[]
    try:
        for line in run(['nmcli','-t','--escape','no','-f','DEVICE,TYPE,STATE,CONNECTION','device','status']).stdout.splitlines():
            parts=line.split(':',3)
            if len(parts)==4 and parts[1]=='wifi':
                name,_,state,connection=parts
                addresses=json.loads(run(['ip','-j','-4','addr','show','dev',name]).stdout or '[]')
                address=next((a for d in addresses for a in d.get('addr_info',[]) if a.get('scope')=='global'),None)
                ip=address['local'] if address else None
                result.append({'device':name,'state':state,'connection':connection,'ip':ip,
                    'cidr':f"{ip}/{address['prefixlen']}" if address else None})
    except (OSError,ValueError,subprocess.TimeoutExpired):pass
    return result


class SSH:
    def __init__(self):
        self.socket=Path('/tmp')/f'turtlerider-{os.getuid()}-{uuid.uuid4().hex[:12]}.sock'
        self.host=self.user=self.ip='';self.auth=None;self.search=None;self.closed=threading.Event()

    def discover(self,host,on_stage,wifi=None):
        script=discovery_script()
        if script is None:return None
        on_stage('discovery',{'method':'find_robot.sh','status':'searching','host':host})
        if wifi and wifi.get('cidr'):
            check=run(['ping','-c','1','-W','1','127.0.0.1'],2)
            if 'Operation not permitted' in check.stderr or 'permission denied' in check.stderr.lower():
                prime_wifi_neighbours(wifi['cidr'],lambda ip:not self.closed.is_set() and self.port_open(ip,.25))
        if self.closed.is_set():raise ValueError('로봇 검색을 취소했습니다.')
        self.search=subprocess.Popen(['bash',str(script),host],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
        try:output,error=self.search.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            os.killpg(self.search.pid,signal.SIGTERM);output,error=self.search.communicate()
        rows=parse_robot_rows(output,host)
        on_stage('discovery',{'method':'find_robot.sh','status':'found' if rows else 'not_found','host':host,'matches':rows})
        return next((row['ip'] for row in rows if row['ip']==self.ip),rows[0]['ip'] if rows else None)

    @staticmethod
    def port_open(ip,timeout=.7):
        try:
            with socket.create_connection((ip,22),timeout=timeout):return True
        except OSError:return False

    def connect(self,host,user,ip,on_stage,refresh=False):
        if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,100}',host):raise ValueError('호스트 이름을 확인하세요.')
        if not re.fullmatch(r'[a-zA-Z_][a-zA-Z0-9_-]{0,40}',user):raise ValueError('SSH 사용자 이름을 확인하세요.')
        if ip:
            import ipaddress
            try:ip=str(ipaddress.IPv4Address(ip))
            except ValueError:raise ValueError('IPv4 주소를 확인하세요.')
        self.host,self.user=host.removesuffix('.local'),user
        self.ip=ip
        wifi=next((x for x in interfaces() if x['ip']),None)
        on_stage('wifi',wifi or {'device':'기본 경로','connection':'유선 또는 기타 연결','ip':None})
        cached=bool(ip and self.port_open(ip))
        found=None if cached else self.discover(self.host,on_stage,wifi)
        if self.closed.is_set():raise ValueError('로봇 검색을 취소했습니다.')
        if found:ip=found
        if not found and not cached:
            candidates=[]
            commands=[['getent','ahostsv4',self.host+'.local']]
            if wifi:commands.insert(0,['resolvectl','query','-4','-i',wifi['device'],'-p','mdns',self.host+'.local'])
            for command in commands:
                try:
                    text=run(command,2 if refresh else 5).stdout
                    candidates=re.findall(r'\b(?:\d{1,3}\.){3}\d{1,3}\b',text)
                    if candidates:break
                except (OSError,subprocess.TimeoutExpired):continue
            if candidates:ip=candidates[0]
            elif not ip:raise ValueError(self.host+' 검색 실패 · 로봇 전원과 같은 Wi-Fi 연결을 확인하세요.')
        self.ip=ip;on_stage('address',ip)
        command=['ping','-c','1' if refresh else '2','-W','1']
        if wifi:command+=['-I',wifi['device']]
        response=run(command+[ip],5)
        latency=re.search(r'= [\d.]+/([\d.]+)/',response.stdout)
        denied='Operation not permitted' in response.stderr or 'permission denied' in response.stderr.lower()
        on_stage('ping',{'ok':response.returncode==0,'ms':float(latency[1]) if latency else None,'restricted':denied})
        if self.closed.is_set():raise ValueError('로봇 연결을 취소했습니다.')
        on_stage('ssh','SSH 인증 중')
        env=os.environ.copy();env.update(SSH_ASKPASS=str(ROOT/'askpass.py'),SSH_ASKPASS_REQUIRE='force')
        self.auth=subprocess.Popen(['ssh','-fNM','-S',str(self.socket),'-o','ControlMaster=yes','-o','ControlPersist=600',
            '-o','ConnectTimeout='+('3' if refresh else '8'),'-o','ServerAliveInterval=5','-o','ServerAliveCountMax=2',
            '-o','StrictHostKeyChecking=ask','-o',f'HostKeyAlias={self.host}.local',f'{user}@{ip}'],
            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=env,start_new_session=True)
        try:
            _,error=self.auth.communicate(timeout=100)
        except subprocess.TimeoutExpired:
            os.killpg(self.auth.pid,signal.SIGTERM);raise ValueError('SSH 인증 시간이 초과됐습니다.')
        if self.auth.returncode:raise ValueError('SSH 연결 실패 · '+error.strip()[-260:])
        actual=self.execute('hostname',6).stdout.strip().splitlines()[-1:]
        if actual!=[self.host]:
            self.close();raise ValueError(f'로봇 이름 불일치: {actual}. 장비 주소를 확인하세요.')
        on_stage('verified',{'host':self.host,'ip':self.ip,'user':self.user})

    def execute(self, command, timeout=10, **kwargs):
        return run(['ssh','-S',str(self.socket),'-o','BatchMode=yes','-o','ConnectTimeout=3',
                    '-o',f'HostKeyAlias={self.host}.local',f'{self.user}@{self.ip}',command],timeout,**kwargs)

    def current_address(self):
        """Read the live SSH server's address instead of a saved profile."""
        import ipaddress
        code="import json,os,socket; parts=os.environ.get('SSH_CONNECTION','').split(); print(json.dumps({'host':socket.gethostname(),'ip':parts[2] if len(parts)==4 else ''}))"
        result=self.execute('python3 -c '+shlex.quote(code),5)
        if result.returncode:raise ValueError('현재 SSH 연결의 주소를 확인하지 못했습니다.')
        data=json.loads(result.stdout.strip().splitlines()[-1])
        if data['host']!=self.host:raise ValueError('현재 SSH 로봇 이름이 다릅니다.')
        self.ip=str(ipaddress.IPv4Address(data['ip']))
        return self.ip

    def start_remote(self, command, tag, session):
        log=f'/tmp/turtlerider-{session}-{tag}.log'
        script=f'setsid bash -lc {shlex.quote(command)} > {shlex.quote(log)} 2>&1 < /dev/null & rider_pid=$!; '
        script+='printf "%s " "$rider_pid"; awk \'{print $22}\' "/proc/$rider_pid/stat"'
        r=self.execute('bash -c '+shlex.quote(script))
        parts=r.stdout.strip().split()
        if r.returncode or len(parts)!=2 or not all(p.isdigit() for p in parts):raise RuntimeError(f'{tag} 실행 실패: {r.stderr[-200:]}')
        return {'pid':int(parts[0]),'start':parts[1],'tag':tag,'log':log}

    def stop_remote(self, item):
        code=f'''import os,signal,pathlib,time
p=pathlib.Path('/proc/{item['pid']}/stat')
try:
 if p.read_text().split()[21]=={item['start']!r}:
  os.killpg({item['pid']},signal.SIGINT)
except (OSError,IndexError): pass
'''
        try:self.execute('python3 -c '+shlex.quote(code),5)
        except (OSError,subprocess.TimeoutExpired):pass

    def close(self):
        self.closed.set()
        if self.search and self.search.poll() is None:
            try:os.killpg(self.search.pid,signal.SIGTERM)
            except ProcessLookupError:pass
        if self.auth and self.auth.poll() is None:
            try:os.killpg(self.auth.pid,signal.SIGTERM)
            except ProcessLookupError:pass
        if self.socket.exists():
            try:run(['ssh','-S',str(self.socket),'-O','exit',f'{self.user}@{self.ip}'],3)
            except (OSError,subprocess.TimeoutExpired):pass


class Processes:
    def __init__(self):self.items=[]

    def start(self, args, env, log):
        stream=open(log,'w')
        try:p=subprocess.Popen(args,env=env,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
        finally:stream.close()
        self.items.append(p);return p

    def stop(self):
        for p in reversed(self.items):
            if p.poll() is None:
                try:os.killpg(p.pid,signal.SIGINT)
                except ProcessLookupError:pass
        for p in reversed(self.items):
            try:p.wait(timeout=6)
            except subprocess.TimeoutExpired:
                try:os.killpg(p.pid,signal.SIGTERM)
                except ProcessLookupError:pass
                try:p.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    try:os.killpg(p.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
        self.items=[]


class ROSBridge:
    def __init__(self,engine):
        import rclpy
        from rclpy.context import Context
        from rclpy.node import Node
        from rclpy.executors import SingleThreadedExecutor
        from rclpy.action import ActionClient
        from rclpy.parameter_client import AsyncParameterClient
        from rclpy.parameter import Parameter
        from rcl_interfaces.srv import SetParametersAtomically
        from rclpy.qos import QoSProfile,ReliabilityPolicy,DurabilityPolicy
        from rclpy.signals import SignalHandlerOptions
        from rclpy.time import Time
        from tf2_ros import Buffer,TransformListener
        from nav_msgs.msg import OccupancyGrid,Odometry,Path as ROSPath
        from sensor_msgs.msg import LaserScan,CompressedImage,BatteryState
        from geometry_msgs.msg import TwistStamped
        from lifecycle_msgs.srv import GetState
        from nav2_msgs.action import NavigateToPose
        from nav2_msgs.msg import CollisionMonitorState
        from turtlebot3_msgs.srv import Sound
        from std_srvs.srv import Trigger,SetBool
        from std_msgs.msg import String,UInt64
        from rclpy.duration import Duration
        import queue
        self.GetState=GetState
        self.engine=engine;self.rclpy=rclpy;self.Time=Time;self.Twist=TwistStamped;self.Action=NavigateToPose
        self.context=Context();rclpy.init(context=self.context,signal_handler_options=SignalHandlerOptions.NO)
        self.node=Node('turtlerider_bridge',context=self.context)
        self.executor=SingleThreadedExecutor(context=self.context);self.executor.add_node(self.node)
        self.buffer=Buffer();self.listener=TransformListener(self.buffer,self.node,qos=QoSProfile(depth=100,reliability=ReliabilityPolicy.BEST_EFFORT))
        command_qos=QoSProfile(depth=1,reliability=ReliabilityPolicy.RELIABLE)
        self.pub=self.node.create_publisher(TwistStamped,'/cmd_vel_nav',command_qos)
        self.manual_pub=self.node.create_publisher(TwistStamped,'/turtlerider/cmd_vel_manual',command_qos)
        self.brake=self.node.create_publisher(TwistStamped,'/cmd_vel',command_qos)
        self.outputs={};self.last_output=(0.,0.);self.output_at=time.monotonic();self.rejected_outputs=0
        self.controlled_stop=ControlledStop();self.soft_stop_reason='';self.output_reason='';self.collision_states={}
        for source in ('safe','bold'):
            self.node.create_subscription(TwistStamped,'/turtlerider/cmd_vel_'+source,
                lambda m,source=source:self.filtered(source,m),command_qos)
        for source,topic in [('safe','/collision_monitor_state'),('bold','/turtlerider/manual_collision_state')]:
            self.node.create_subscription(CollisionMonitorState,topic,
                lambda m,source=source:self.collision_state(source,m),command_qos)
        self.client=ActionClient(self.node,NavigateToPose,'/navigate_to_pose')
        self.requests=queue.Queue();self.goal=None;self.cancel_requested=False;self.running=True
        self.Sound=Sound;self.sound=self.node.create_client(Sound,'/sound');self.sound_pending={}
        self.arm_services={'on':self.node.create_client(Trigger,'/turtlerider/manipulator/on'),
                           'off':self.node.create_client(SetBool,'/turtlerider/manipulator/off'),
                           'hold':self.node.create_client(Trigger,'/turtlerider/manipulator/hold')}
        self.arm_types={'on':Trigger,'off':SetBool,'hold':Trigger};self.arm_pending={};self.arm_requests=queue.Queue()
        self.arm_services['move']=self.node.create_client(SetParametersAtomically,'/turtlerider/manipulator/move')
        self.arm_types['move']=SetParametersAtomically;self.ArmParameter=Parameter
        self.ArmLease=UInt64;self.arm_lease_sequence=0;self.arm_lease_at=0.
        self.arm_lease_pub=self.node.create_publisher(UInt64,'/turtlerider/manipulator/lease',
            QoSProfile(depth=1,reliability=ReliabilityPolicy.RELIABLE,lifespan=Duration(seconds=.3)))
        self.node.create_subscription(String,'/turtlerider/manipulator/state',self.arm_state,
            QoSProfile(depth=1,reliability=ReliabilityPolicy.RELIABLE,durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.received={};self.stamps={};self.image_count=0;self.image_window=time.monotonic()
        sensor_qos=QoSProfile(depth=1,reliability=ReliabilityPolicy.BEST_EFFORT)
        self.clients={k:self.node.create_client(GetState,f'/{k}/get_state') for k in ('bt_navigator','collision_monitor','turtlerider_manual_collision_monitor')}
        self.lifecycle={};self.pending_states=set()
        self.limit_clients={name:AsyncParameterClient(self.node,'/'+name) for name in ('velocity_smoother','controller_server')}
        self.limits_pending=set();self.limits_error=''
        self.node.create_subscription(OccupancyGrid,'/map',self.map,QoSProfile(depth=1,durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.node.create_subscription(Odometry,'/odom',self.odom,sensor_qos)
        self.node.create_subscription(LaserScan,'/scan',self.scan,sensor_qos)
        # Never subscribe to raw images across Wi-Fi. Ignoring them in a callback
        # still transfers every large frame and competes with scan/TF/control.
        self.node.create_subscription(CompressedImage,'/camera/image_raw/compressed',self.compressed,sensor_qos)
        self.node.create_subscription(BatteryState,'/battery_state',self.battery,sensor_qos)
        self.node.create_subscription(ROSPath,'/plan',self.path,10)
        self.node.create_timer(.1,self.pose);self.node.create_timer(1.,self.check_lifecycle)
        self.thread=threading.Thread(target=self.spin,daemon=True);self.thread.start()

    def stamp(self,key,message):
        self.received[key]=time.monotonic();self.stamps[key]=message.header.stamp.sec+message.header.stamp.nanosec/1e9

    def arm_state(self,message):
        import json
        try:
            with self.engine.lock:
                moving=self.engine.manipulator.phase in ('requesting_move','moving_slider')
                self.engine.manipulator.update(json.loads(message.data))
                if moving and not self.engine.manipulator.busy:
                    result='팔 조절 완료' if self.engine.manipulator.phase=='on' else '팔 조절 중단 · 자세 유지'
                    self.engine.event(result);print('TurtleRider · '+result,flush=True)
        except (ValueError,TypeError,KeyError):pass

    def manipulator_request(self,generation,command):self.arm_requests.put((generation,command))

    def manipulator_move(self,generation,axis,value):self.arm_requests.put((generation,('move',axis,value)))

    def manipulator_tick(self):
        now=time.monotonic();e=self.engine
        if e.phase=='playing' and not e.closing.is_set() and now-e.drive.heartbeat<=.45 and now-self.arm_lease_at>=.2:
            self.arm_lease_at=now;self.arm_lease_sequence+=1
            message=self.ArmLease();message.data=self.arm_lease_sequence;self.arm_lease_pub.publish(message)
        for future,(generation,command,sent) in list(self.arm_pending.items()):
            if not future.done() and now-sent>2:
                self.arm_services[command].remove_pending_request(future);self.arm_pending.pop(future,None)
                with e.lock:e.manipulator.acknowledge(generation,False,'응답 지연 · 토크는 유지합니다.')
        while not self.arm_requests.empty():
            generation,command=self.arm_requests.get_nowait()
            move=command if isinstance(command,tuple) else None
            if move:command='move'
            with e.lock:
                if command!='hold' and generation!=e.manipulator.generation:continue
                if command!='hold' and (e.closing.is_set() or e.phase!='playing' or now-e.drive.heartbeat>.45):
                    e.manipulator.hold('조종 창 연결 끊김 · 자세 유지')
                    continue
            service=self.arm_services[command]
            if not service.service_is_ready():
                with e.lock:e.manipulator.acknowledge(generation,False,'로봇팔 서비스 준비 중 · 자세 유지')
                continue
            request=self.arm_types[command].Request()
            if command=='off':request.data=True # UI/API already requires explicit supported=True.
            if command=='move':request.parameters=[self.ArmParameter('move_id',value=generation).to_parameter_msg(),self.ArmParameter(move[1],value=move[2]).to_parameter_msg()]
            future=service.call_async(request);self.arm_pending[future]=(generation,command,now)
            def done(f,generation=generation,command=command):
                self.arm_pending.pop(f,None)
                try:
                    result=f.result()
                    success=result.result.successful if command=='move' else result.success
                    message=result.result.reason if command=='move' else result.message
                    with e.lock:e.manipulator.acknowledge(generation,success,message)
                except Exception as exc:
                    with e.lock:e.manipulator.acknowledge(generation,False,str(exc))
            future.add_done_callback(done)

    def map(self,m):
        if m.info.width*m.info.height>4_000_000:return
        from numpy import frombuffer,int8
        data=frombuffer(bytes(m.data),'int8') if isinstance(m.data,bytes) else m.data
        grid=Grid(__import__('numpy').asarray(data).reshape(m.info.height,m.info.width),m.info.resolution,
                  [m.info.origin.position.x,m.info.origin.position.y,2*math.atan2(m.info.origin.orientation.z,m.info.origin.orientation.w)])
        png=grid.png()
        with self.engine.lock:self.engine.set_map(grid,png)

    def odom(self,m):
        with self.engine.lock:
            self.stamp('odom',m);self.engine.actual={'linear':m.twist.twist.linear.x,'angular':m.twist.twist.angular.z}

    def scan(self,m):
        from robot_geometry import scan_clearance
        try:
            t=self.buffer.lookup_transform('base_footprint',m.header.frame_id,self.Time()).transform
            q=t.rotation
            yaw=math.atan2(2*(q.w*q.z+q.x*q.y),1-2*(q.y*q.y+q.z*q.z))
            clearance=scan_clearance(m.ranges,m.angle_min,m.angle_increment,m.range_min,m.range_max,
                                     t.translation.x,t.translation.y,yaw)
        except Exception:
            clearance={'front':0.,'back':0.,'near':0.}
        with self.engine.lock:
            self.stamp('scan',m)
            self.engine.clearance=clearance

    def frame(self,data,m):
        with self.engine.lock:
            self.engine.jpeg=data;self.stamp('camera',m);self.image_count+=1
            now=time.monotonic()
            if now-self.image_window>=1:
                self.engine.camera_fps=round(self.image_count/(now-self.image_window),1);self.image_count=0;self.image_window=now

    def compressed(self,m):
        if ('jpeg' in m.format.lower() or 'jpg' in m.format.lower()) and len(m.data)<3_000_000:
            self.frame(bytes(m.data),m)

    def battery(self,m):
        with self.engine.lock:
            self.engine.battery=round(100*m.percentage) if 0<=m.percentage<=1 else round(max(0,min(1,(m.voltage-10.5)/2.1))*100)

    def path(self,m):
        with self.engine.lock:self.engine.path=[[p.pose.position.x,p.pose.position.y] for p in m.poses[::max(1,len(m.poses)//160)]]

    def pose(self):
        try:
            t=self.buffer.lookup_transform('map','base_footprint',self.Time());q=t.transform.rotation
            with self.engine.lock:
                self.engine.pose={'x':t.transform.translation.x,'y':t.transform.translation.y,
                    'yaw':math.atan2(2*(q.w*q.z+q.x*q.y),1-2*(q.y*q.y+q.z*q.z))}
                self.received['tf']=time.monotonic();self.stamps['tf']=t.header.stamp.sec+t.header.stamp.nanosec/1e9
        except Exception:pass

    def check_lifecycle(self):
        for key,client in self.clients.items():
            if key in self.pending_states or not client.service_is_ready():continue
            self.pending_states.add(key)
            future=client.call_async(self.GetState.Request())
            def done(f,key=key):
                with self.engine.lock:
                    self.pending_states.discard(key)
                    try:self.lifecycle[key]=(f.result().current_state.id==3,time.monotonic())
                    except Exception:self.lifecycle[key]=(False,0)
            future.add_done_callback(done)

    def ages(self):
        now=time.monotonic()
        return {key:max(now-self.received.get(key,-1e9),max(0,time.time()-self.stamps.get(key,0))) for key in ('scan','odom','tf','camera')}

    def ready(self):
        return not self.limits_pending and not self.limits_error and self.active(('bt_navigator','collision_monitor'))

    def active(self,names):
        return all(self.lifecycle.get(k,(False,0))[0] and time.monotonic()-self.lifecycle[k][1]<3 for k in names)

    def manual_ready(self,profile):
        return self.active(('turtlerider_manual_collision_monitor',)) if profile=='bold' else self.ready()

    def filtered(self,source,m):
        stamp=m.header.stamp.sec+m.header.stamp.nanosec/1e9
        if not -.5<=time.time()-stamp<=.25 or stamp<getattr(self,'output_epoch',0.):self.rejected_outputs+=1;return
        with self.engine.lock:
            e=self.engine;v=m.twist.linear.x;w=m.twist.angular.z
            selected='bold' if getattr(e,'manual_profile','safe')=='bold' else 'safe'
            if getattr(e,'mode','')=='manual' and source==selected and (v*e.drive.speed<0 or w*e.drive.angular<0):
                self.rejected_outputs+=1;return
            self.outputs[source]=(m.twist.linear.x,m.twist.angular.z,time.monotonic(),
                stamp)

    def collision_state(self,source,message):
        with self.engine.lock:
            self.collision_states[source]=(int(message.action_type),message.polygon_name,time.monotonic())

    def clear_outputs(self,reset_output=True):
        self.outputs.clear();self.soft_stop_reason='';self.output_epoch=time.time()
        if reset_output:
            self.last_output=(0.,0.);self.controlled_stop.clear()

    def request_soft_stop(self,reason):
        self.soft_stop_reason=str(reason)
        self.controlled_stop.begin(self.last_output,time.monotonic())

    def publish_output(self,now):
        e=self.engine;direct=e.mode=='manual' and e.manual_profile=='bold';source='bold' if direct else 'safe'
        cv,cw,received,stamp=self.outputs.get(source,(0.,0.,-1e9,0.))
        fresh=now-received<=.25 and -.5<=time.time()-stamp<=.25 and math.isfinite(cv) and math.isfinite(cw)
        action,polygon,action_at=self.collision_states.get(source,(0,'',0.))
        if direct:cv,cw=e.drive.speed,e.drive.angular;fresh=True;action=0
        collision=not direct and action==1 and polygon!='invalid source' and (fresh or now-action_at<=.25) and (action_at>=received-.01 or (fresh and cv==cw==0))
        hard=now<e.brake_until or (not direct and (e.blocked=='가까운 장애물 · 정지' or collision or now-self.output_at>.30))
        fault=self.soft_stop_reason
        if e.mode not in ('manual','navigation'):
            if not fault:hard=True
        elif e.blocked and (not direct or e.blocked.startswith('ROS ')):fault=e.blocked
        elif now-e.drive.heartbeat>.45:fault='입력 연결 끊김'
        elif not direct and self.ages()['scan']>.15:fault='LiDAR 수신 지연'
        elif not direct and action==1 and polygon=='invalid source':fault='충돌 센서 갱신 지연'
        elif not direct and not fresh:fault='충돌 검사 결과 수신 지연'
        bv,bw,br,bs=self.outputs.get('bold',(0.,0.,-1e9,0.))
        ba,bp,bat=self.collision_states.get('bold',(0,'',0.))
        bold_fresh=now-br<=.25 and -.5<=time.time()-bs<=.25
        if not direct and fault and ba==1 and bp!='invalid source' and (bold_fresh or now-bat<=.25):
            hard=True;collision=True
        v=w=0.
        if hard:
            self.controlled_stop.clear();self.output_reason='충돌 감지 · 정지' if collision else ''
        elif fault:
            self.controlled_stop.begin(self.last_output,now)
            v,w=self.controlled_stop.step(now)
            if fresh and action in (2,3,4):
                v=math.copysign(min(abs(v),abs(cv)),v);w=math.copysign(min(abs(w),abs(cw)),w)
            if not direct and bold_fresh and ba in (2,3,4):
                v=math.copysign(min(abs(v),abs(bv)),v);w=math.copysign(min(abs(w),abs(bw)),w)
            self.output_reason=fault.replace(' · 정지','')+(' · 감속 중' if abs(v)+abs(w)>.001 else ' · 정지')
        else:
            self.controlled_stop.clear();self.output_reason=''
            v,w=cv,cw
            if e.mode=='manual':v,w=manual_output((v,w),(e.drive.speed,e.drive.angular),e.limits)
            else:
                v=max(-e.limits['backward'],min(e.limits['forward'],v))
                w=max(-e.limits['right'],min(e.limits['left'],w))
            v=smooth_increase(v,self.last_output[0],now-self.output_at,LINEAR_ACCEL)
            w=smooth_increase(w,self.last_output[1],now-self.output_at,ANGULAR_ACCEL)
        self.last_output=(v,w);self.output_at=now
        m=self.Twist();m.header.stamp=self.node.get_clock().now().to_msg();m.header.frame_id='base_footprint'
        m.twist.linear.x=float(v);m.twist.angular.z=float(w);self.brake.publish(m)

    def command(self,v,w,brake=False):
        if brake:v=w=0.
        coasting=not brake and self.controlled_stop.started is not None
        if coasting:v,w=self.controlled_stop.step(time.monotonic())
        m=self.Twist();m.header.stamp=self.node.get_clock().now().to_msg();m.header.frame_id='base_footprint'
        m.twist.linear.x=float(v);m.twist.angular.z=float(w)
        publisher=self.manual_pub if coasting or (getattr(self.engine,'manual_profile','safe')=='bold' and getattr(self.engine,'mode','')=='manual') else self.pub
        publisher.publish(m)
        if brake:
            self.clear_outputs();self.pub.publish(m);self.manual_pub.publish(m);self.brake.publish(m)

    def navigate(self,target):self.requests.put(('navigate',dict(target)))
    def cancel(self):self.requests.put(('cancel',None))

    def update_limits(self,limits):
        self.limits_error='';self.limits_pending=set(self.limit_clients)
        self.requests.put(('limits',dict(limits)))

    def apply_limits(self,limits):
        from rclpy.parameter import Parameter
        values={
            'velocity_smoother':{'max_velocity':[limits['forward'],0.,limits['left']], 'min_velocity':[-limits['backward'],0.,-limits['right']]},
            'controller_server':{'FollowPath.max_vel_x':limits['forward'], 'FollowPath.max_speed_xy':max(limits['forward'],limits['backward']), 'FollowPath.max_vel_theta':max(limits['left'],limits['right'])}}
        for name,client in self.limit_clients.items():
            if not client.services_are_ready():
                self.limits_error=name+' 속도 설정 서비스 연결 실패';self.limits_pending.discard(name);self.engine.event(self.limits_error,'error');continue
            future=client.set_parameters_atomically([Parameter(k,value=v) for k,v in values[name].items()])
            def done(f,name=name):
                try:
                    result=f.result().result
                    if not result.successful:raise RuntimeError(result.reason)
                except Exception as exc:
                    self.limits_error=name+' 속도 설정 실패: '+str(exc);self.engine.event(self.limits_error,'error')
                finally:self.limits_pending.discard(name)
            future.add_done_callback(done)

    def begin_goal(self,target):
        if not self.client.server_is_ready():self.engine.nav_result(False,'Nav2 서버가 준비되지 않았습니다.');return
        self.cancel_requested=False
        request=self.Action.Goal();request.pose.header.frame_id='map';request.pose.header.stamp=self.node.get_clock().now().to_msg()
        request.pose.pose.position.x=target['x'];request.pose.pose.position.y=target['y']
        request.pose.pose.orientation.z=math.sin(target['yaw']/2);request.pose.pose.orientation.w=math.cos(target['yaw']/2)
        def feedback(m):
            with self.engine.lock:self.engine.navigation['distance']=round(m.feedback.distance_remaining,2)
        self.client.send_goal_async(request,feedback_callback=feedback).add_done_callback(self.accepted)

    def accepted(self,future):
        try:
            self.goal=future.result()
            if not self.goal.accepted:self.goal=None;self.engine.nav_result(False,'Nav2가 목표를 거절했습니다.');return
            self.goal.get_result_async().add_done_callback(self.result)
            if self.cancel_requested:self.goal.cancel_goal_async()
        except Exception as exc:self.engine.nav_result(False,str(exc))

    def result(self,future):
        try:
            r=future.result();self.goal=None
            code=r.result.error_code
            detail=getattr(r.result,'error_msg','')
            message=f'Nav2 상태 {r.status} / 오류 {code}'
            if code==102:message+=' · 위치 변환(TF) 지연'
            if detail:message+=' · '+detail[:240]
            self.engine.nav_result(r.status==4,message,error_code=code)
        except Exception as exc:self.engine.nav_result(False,str(exc))

    def radio_tick(self):
        from radio import STOP,KEEPALIVE
        radio=getattr(self.engine,'radio',None)
        if radio is None:return
        now=time.monotonic()
        for future,(generation,value,sent) in list(self.sound_pending.items()):
            if now-sent>1.2 and not future.done():
                self.sound.remove_pending_request(future);self.sound_pending.pop(future,None)
                radio.acknowledge(generation,value,False,'부저 응답 지연 · 정지 요청')
        command=radio.next_command(now,self.sound.service_is_ready())
        if command is None:return
        generation,value=command
        # Keep sound traffic bounded. STOP can bypass an outstanding PLAY.
        if any(v==value for g,v,t in self.sound_pending.values()):
            if value!=STOP or any(v==STOP and now-t<.4 for g,v,t in self.sound_pending.values()):return
        if value==KEEPALIVE and self.sound_pending:return
        request=self.Sound.Request();request.value=value
        future=self.sound.call_async(request);self.sound_pending[future]=(generation,value,now)
        def done(result):
            self.sound_pending.pop(result,None)
            try:
                response=result.result();radio.acknowledge(generation,value,response.success,response.message)
            except Exception as exc:radio.acknowledge(generation,value,False,str(exc))
        future.add_done_callback(done)

    def spin(self):
        while self.running and self.context.ok():
            self.executor.spin_once(timeout_sec=.04)
            try:self.radio_tick()
            except Exception as exc:
                # An optional sound service must never kill driving/sensor spin.
                radio=getattr(self.engine,'radio',None)
                if radio:
                    radio.stop();radio.error='부저 통신 오류: '+str(exc);radio.ready=False
            try:self.manipulator_tick()
            except Exception as exc:
                with self.engine.lock:self.engine.manipulator.hold('로봇팔 통신 확인 · 자세 유지: '+str(exc))
            while not self.requests.empty():
                kind,value=self.requests.get_nowait()
                if kind=='navigate':self.begin_goal(value)
                elif kind=='limits':self.apply_limits(value)
                else:
                    self.cancel_requested=True
                    if self.goal:self.goal.cancel_goal_async()

    def close(self):
        if getattr(self.engine,'radio',None):self.engine.radio.stop()
        self.cancel()
        for _ in range(5):
            try:self.command(0,0,True)
            except Exception:pass
            time.sleep(.05)
        self.running=False;self.thread.join(timeout=2)
        self.executor.shutdown(timeout_sec=1);self.listener.unregister();self.node.destroy_node();self.context.try_shutdown()
