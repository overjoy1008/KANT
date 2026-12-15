"""Single control authority for a session, shared by the UI and ROS adapter."""
from collections import deque
from datetime import datetime
from pathlib import Path
import copy
import json
import math
import os
import shutil
import threading
import time
import uuid

from core import Drive, Demo, marker, save_session, HARDWARE_LIMITS, validate_limits, MANUAL_PROFILES, BOLD_SCAN_TIMEOUT, ControlledStop
from robot import SSH, Processes, interfaces
from nav_config import configure_navigation, manual_collision_config
from discovery import number_profile,robot_number
from radio import Radio
from robot_geometry import apply_remote_geometry
import firmware_install
import robot_power
from manipulator_build import ensure as prepare_arm_controller
from manipulator import Manipulator, robot_config as arm_robot_config, installed as arm_installed

ROOT=Path(__file__).resolve().parent


class Engine:
    def __init__(self,demo=False,sessions_root=None,auto_connect=False):
        self.sessions_root=Path(sessions_root) if sessions_root else ROOT/'sessions'
        self.lock=threading.RLock();self.setup_lock=threading.Lock();self.close_lock=threading.Lock();self.closing=threading.Event();self.closed=threading.Event()
        self.session_ending=threading.Event()
        self.power={'action':None,'busy':False,'status':'','error':''}
        self.kind='demo' if demo else 'robot';self.phase='lobby';self.mode='paused';self.drive=Drive()
        self.limits=dict(HARDWARE_LIMITS)
        try:self.limits=validate_limits(json.loads((ROOT/'controls.json').read_text()))
        except (OSError,ValueError,TypeError):pass
        self.drive.set_limits(self.limits)
        self.manual_profile='bold';self.drive.smooth_turns=True
        self.auto_connect=auto_connect and not demo;self.next_connect=0.;self.connection_generation=0;self.connection_attempts=0
        self.takeover_pending=None;self.cancel_hard=True;self.manual_cancel_pending=False
        self.demo_stop=ControlledStop();self.radio=Radio()
        self.manipulator=Manipulator(demo)
        self.arm_workspace=None;self.arm_preparation={'busy':False,'status':'','percent':None,'started':0.,'error':''}
        if demo:self.radio.prepare(True)
        self.retry_target=None;self.retry_attempt=0;self.retry_after=0.;self.retry_stable=None;self.goal_in_flight=False
        self.profile={'host':'tb3-52','user':'tb3-52','ip':'','domain':82}
        try:
            saved=json.loads((ROOT/'config.json').read_text());self.profile.update({k:saved[k] for k in self.profile if k in saved})
        except (OSError,ValueError):pass
        self.connection={'wifi':next((x for x in interfaces() if x['ip']),None),'ssh':False,'ping':None,'address':None,'stage':'대기'}
        self.connected=demo;self.ssh=SSH();self.processes=Processes();self.remote=[];self.bridge=None
        self.demo=None;self.pose=None;self.grid=None;self.revision=0;self.map_history={};self.png=b'';self.jpeg=b'';self.camera_fps=0.
        self.actual={'linear':0.,'angular':0.};self.battery=None;self.clearance={'front':99,'back':99,'near':99}
        self.markers=[];self.home=None;self.path=[];self.navigation={'active':False,'status':'대기','target':None,'distance':None}
        self.events=deque(maxlen=24);self.pilot=None;self.folder=None;self.started=0.;self.blocked='';self.brake_until=0.;self.cancel_resume='paused'
        self.thread=threading.Thread(target=self.loop,daemon=True);self.thread.start()

    def event(self,message,level='info'):
        with self.lock:self.events.append({'text':str(message),'level':level,'time':time.time()})

    def configure_robot(self,number):
        with self.lock:
            if self.phase not in ('lobby','error','connecting'):raise ValueError('현재 세션을 먼저 종료하세요.')
            profile=number_profile(number,self.profile)
            old_ssh=self.ssh;self.ssh=SSH();self.connection_generation+=1
            self.profile=profile;self.kind='robot';self.connected=False;self.phase='lobby';self.auto_connect=True;self.next_connect=0.
            self.power={'action':None,'busy':False,'status':'','error':''}
            self.radio.prepare(False)
            self.manipulator.prepare(False,False)
            self.arm_workspace=None;self.arm_preparation={'busy':False,'status':'','percent':None,'started':0.,'error':''}
            self.connection.update(ssh=False,ping=None,address=None,discovery=None,stage='번호로 로봇 찾기')
            (ROOT/'config.json').write_text(json.dumps(profile,ensure_ascii=False,indent=2))
        old_ssh.close()

    def connect(self,data,automatic=False):
        with self.lock:
            if self.phase not in ('lobby','error'):raise ValueError('현재 연결 또는 세션을 먼저 종료하세요.')
            if self.connected and self.kind=='robot':return
            if 'number' in data:data=number_profile(data['number'],self.profile)
            domain=int(data.get('domain',82))
            if not 0<=domain<=232:raise ValueError('ROS 도메인은 0~232 범위입니다.')
            self.profile={k:str(data.get(k,self.profile[k])).strip() for k in ('host','user','ip')};self.profile['domain']=domain
            self.kind='robot';self.phase='connecting';self.connected=False;self.auto_connect=True
            self.next_connect=time.monotonic()+5.
            self.connection_generation+=1;generation=self.connection_generation
            self.connection_attempts+=1;old_ssh=self.ssh;ssh=SSH();self.ssh=ssh;profile=dict(self.profile)
        def worker():
            try:
                old_ssh.close()
                def stage(key,value):
                    with self.lock:
                        if generation!=self.connection_generation:return
                        self.connection[key]=value;self.connection['stage']={'wifi':'Wi-Fi 확인','discovery':'find_robot.sh · '+profile['host']+' 검색 중','address':'IP 확인','ping':'ping 확인','ssh':'SSH 인증','verified':'연결 완료'}[key]
                ssh.connect(profile['host'],profile['user'],profile['ip'],stage,refresh=automatic)
                arm_present=arm_robot_config(profile['host']) is not None
                with self.lock:
                    if self.closing.is_set() or generation!=self.connection_generation:ssh.close();return
                    self.connected=True;self.phase='lobby';self.connection['ssh']=True;self.profile['ip']=ssh.ip
                    self.arm_workspace=None
                    self.arm_preparation={'busy':arm_present,'status':'팔 제어기 확인 중','percent':None,'started':time.monotonic(),'error':''}
                    self.manipulator.prepare(arm_present,False)
                    self.power.update(status='SSH 재연결 완료' if self.power['action']=='reboot' else '',error='')
                    (ROOT/'config.json').write_text(json.dumps(self.profile,ensure_ascii=False,indent=2))
                arm_ready=arm_installed(ssh) if arm_present else False
                supported=False if arm_present else firmware_install.installed(ssh)
                with self.lock:
                    if generation!=self.connection_generation or self.closing.is_set():return
                    self.radio.prepare(supported);self.manipulator.prepare(arm_present,arm_ready)
                if arm_present:
                    try:
                        if not arm_ready:raise ValueError('로봇팔 펌웨어 준비 상태를 먼저 확인하세요.')
                        def progress(message,percent):
                            with self.lock:
                                if generation==self.connection_generation and not self.closing.is_set():
                                    self.arm_preparation.update(status=message,percent=percent)
                        workspace=prepare_arm_controller(ssh,progress)
                        with self.lock:
                            if generation==self.connection_generation and not self.closing.is_set():
                                self.arm_workspace=workspace;self.arm_preparation.update(busy=False,error='')
                    except Exception as exc:
                        with self.lock:
                            if generation==self.connection_generation and not self.closing.is_set():
                                self.arm_preparation.update(busy=False,status='팔 제어 준비 중단',error=str(exc))
                        self.event('팔 제어 준비: '+str(exc),'error')
                self.event('52번 프로필' if self.profile['host']=='tb3-52' else self.profile['host'])
            except Exception as exc:
                ssh.close()
                with self.lock:
                    if self.closing.is_set() or generation!=self.connection_generation:return
                    self.phase='error';self.connected=False;self.connection['ssh']=False;self.connection['stage']=str(exc)
                    self.arm_workspace=None;self.arm_preparation.update(busy=False,status='',error='')
                    self.next_connect=max(self.next_connect,time.monotonic())
                self.event(str(exc),'info' if automatic else 'error')
        threading.Thread(target=worker,daemon=True).start()

    def connection_tick(self,now):
        with self.lock:
            if not (self.auto_connect and self.kind=='robot' and not self.connected and self.phase in ('lobby','error') and now>=self.next_connect):return
            profile=dict(self.profile)
        try:self.connect(profile,automatic=True)
        except ValueError as exc:
            with self.lock:
                if self.auto_connect and self.kind=='robot' and not self.connected and self.phase in ('lobby','error'):
                    self.phase='error';self.next_connect=now+5.;self.connection['stage']=str(exc)

    def disconnect(self):
        with self.lock:
            if self.phase not in ('lobby','error'):raise ValueError('진행 중인 세션은 ESC로 먼저 종료하세요.')
            self.auto_connect=False;self.connection_generation+=1
            self.ssh.close();self.connected=False;self.phase='lobby'
            self.connection.update(ssh=False,ping=None,address=None,stage='연결 해제됨')
            self.ssh=SSH()
            self.radio.prepare(False)
            self.manipulator.hold('연결 해제 · 자세 유지');self.manipulator.available=False
            self.arm_workspace=None;self.arm_preparation.update(busy=False,status='',error='')

    def select_demo(self):
        with self.lock:
            if self.phase not in ('lobby','error','connecting'):raise ValueError('진행 중인 세션에서는 모드를 바꿀 수 없습니다.')
            self.auto_connect=False;self.connection_generation+=1
            self.ssh.close();self.kind='demo';self.connected=True;self.phase='lobby';self.connection['stage']='데모 준비 완료'
            self.radio.prepare(True)
            self.manipulator=Manipulator(True)
            self.arm_workspace=None;self.arm_preparation.update(busy=False,status='',error='')

    def set_manipulator(self,client,enabled,supported=False):
        if not isinstance(enabled,bool):raise ValueError('On/Off 값은 true 또는 false여야 합니다.')
        with self.lock:
            if self.phase!='playing' or client!=self.pilot:raise ValueError('이 창에서 플레이한 뒤 로봇팔을 조작하세요.')
            if time.monotonic()-self.drive.heartbeat>.45:raise ValueError('조종 창 연결을 먼저 확인하세요.')
            if self.kind!='demo' and not self.bridge:raise ValueError('로봇 제어 연결이 없습니다.')
            command=self.manipulator.request(enabled,supported)
            self.stop('Manipulator '+('On' if enabled else 'Off')+' · 정지',True)
            if self.kind!='demo':
                if not self.bridge:raise ValueError('로봇 제어 연결이 없습니다.')
                self.bridge.manipulator_request(command[0],command[1])

    def hold_manipulator(self,reason='자세 유지'):
        with self.lock:
            self.manipulator.hold(reason)
            if self.bridge and hasattr(self.bridge,'manipulator_request'):self.bridge.manipulator_request(self.manipulator.generation,'hold')

    def move_manipulator(self,client,axis,value):
        with self.lock:
            if self.phase!='playing' or client!=self.pilot:raise ValueError('이 창에서 플레이한 뒤 팔을 조절하세요.')
            if time.monotonic()-self.drive.heartbeat>.45:raise ValueError('조종 창 연결을 먼저 확인하세요.')
            if self.navigation['active'] or self.mode in ('navigation','canceling','waiting_tf') or self.drive.keys or abs(self.drive.speed)>.005 or abs(self.drive.angular)>.03 or abs(self.actual['linear'])>.005 or abs(self.actual['angular'])>.03:
                raise ValueError('주행을 멈춘 뒤 팔 슬라이더를 조절하세요.')
            if self.kind!='demo' and not self.bridge:raise ValueError('로봇 제어 연결이 없습니다.')
            generation=self.manipulator.request_move(axis,value)
            self.stop('Manipulator 슬라이더 이동 · 정지',True)
            if self.kind!='demo':self.bridge.manipulator_move(generation,axis,float(value))
            message=('집게 열림' if axis=='gripper' else '팔 좌우 회전')+' 목표 '+str(value)+('%' if axis=='gripper' else '°')
            self.event(message);print('TurtleRider · '+message,flush=True)
            return generation

    def radio_play(self,client):
        with self.lock:
            if self.phase!='playing' or client!=self.pilot:raise ValueError('이 창에서 플레이한 뒤 라디오를 재생하세요.')
            if self.kind=='demo':self.radio.ready=True
            self.radio.play()

    def radio_stop(self):self.radio.stop()

    def install_radio(self,confirmed=False):
        if confirmed is not True:raise ValueError('설치 창에서 보드 재시작을 확인하고 설치 버튼을 누르세요.')
        if self.manipulator.present and self.kind=='robot':raise ValueError('팔 전용 펌웨어에는 Waffle 부저 펌웨어를 덮어쓸 수 없습니다.')
        firmware_install.bundle()
        with self.lock:
            if self.kind!='robot' or not self.connected or self.phase not in ('lobby','playing','error'):raise ValueError('로봇 연결을 먼저 확인하세요.')
            if self.phase=='playing' and (self.mode!='paused' or self.navigation['active']):raise ValueError('R로 정지하고 메뉴를 연 뒤 설치하세요.')
            self.stop('부저 기능 설치 · 정지',True);self.radio.stop();self.commit()
            self.phase='installing';self.radio.installing=True;self.radio.status='설치 중'
        def worker():
            with self.setup_lock:
                try:
                    self.cleanup_resources();firmware_install.install(self.ssh,self.profile['host'],self.event)
                    with self.lock:
                        self.discard_draft()
                        self.radio.prepare(True);self.radio.installing=False;self.phase='lobby';self.mode='paused'
                        self.pilot=None;self.folder=None;self.started=0.
                except Exception as exc:
                    with self.lock:
                        self.radio.installing=False;self.radio.error=str(exc);self.radio.status='설치 실패';self.phase='error'
                    self.event(str(exc),'error')
        threading.Thread(target=worker,daemon=True).start()

    def start(self,client):
        with self.lock:
            if not self.connected or self.phase not in ('lobby','error'):raise ValueError('연결 확인 후 플레이를 눌러 주세요.')
            if self.kind=='robot' and self.manipulator.present and (self.arm_preparation['busy'] or not self.arm_workspace):
                raise ValueError(self.arm_preparation['error'] or '초기 화면에서 팔 제어기 준비를 마친 뒤 플레이를 눌러 주세요.')
            self.pilot=client;self.phase='starting';self.mode='paused';self.drive=Drive();self.grid=None;self.png=b'';self.jpeg=b''
            self.drive.set_limits(self.limits);self.drive.smooth_turns=self.manual_profile=='bold';self.retry_target=None;self.retry_attempt=0;self.goal_in_flight=False
            self.takeover_pending=None
            self.manual_cancel_pending=False
            self.pose=None;self.markers=[];self.home=None;self.path=[];self.revision=0;self.map_history={};self.navigation={'active':False,'status':'대기','target':None,'distance':None}
            self.started=time.time();sid=datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]
            self.folder=self.sessions_root/'.active'/sid;self.folder.mkdir(parents=True)
        def worker():
            with self.setup_lock:
                if self.closing.is_set() or self.session_ending.is_set():return
                try:
                    if self.kind=='demo':
                        with self.lock:
                            self.demo=Demo();self.pose=dict(self.demo.pose);self.capture_home();self.phase='playing';self.mode='manual'
                            self.manipulator=Manipulator(True)
                        self.event('데모 시작 · 실제 로봇과 연결되지 않습니다.')
                    else:self.start_robot()
                except Exception as exc:
                    if not self.session_ending.is_set():self.event(str(exc),'error')
                    self.cleanup_resources()
                    with self.lock:
                        if not self.closing.is_set() and not self.session_ending.is_set():self.phase='error';self.mode='paused'
        threading.Thread(target=worker,daemon=True).start()

    def wait_for(self,predicate,seconds,message):
        until=time.monotonic()+seconds
        while time.monotonic()<until:
            if self.closing.is_set() or self.session_ending.is_set():raise RuntimeError('시작을 취소했습니다.')
            if predicate():return
            time.sleep(.2)
        raise RuntimeError(message)

    def start_robot(self):
        import yaml
        from ament_index_python.packages import get_package_share_directory
        from robot import ROSBridge
        arm_launch=None
        if self.manipulator.present:
            from manipulator import prepare_remote
            self.event('준비된 팔 제어기 연결 중')
            arm_launch=prepare_remote(self.ssh,self.profile['host'],self.profile['domain'],self.folder,self.arm_workspace)
        os.environ.update(ROS_DOMAIN_ID=str(self.profile['domain']),RMW_IMPLEMENTATION='rmw_fastrtps_cpp',
                          TURTLEBOT3_MODEL='waffle_pi',ROS_STATIC_PEERS=self.ssh.ip)
        env=os.environ.copy();self.bridge=ROSBridge(self)
        time.sleep(1.2)
        names=set(self.bridge.node.get_node_names())
        conflicts=names & {'cartographer_node','amcl','map_server','controller_server','planner_server','turtlerider_manual_collision_monitor'}
        if conflicts:raise RuntimeError('새 지도를 위해 기존 맵핑·Nav2 실행을 먼저 종료하세요: '+', '.join(sorted(conflicts)))
        publishers={p.node_name for topic in ('/cmd_vel','/cmd_vel_nav') for p in self.bridge.node.get_publishers_info_by_topic(topic)}-{'turtlerider_bridge'}
        if publishers:raise RuntimeError('기존 조종 노드를 먼저 종료하세요: '+', '.join(sorted(publishers)))
        common='source /opt/ros/jazzy/setup.bash; source ~/turtlebot3_ws/install/setup.bash; '
        common+=f'export ROS_DOMAIN_ID={self.profile["domain"]} RMW_IMPLEMENTATION=rmw_fastrtps_cpp TURTLEBOT3_MODEL=waffle_pi LDS_MODEL=LDS-03; '
        calibration=apply_remote_geometry(self.ssh,self.profile['host'])
        if calibration and self.bridge.node.count_publishers('/odom'):
            try:
                transform=self.bridge.buffer.lookup_transform('base_link','base_scan',self.bridge.Time())
                current_x=transform.transform.translation.x
            except Exception:
                raise RuntimeError('LiDAR 설치 위치의 TF를 확인할 수 없습니다. 기존 bringup 상태를 확인하세요.')
            if abs(current_x-calibration['lidar_x_m'])>.001:
                raise RuntimeError('LiDAR 위치를 보정했습니다. 기존 bringup을 종료한 뒤 다시 시작하세요.')
        if self.manipulator.present:
            if arm_launch:
                self.event('팔·바퀴 제어기 준비 중 · 토크 자동 해제 없음')
                self.remote.append(self.ssh.start_remote(common+arm_launch,'bringup',self.folder.name))
            self.wait_for(lambda:self.manipulator.available,60,'로봇팔 제어기 준비를 확인하세요. 보드는 자동 재시작하지 않습니다.')
        elif not self.bridge.node.count_publishers('/odom'):
            self.event('로봇 bringup 실행 중')
            self.remote.append(self.ssh.start_remote(common+'exec ros2 launch turtlebot3_bringup robot.launch.py','bringup',self.folder.name))
        self.event('새 Cartographer 지도 시작')
        carto=Path(get_package_share_directory('turtlebot3_cartographer'))
        self.processes.start(['ros2','run','cartographer_ros','cartographer_node',
            '-configuration_directory',str(carto/'config'),'-configuration_basename','turtlebot3_lds_2d.lua',
            '--ros-args','-p','use_sim_time:=false','-p','qos_overrides./tf.subscription.reliability:=best_effort',
            '-p','qos_overrides./tf.subscription.depth:=20'],env,self.folder/'mapping.log')
        self.processes.start(['ros2','run','cartographer_ros','cartographer_occupancy_grid_node',
            '--ros-args','-p','use_sim_time:=false','-p','resolution:=0.05','-p','publish_period_sec:=1.0'],env,self.folder/'occupancy.log')
        self.wait_for(lambda:self.grid is not None and self.pose is not None,50,'지도/TF가 수신되지 않습니다. sessions 폴더의 mapping.log와 로봇 전원을 확인하세요.')
        config=Path(get_package_share_directory('turtlebot3_navigation2'))/'param/waffle_pi.yaml'
        data=configure_navigation(yaml.safe_load(config.read_text()))
        data['planner_server']['ros__parameters']['GridBased']['allow_unknown']=False
        follow=data['controller_server']['ros__parameters']['FollowPath']
        follow.update(max_vel_x=self.limits['forward'],max_speed_xy=max(self.limits['forward'],self.limits['backward']),max_vel_theta=max(self.limits['left'],self.limits['right']))
        smooth=data['velocity_smoother']['ros__parameters'];smooth.update(max_velocity=[self.limits['forward'],0.,self.limits['left']],min_velocity=[-self.limits['backward'],0.,-self.limits['right']])
        data['behavior_server']['ros__parameters'].update(max_rotational_vel=max(self.limits['left'],self.limits['right']),min_rotational_vel=min(.12,self.limits['left'],self.limits['right']))
        params=self.folder/'nav2.yaml';params.write_text(yaml.safe_dump(data,sort_keys=False))
        manual_params=self.folder/'manual_collision.yaml';manual_params.write_text(yaml.safe_dump(manual_collision_config(),sort_keys=False))
        self.processes.start(['ros2','launch',str(ROOT/'manual.launch.py'),'params_file:='+str(manual_params)],env,self.folder/'manual_collision.log')
        self.event('지도 작성을 유지하며 Nav2 준비 중')
        self.processes.start(['ros2','launch','nav2_bringup','bringup_launch.py','use_localization:=False','use_composition:=False',
                              'map:='+str(self.folder/'map.yaml'),'params_file:='+str(params)],env,self.folder/'navigation.log')
        if self.manual_profile!='bold':
            self.wait_for(lambda:self.bridge.ready(),50,'충돌 감시/조종이 준비되지 않았습니다. 실행 로그를 확인하세요.')
            self.wait_for(lambda:not self.health_issue(),25,'LiDAR·속도·위치 데이터가 준비되지 않았습니다. 로봇 연결을 확인하세요.')
        with self.lock:
            if self.closing.is_set() or self.session_ending.is_set():raise RuntimeError('시작을 취소했습니다.')
            self.capture_home();self.phase='playing';self.mode='manual'
        self.event('준비 완료 · W/S로 가속하고 M으로 위치를 저장하세요.')
        # Driving and SLAM are ready before optional camera startup. A camera
        # failure must not tear down the control stack or prevent manual driving.
        try:
            if not self.closing.is_set() and not (self.bridge.node.count_publishers('/camera/image_raw') or self.bridge.node.count_publishers('/camera/image_raw/compressed')):
                camera=common+'if [ -f ~/tb3_camera_ws/install/local_setup.bash ]; then source ~/tb3_camera_ws/install/local_setup.bash; fi; exec ros2 launch turtlebot3_bringup camera.launch.py'
                self.remote.append(self.ssh.start_remote(camera,'camera',self.folder.name))
        except Exception as exc:self.event('카메라 시작 실패 · 조종은 계속 가능합니다: '+str(exc),'error')

    def capture_home(self):
        if self.home is None and self.pose is not None:
            self.home=dict(self.pose);self.markers=[marker('HOME',self.home,True)]

    def set_map(self,grid,png=None):
        self.grid=grid;self.revision+=1;self.png=png if png is not None else grid.png()
        self.map_history[self.revision]=self.png
        for version in list(self.map_history)[:-8]:del self.map_history[version]

    def health_issue(self,manual=False):
        if self.manipulator.busy:return '로봇팔 전환 중 · 정지'
        if self.kind=='demo':return ''
        if not self.bridge:return 'ROS 연결 준비 중'
        if not self.bridge.thread.is_alive():return 'ROS 데이터 처리 중단 · 정지'
        bold=manual and self.manual_profile=='bold'
        if bold:return ''
        if getattr(self.bridge,'limits_error',''):return self.bridge.limits_error
        if not self.bridge.ready():return 'Nav2 / 충돌 감시 준비 중'
        ages=self.bridge.ages()
        checks=[('scan',.75,'LiDAR'),('odom',.75,'속도'),('tf',.75,'위치 TF')]
        for key,limit,label in checks:
            if ages[key]>limit:return label+' 수신 지연 · 정지'
        return ''

    def input(self,client,keys,sequence,sent_at=None):
        with self.lock:
            if client!=self.pilot:raise ValueError('이 창에서 플레이를 시작하세요.')
            if sent_at is not None and (not math.isfinite(float(sent_at)) or not -.5<=time.time()-float(sent_at)<=.35):return
            if set(keys)&{'w','a','s','d'} and self.mode in ('navigation','waiting_tf') and int(sequence)>self.drive.sequence:
                self.take_over(client,keys,sequence,sent_at);return
            if self.takeover_pending is not None and int(sequence)>self.drive.sequence:
                self.takeover_pending.update(keys=list(set(keys)&{'w','a','s','d'}),sequence=int(sequence),received=time.monotonic())
            accepted=self.drive.input(keys if self.mode=='manual' else [],int(sequence),time.monotonic())
            if accepted and self.mode=='manual' and self.drive.keys:self.brake_until=0.

    def stop(self,reason='일시정지',pause=True,hard=True):
        with self.lock:
            if reason.startswith('R') or reason=='화면 닫힘':self.radio.stop()
            if reason.startswith(('R','ESC')) or reason=='화면 닫힘' or '연결 끊김' in reason or (self.manipulator.busy and not reason.startswith('Manipulator')):
                self.hold_manipulator('자세 유지 · '+reason)
            self.takeover_pending=None;self.cancel_hard=hard
            self.retry_target=None;self.retry_stable=None
            self.drive.stop();self.brake_until=time.monotonic()+.7 if hard else 0.
            if hard:self.demo_stop.clear()
            elif self.kind=='demo':self.demo_stop.begin((self.actual['linear'],self.actual['angular']),time.monotonic())
            if self.bridge:
                try:
                    if hard:self.bridge.command(0,0,True)
                    else:self.bridge.request_soft_stop(reason)
                except Exception:pass
            self.cancel_resume='paused' if pause else 'manual'
            if self.navigation['active'] and (self.goal_in_flight or self.kind=='demo'):
                self.mode='canceling'
                if self.kind=='demo':
                    self.demo.target=None;self.demo.path=[];self.nav_result(False,'취소됨')
                elif self.bridge:self.bridge.cancel()
            else:
                self.mode=self.cancel_resume
                if self.navigation['active']:self.navigation.update(active=False,status='취소됨')
            self.event(reason)

    def take_over(self,client,keys,sequence,sent_at=None):
        with self.lock:
            if self.phase!='playing' or client!=self.pilot:raise ValueError('이 창에서 플레이를 시작하세요.')
            if sent_at is not None and not -.5<=time.time()-float(sent_at)<=.35:return
            if int(sequence)<=self.drive.sequence:return
            self.takeover_pending={'keys':list(set(keys)&{'w','a','s','d'}),'sequence':int(sequence),'received':time.monotonic()}
            self.retry_target=None;self.retry_stable=None;self.cancel_hard=False;self.cancel_resume='manual';self.brake_until=0.
            self.drive.input([],int(sequence),time.monotonic())
            if self.navigation['active'] and self.goal_in_flight:
                self.mode='canceling'
                if self.bridge:self.bridge.request_soft_stop('수동 운전 전환');self.bridge.cancel()
                if self.kind=='demo':self.demo.target=None;self.demo.path=[];self.nav_result(False,'수동 전환')
                elif self.manual_profile=='bold':
                    self.manual_cancel_pending=True;self.finish_takeover()
            else:self.finish_takeover()

    def finish_takeover(self):
        pending=self.takeover_pending;self.takeover_pending=None
        self.navigation.update(active=False,status='수동 전환',cancel_pending=self.manual_cancel_pending);self.mode='manual';self.drive.stop();self.brake_until=0.
        if self.bridge:
            self.drive.speed,self.drive.angular=self.bridge.last_output
            self.bridge.clear_outputs(reset_output=False)
        elif self.kind=='demo':
            self.drive.speed=self.actual['linear'];self.drive.angular=self.actual['angular'];self.demo_stop.clear()
        self.drive.set_limits(self.limits)
        if pending and time.monotonic()-pending['received']<=.35:
            self.drive.sequence=pending['sequence']-1
            self.drive.input(pending['keys'],pending['sequence'],time.monotonic())
        self.event('키 입력 · 수동 운전으로 전환')

    def resume(self,client=None):
        with self.lock:
            if self.phase!='playing' or self.navigation['active']:raise ValueError('목표 취소가 완료된 뒤 다시 운전하세요.')
            issue=self.health_issue(manual=True)
            if issue:raise ValueError(issue)
            self.drive.stop();self.mode='manual';self.brake_until=0.;self.navigation['status']='대기'
            if self.bridge and hasattr(self.bridge,'clear_outputs'):
                self.drive.speed,self.drive.angular=self.bridge.last_output;self.drive.set_limits(self.limits)
                self.bridge.clear_outputs(reset_output=False)
            elif self.kind=='demo':
                self.drive.speed=self.actual['linear'];self.drive.angular=self.actual['angular'];self.demo_stop.clear()
            if client:self.pilot=client;self.drive.sequence=-1

    def add_marker(self,data):
        with self.lock:
            if self.phase!='playing' or self.pose is None:raise ValueError('위치가 준비된 뒤 마커를 저장하세요.')
            if len(self.markers)>=40:raise ValueError('마커는 세션당 40개까지 저장할 수 있습니다.')
            pose={k:data.get(k,self.pose[k]) for k in ('x','y','yaw')}
            item=marker(data.get('name',''),pose)
            if self.grid is None or not self.grid.free(item['x'],item['y']):raise ValueError('지도에서 확인된 빈 공간에 저장하세요.')
            self.markers.append(item);self.persist();return item

    def delete_marker(self,identity):
        with self.lock:
            if self.navigation['active']:raise ValueError('주행 목표를 먼저 취소하세요.')
            self.markers=[m for m in self.markers if m['id']!=identity or m['home']];self.persist()

    def navigate(self,identity):
        with self.lock:
            if self.manual_cancel_pending:raise ValueError('이전 목표 취소 확인 중입니다. 수동 조종은 계속 가능합니다.')
            if self.phase!='playing' or self.navigation['active']:raise ValueError('현재 목표를 먼저 취소하세요.')
            issue=self.health_issue()
            if issue:raise ValueError(issue)
            target=next((m for m in self.markers if m['id']==identity),None)
            if not target:raise ValueError('마커를 찾지 못했습니다.')
            if self.grid is None or not self.grid.free(target['x'],target['y']):raise ValueError('확인된 빈 공간으로 이동할 수 있습니다.')
            self.retry_attempt=0;self.retry_target=None
            self.begin_navigation(target)
            self.event(target['name']+' 방향으로 자율주행')

    def begin_navigation(self,target):
        if self.kind=='demo':self.demo.plan(target)
        self.drive.stop();self.mode='navigation';self.navigation={'active':True,'status':'이동 중','target':target['id'],'distance':None}
        self.goal_in_flight=True
        if self.bridge:self.bridge.clear_outputs(reset_output=False);self.bridge.navigate(target)

    def wait_for_tf(self,message):
        self.retry_target=self.navigation['target'];self.retry_stable=None
        self.retry_after=time.monotonic()+min(10.,2.*2**min(self.retry_attempt,3))
        self.mode='waiting_tf';self.navigation.update(active=True,status='TF 대기',retries=self.retry_attempt)
        self.drive.stop();self.path=[]
        if self.bridge:
            self.bridge.request_soft_stop(message)
            if self.goal_in_flight:self.bridge.cancel()
        self.event(message+' · 정지 후 자동 재시도 대기')

    def recovery_tick(self,now):
        if self.mode!='waiting_tf':return
        if now-self.drive.heartbeat>.45:
            self.stop('조종 화면 연결 끊김',True,hard=False);return
        if self.blocked or self.goal_in_flight:
            self.retry_stable=None;return
        if self.retry_stable is None:self.retry_stable=now
        if now<self.retry_after or now-self.retry_stable<1.5:return
        target=next((m for m in self.markers if m['id']==self.retry_target),None)
        if target is None or self.grid is None or not self.grid.free(target['x'],target['y']):
            self.stop('목표 위치를 지도에서 다시 확인하세요.',True);return
        self.retry_attempt+=1;self.retry_target=None;self.retry_stable=None
        self.begin_navigation(target);self.event('TF 안정 확인 · 같은 목표 자동 재시도 '+str(self.retry_attempt))

    def nav_result(self,success,message,error_code=0):
        with self.lock:
            if self.manual_cancel_pending:
                self.manual_cancel_pending=False;self.goal_in_flight=False;self.navigation['cancel_pending']=False
                return
            if self.mode not in ('navigation','waiting_tf','canceling') and self.takeover_pending is None:return
            self.goal_in_flight=False
            canceled=self.mode=='canceling'
            if self.takeover_pending is not None:self.finish_takeover();return
            if not canceled and not success and self.mode=='waiting_tf' and self.retry_target:return
            if not canceled and not success and error_code==102 and not self.closing.is_set():
                self.wait_for_tf(message);return
            self.retry_target=None;self.retry_stable=None
            self.navigation.update(active=False,status='도착' if success else '취소됨' if canceled else '중단됨')
            self.mode=self.cancel_resume if canceled else 'paused';self.drive.stop();self.path=[];self.brake_until=time.monotonic()+.6 if not canceled or self.cancel_hard else 0.
            self.event('마커 도착 완료' if success else message,'info' if success or canceled else 'error')

    def set_limits(self,data):
        limits=validate_limits(data)
        with self.lock:
            self.stop('속도 설정 변경',True);self.drive.set_limits(limits);self.limits=limits
            if self.bridge:self.bridge.update_limits(limits)
            (ROOT/'controls.json').write_text(json.dumps(limits,indent=2))

    def set_manual_profile(self,profile,client=None):
        if profile not in MANUAL_PROFILES:raise ValueError('안전 또는 과감 모드를 선택하세요.')
        with self.lock:
            if self.navigation['active'] and client!=self.pilot:raise ValueError('이 창에서 플레이를 시작하세요.')
            self.manual_profile=profile;self.drive.smooth_turns=True
            if self.navigation['active']:
                self.take_over(client,[],self.drive.sequence+1)

    def persist(self):
        if self.folder:save_session(self.folder,self.grid,self.markers,self.home,self.kind)

    def commit(self):
        """Keep an explicit snapshot separate from automatic session drafts."""
        with self.lock:
            if not self.folder:return
            self.persist()
            destination=self.sessions_root/self.folder.name
            if destination!=self.folder:shutil.copytree(self.folder,destination,dirs_exist_ok=True)

    def discard_draft(self):
        if self.folder and self.folder.parent==self.sessions_root/'.active':
            shutil.rmtree(self.folder)

    def loop(self):
        previous=time.monotonic();last_saved=0
        while not self.closing.is_set():
            now=time.monotonic();dt=min(.1,now-previous);previous=now
            self.connection_tick(now)
            with self.lock:
                if self.phase=='playing':
                    lease_alive=now-self.drive.heartbeat<=.45
                    if self.kind=='demo':self.manipulator.demo_tick(now,lease_alive)
                    elif not lease_alive and self.manipulator.phase not in ('off','holding','unavailable','upgrade_required','waiting'):
                        self.hold_manipulator('조종 화면 연결 끊김 · 자세 유지')
                    self.blocked=self.health_issue(manual=self.mode in ('manual','paused') and not self.navigation['active'])
                    if self.mode=='navigation':
                        if now-self.drive.heartbeat>.45:self.stop('조종 화면 연결 끊김',True,hard=False)
                        elif self.blocked:self.wait_for_tf(self.blocked)
                    self.recovery_tick(now)
                    v=w=0.
                    if self.mode=='manual':
                        if self.bridge and self.bridge.controlled_stop.started is not None and not self.blocked and not self.bridge.soft_stop_reason and now-self.drive.heartbeat<=.45:
                            self.drive.speed,self.drive.angular=self.bridge.last_output
                        v,w=self.drive.step(dt,now)
                        if self.blocked:self.drive.stop();v=w=0.
                        if self.manual_profile=='safe' and ((v>0 and self.clearance['front']<.28) or (v<0 and self.clearance['back']<.28) or (w and self.clearance['near']<.20)):
                            self.drive.stop();v=w=0.;self.blocked='가까운 장애물 · 정지'
                    if self.kind=='demo':
                        if self.mode not in ('manual','navigation') and self.demo_stop.started is not None:v,w=self.demo_stop.step(now)
                        if self.mode=='navigation' and self.demo.target:
                            v,w,done=self.demo.navigation();v=max(-self.limits['backward'],min(self.limits['forward'],v));w=max(-self.limits['right'],min(self.limits['left'],w));self.navigation['distance']=round(self.demo.distance,2)
                            if done:self.nav_result(True,'도착')
                        radio_command=self.radio.next_command(now,True)
                        if radio_command:self.radio.acknowledge(*radio_command,True)
                        v,w=self.demo.move(v,w,dt);self.pose=dict(self.demo.pose);self.actual={'linear':v,'angular':w}
                        self.demo.scan(now)
                        if self.revision!=self.demo.revision:self.set_map(self.demo.grid)
                        self.path=[list(p) for p in self.demo.path]
                    elif self.bridge:
                        if self.mode!='navigation':self.bridge.command(v,w,brake=now<self.brake_until)
                        self.bridge.publish_output(now)
                    if now-last_saved>12:
                        try:self.persist()
                        except OSError as exc:self.event('저장 오류: '+str(exc),'error');self.stop('저장 오류 · 정지',True)
                        last_saved=now
            self.closing.wait(.05)

    def snapshot(self):
        with self.lock:
            ages=self.bridge.ages() if self.bridge else ({k:0 for k in ('scan','camera','odom','tf')} if self.demo else {})
            return copy.deepcopy({'kind':self.kind,'phase':self.phase,'mode':self.mode,'connected':self.connected,'profile':self.profile,
                'robot_number':robot_number(self.profile['host']),
                'connection':self.connection,'pose':self.pose,'actual':self.actual,'command':{'linear':self.drive.speed,'angular':self.drive.angular},
                'battery':self.battery,'camera_fps':self.camera_fps if self.kind=='robot' else 20,'ages':ages,'blocked':self.blocked,
                'map':self.grid.meta(self.revision) if self.grid else None,'markers':self.markers,'home':self.home,'path':self.path,
                'navigation':self.navigation,'events':list(self.events)[-6:],'elapsed':int(time.time()-self.started) if self.started else 0,
                'limits':self.limits,'hardware_limits':HARDWARE_LIMITS,
                'manual_profile':self.manual_profile,
                'radio':self.radio.snapshot(),
                'manipulator':self.manipulator.snapshot(),
                'power':self.power,
                'arm_preparation':dict(self.arm_preparation,elapsed=int(time.monotonic()-self.arm_preparation['started']) if self.arm_preparation['busy'] else 0),
                'auto_connect':self.auto_connect,'retry_in':max(0,math.ceil(self.next_connect-time.monotonic())),
                'output':dict(zip(('linear','angular'),self.bridge.last_output)) if self.bridge else dict(self.actual),
                'output_reason':getattr(self.bridge,'output_reason','') if self.bridge else '',
                'session':self.folder.name if self.folder else None,'world':self.demo.obstacles if self.demo else None})

    def cleanup_resources(self,save_logs=True):
        self.radio.stop()
        self.hold_manipulator('프로그램 종료 · 자세 유지')
        if self.bridge:
            try:self.bridge.cancel();self.bridge.command(0,0,True)
            except Exception:pass
        self.processes.stop()
        if self.bridge:
            try:self.bridge.close()
            except Exception:pass
            self.bridge=None
        for p in reversed(self.remote):
            if save_logs and self.folder:
                try:
                    import shlex
                    log=self.ssh.execute('tail -n 100 '+shlex.quote(p['log']),3)
                    (self.folder/(p['tag']+'-robot.log')).write_text(log.stdout)
                except Exception:pass
            self.ssh.stop_remote(p)
        self.remote=[]

    def end_session(self,save=True):
        """Stop this drive session while keeping the app and SSH connection open."""
        if not isinstance(save,bool):raise ValueError('저장 여부는 true 또는 false여야 합니다.')
        with self.lock:
            if self.closing.is_set() or self.session_ending.is_set():return
            if self.phase not in ('starting','playing','error'):raise ValueError('종료할 주행 세션이 없습니다.')
            self.session_ending.set();self.phase='returning'
            self.stop('저장 후 초기 화면으로' if save else '저장 없이 초기 화면으로',True)
        def worker():
            try:
                with self.setup_lock:
                    self.cleanup_resources(save_logs=save)
                    with self.lock:
                        if save:self.commit()
                        self.discard_draft()
                        self.folder=None;self.pilot=None;self.started=0.;self.demo=None
                        self.pose=None;self.grid=None;self.png=b'';self.jpeg=b'';self.camera_fps=0.
                        self.map_history={};self.revision=0;self.markers=[];self.home=None;self.path=[]
                        self.actual={'linear':0.,'angular':0.};self.blocked='';self.brake_until=0.
                        self.navigation={'active':False,'status':'대기','target':None,'distance':None}
                        self.retry_target=None;self.retry_attempt=0;self.goal_in_flight=False
                        self.takeover_pending=None;self.manual_cancel_pending=False;self.demo_stop.clear()
                        self.manipulator.available=False;self.mode='paused'
                        self.session_ending.clear()
                        if not self.closing.is_set():self.phase='lobby'
                    self.event('초기 화면으로 돌아왔습니다. · '+('저장 완료' if save else '이번 세션 저장 안 함'))
            except Exception as exc:
                with self.lock:
                    self.session_ending.clear()
                    if not self.closing.is_set():self.phase='error'
                self.event('세션 정리 오류 · 임시 저장본 유지: '+str(exc),'error')
        threading.Thread(target=worker,daemon=True).start()

    def request_power(self,action,confirmed=False,supported=False):
        if action=='poweroff':action='shutdown'
        if action not in ('reboot','shutdown'):raise ValueError('Reboot 또는 Shutdown을 선택하세요.')
        if confirmed is not True:raise ValueError('로봇 전원 창에서 실행을 확인하세요.')
        with self.lock:
            if self.kind!='robot' or not self.connected or self.connection.get('ssh') is not True:
                raise ValueError('로봇 SSH 연결을 먼저 확인하세요.')
            if self.phase not in ('lobby','error') or self.folder or self.closing.is_set() or self.session_ending.is_set():
                raise ValueError('주행 세션을 종료하고 초기 화면에서 실행하세요.')
            arm=self.manipulator.present or arm_robot_config(self.profile['host']) is not None
            if arm and supported is not True:raise ValueError('팔 Off와 단단한 받침을 확인하세요.')
            self.power={'action':action,'busy':True,'status':'현재 로봇 IP·SSH 확인 중','error':''}
            self.phase='powering';self.auto_connect=False
            old_ssh=self.ssh;host=self.profile['host'];user=self.profile['user'];address_hint=self.connection.get('address')
        def worker():
            ssh=SSH();adopted=False
            try:
                def stage(key,value):
                    with self.lock:
                        if self.closing.is_set():return
                        if key=='address':self.power.update(status='로봇 주소 확인 중 · '+value,target_ip=value)
                        elif key=='discovery':self.power['status']='현재 로봇 주소 검색 중'
                # Resolve the actual peer of the live connection; cached .ip
                # and the persisted profile can both contain a previous IP.
                try:address=old_ssh.current_address()
                except Exception:
                    address=address_hint if address_hint and address_hint!=getattr(old_ssh,'ip',None) else ''
                # Power always uses a new authenticated master. If the live
                # peer is gone, an empty address forces robot discovery.
                ssh.connect(host,user,address,stage,refresh=True)
                with self.lock:
                    if self.closing.is_set():raise RuntimeError('전원 작업을 취소했습니다.')
                    self.ssh=ssh;adopted=True;self.profile['ip']=ssh.ip
                    self.connection.update(ssh=True,address=ssh.ip,verified={'host':host,'ip':ssh.ip,'user':user})
                    self.power.update(status=host+' · '+ssh.ip+' · 팔 Off 확인 중',target_ip=ssh.ip)
                    (ROOT/'config.json').write_text(json.dumps(self.profile,ensure_ascii=False,indent=2))
                old_ssh.close()
                with self.setup_lock:robot_power.request(ssh,host,action,arm)
                ssh.close()
                with self.lock:
                    self.connected=False;self.connection_generation+=1;self.ssh=SSH()
                    self.connection.update(ssh=False,ping=None,stage='재부팅 후 연결 대기' if action=='reboot' else 'Ubuntu 종료 요청됨')
                    self.auto_connect=action=='reboot';self.next_connect=time.monotonic()+12.
                    self.power.update(busy=False,status='재부팅 요청됨 · 자동 재연결 대기' if action=='reboot' else 'Ubuntu 종료 요청됨 · ACT 불이 꺼진 뒤 전원 스위치를 끄세요')
                    if not self.closing.is_set():self.phase='lobby'
                self.event(self.power['status'])
            except Exception as exc:
                if not adopted:ssh.close()
                with self.lock:
                    self.power.update(busy=False,status='전원 작업 중단',error=str(exc))
                    if not adopted:
                        self.connected=False;self.connection['ssh']=False;self.connection['stage']=str(exc)
                    if not self.closing.is_set():self.phase='lobby'
                self.event('전원 작업 중단: '+str(exc),'error')
        threading.Thread(target=worker,daemon=True).start()

    def close(self,save=True):
        with self.close_lock:
            if self.closing.is_set():return
            self.closing.set()
        self.stop('세션 저장 후 종료' if save else '저장 없이 종료',True)
        with self.lock:
            connecting=self.phase=='connecting';self.phase='closing'
        if connecting:self.ssh.close()
        try:
            with self.setup_lock:
                try:
                    self.cleanup_resources(save_logs=save)
                finally:
                    self.ssh.close()
                try:
                    with self.lock:
                        if save:self.commit()
                        self.discard_draft()
                        if save and self.folder:self.folder=self.sessions_root/self.folder.name
                except OSError as exc:self.event('종료 중 저장 오류: '+str(exc),'error')
        finally:
            self.thread.join(timeout=2);self.closed.set()
