"""Manipulator UI state. Lost links never become release commands."""
from pathlib import Path
import json
import math
import time

PROTOCOL=0x345A314A
TRANSITIONS={'engaging','moving_on','moving_off','releasing','requesting_on','requesting_off','requesting_move','moving_slider'}
ROOT=Path(__file__).resolve().parent


def robot_config(host):
    try:data=json.loads((ROOT/'manipulator_config.json').read_text())[host]
    except (OSError,ValueError,KeyError):return None
    for key in ('neutral_pose','supported_pose'):
        values=data[key]
        if len(values)!=4 or any(not math.isfinite(float(v)) or abs(v)>math.pi for v in values):raise ValueError('로봇팔 자세 설정이 올바르지 않습니다.')
    percent=data.get('supported_gripper_percent',80.)
    if isinstance(percent,bool) or not isinstance(percent,(int,float)) or not math.isfinite(percent) or not 0<=percent<=100:
        raise ValueError('Off 집게 열림 설정이 올바르지 않습니다.')
    data['supported_gripper_percent']=float(percent)
    return data


def installed(ssh):
    """Receipt only. Never opens serial or starts/restarts the controller."""
    try:
        r=ssh.execute('cat ~/turtlerider-manipulator/installed.json 2>/dev/null || true',5)
        data=json.loads(r.stdout)
        return data.get('verified') is True and data.get('protocol')==PROTOCOL
    except Exception:return False


class Manipulator:
    def __init__(self,demo=False):
        self.demo=demo;self.present=demo;self.installed=demo;self.available=demo
        self.phase='off' if demo else 'unavailable';self.progress=0;self.torque=0 if demo else None
        self.received=0.;self.error='';self.generation=0;self.pending=None;self.started=0.;self.previous_phase=self.phase
        self.lease_alive=False
        self.sliders=demo;self.rotation=0.;self.gripper=40.;self.move_id=None;self.move_axis=None;self.move_target=0.

    def prepare(self,present=False,installed=False):
        self.present=present;self.installed=installed;self.available=self.demo
        if not self.demo:self.phase='waiting' if installed else 'upgrade_required' if present else 'unavailable';self.torque=None
        self.pending=None;self.error='';self.received=0.
        self.sliders=self.demo;self.move_id=None

    @property
    def busy(self):return self.phase in TRANSITIONS

    def request(self,on,supported=False,now=None):
        if not self.available:raise ValueError('로봇팔 On/Off 준비 상태를 먼저 확인하세요.')
        if self.busy:raise ValueError('로봇팔 전환이 끝날 때까지 기다리세요.')
        if not on and supported is not True:raise ValueError('받침과 팔 주변을 확인한 뒤 Off를 누르세요.')
        if not on:self.off_rotation_start=self.rotation;self.off_gripper_start=self.gripper
        self.generation+=1;self.previous_phase=self.phase;self.pending=(self.generation,'on' if on else 'off')
        self.phase='requesting_on' if on else 'requesting_off';self.error='';self.progress=0
        self.started=time.monotonic() if now is None else now
        return self.pending

    def acknowledge(self,generation,success,message=''):
        if generation!=self.generation:return
        self.pending=None
        if not success:self.phase=self.previous_phase;self.error=message or '로봇팔 요청을 확인하지 못했습니다.'
        elif self.demo:self.phase='moving_slider' if self.phase=='requesting_move' else 'engaging' if self.phase=='requesting_on' else 'moving_off'

    def request_move(self,axis,value,now=None):
        if axis not in ('rotation','gripper'):raise ValueError('집게 또는 좌우 회전을 선택하세요.')
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):raise ValueError('슬라이더 값이 올바르지 않습니다.')
        low,high=(-90,90) if axis=='rotation' else (0,100)
        if not low<=value<=high:raise ValueError('슬라이더 범위를 벗어났습니다.')
        if self.busy:raise ValueError('팔 이동이 끝날 때까지 기다리세요.')
        snapshot=self.snapshot(now)
        if not snapshot['slider_ready']:raise ValueError('Manipulator On 완료 후 팔을 조절하세요.')
        self.generation+=1;self.previous_phase=self.phase;self.pending=(self.generation,'move')
        self.move_id=self.generation;self.move_axis=axis;self.move_target=float(value)
        self.move_start=getattr(self,axis);self.move_duration=max(1.,1.875*abs(value-self.move_start)/(math.degrees(.2) if axis=='rotation' else 20.))
        self.phase='requesting_move';self.error='';self.progress=0;self.started=time.monotonic() if now is None else now
        return self.generation

    def update(self,data,now=None):
        if not isinstance(data,dict):raise ValueError('Invalid manipulator telemetry')
        self.present=True;self.installed=data.get('protocol')==PROTOCOL
        self.available=self.installed and data.get('ready') is True and data.get('valid') is True and data.get('managed') is True
        reported=str(data.get('phase','holding'))
        previous=self.phase
        # Preserve an in-flight request until acknowledged or the hardware starts it.
        if self.pending is None or reported in TRANSITIONS or reported=='holding':self.phase=reported
        if previous in ('requesting_move','moving_slider') and reported=='on' and data.get('move_id')!=self.move_id:
            self.phase=previous
        self.sliders=data.get('sliders') is True
        for axis in ('rotation','gripper'):
            value=data.get(axis)
            if isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value):setattr(self,axis,float(value))
        self.torque=data.get('torque');self.progress=max(0,min(100,int(data.get('progress',0))))
        self.error=str(data.get('error',''));self.lease_alive=bool(data.get('lease_alive'))
        self.received=time.monotonic() if now is None else now

    def hold(self,reason='연결 끊김 · 자세 유지'):
        self.generation+=1;self.pending=None;self.error=reason
        # Unknown/lost telemetry is not evidence of torque OFF.
        if self.phase not in ('off','unavailable','upgrade_required'):self.phase='holding'
        self.lease_alive=False
        self.move_id=None

    def demo_tick(self,now,lease_alive=True):
        if not self.demo:return
        if not lease_alive:
            if self.phase!='off':self.hold()
            return
        self.available=True;self.received=now;self.lease_alive=True
        if self.pending:
            generation,_=self.pending;self.acknowledge(generation,True);self.started=now
        elapsed=now-self.started
        if self.phase=='engaging':
            self.progress=min(100,int(elapsed/4*100));self.torque=1
            if elapsed>=4:self.phase='moving_on';self.started=now;self.progress=0
        elif self.phase in ('moving_on','moving_off'):
            self.progress=min(100,int(elapsed/6*100))
            if self.phase=='moving_off':
                u=min(1.,max(0.,elapsed/6));s=u*u*u*(10+u*(-15+6*u))
                self.rotation=self.off_rotation_start*(1-s);self.gripper=self.off_gripper_start+(80-self.off_gripper_start)*s
            if elapsed>=6:
                self.phase='on' if self.phase=='moving_on' else 'releasing';self.started=now;self.progress=0
        elif self.phase=='releasing':
            self.progress=min(100,int(elapsed/4*100))
            if elapsed>=4:self.phase='off';self.torque=0;self.progress=100
        elif self.phase=='moving_slider':
            u=min(1.,max(0.,elapsed/self.move_duration));s=u*u*u*(10+u*(-15+6*u))
            setattr(self,self.move_axis,self.move_start+(self.move_target-self.move_start)*s);self.progress=int(u*100)
            if u>=1:self.phase='on'

    def snapshot(self,now=None):
        now=time.monotonic() if now is None else now
        fresh=self.demo or bool(self.received and now-self.received<1.5)
        phase=self.phase if fresh or self.phase in ('unavailable','upgrade_required','waiting') else 'holding'
        labels={'off':'Off · 토크 해제','on':'On · 자세 유지','engaging':'토크 올리는 중','moving_on':'기본 자세로 이동 중',
                'moving_off':'받침 자세로 이동 중','releasing':'토크 내리는 중','holding':'자세 유지',
                'requesting_on':'On 준비 중','requesting_off':'Off 준비 중','waiting':'로봇팔 준비 중',
                'upgrade_required':'로봇팔 기능 적용 필요','unavailable':'로봇팔 없음','error':'자세 유지 · 확인 필요',
                'requesting_move':'팔 이동 준비 중','moving_slider':'팔 이동 중'}
        return {'present':self.present,'installed':self.installed,'available':self.available and fresh,
                'phase':phase,'busy':phase in TRANSITIONS,'torque':self.torque,'progress':self.progress,
                'connected':fresh,'status':labels.get(phase,'자세 유지'),'error':self.error,
                'sliders':self.sliders,'rotation':self.rotation,'gripper':self.gripper,
                'move_id':self.move_id,
                'slider_ready':self.sliders and self.available and fresh and phase=='on' and self.torque==1,
                'release_requires_support':True,'ramp_seconds':4}


def prepare_remote(ssh,host,domain,folder,workspace=None):
    """Runtime files only. This function never installs firmware or restarts a board."""
    import shlex
    import subprocess
    import yaml
    if workspace is None:
        from manipulator_build import cached
        workspace=cached(ssh)
    config=robot_config(host)
    if config is None:raise ValueError('이 로봇의 팔 받침 자세가 설정되지 않았습니다.')
    if not installed(ssh):raise ValueError('완만한 Manipulator On/Off 펌웨어를 먼저 적용해야 합니다. 보드 재시작에는 사전 허용이 필요합니다.')
    query='''import json,subprocess,pathlib
rows=[]
for row in subprocess.check_output(['ps','-eo','pid,args'],text=True).splitlines():
 parts=row.strip().split(None,1)
 if len(parts)==2 and parts[1].startswith('/opt/ros/jazzy/lib/controller_manager/ros2_control_node'):
  env=pathlib.Path('/proc/'+parts[0]+'/environ').read_bytes().split(bytes([0]))
  fields=dict(v.decode().split('=',1) for v in env if b'=' in v)
  rows.append({'pid':int(parts[0]),'domain':fields.get('ROS_DOMAIN_ID'),'managed':fields.get('TURTLERIDER_MANAGED_ARM'),
               'rest':fields.get('TURTLERIDER_ARM_REST'),'rest_gripper':fields.get('TURTLERIDER_ARM_REST_GRIPPER')})
print(json.dumps(rows))
'''
    response=ssh.execute('python3 -c '+shlex.quote(query),7)
    if response.returncode:raise ValueError('기존 팔 제어기를 확인하지 못했습니다.')
    active=json.loads(response.stdout)
    if active:
        if len(active)!=1 or str(active[0]['domain'])!=str(domain) or active[0]['managed']!='1':
            raise ValueError('기존 팔 bringup을 먼저 종료하세요. 프로그램은 제어기나 보드를 자동 재시작하지 않습니다.')
        try:
            rest=[float(v) for v in active[0]['rest'].split(',')]
            matches=len(rest)==4 and all(abs(a-b)<1e-6 for a,b in zip(rest,config['supported_pose'])) and abs(float(active[0]['rest_gripper'])-config['supported_gripper_percent'])<1e-6
        except (ValueError,TypeError,KeyError,AttributeError):matches=False
        if not matches:raise ValueError('Off 자세 설정이 바뀌었습니다. 기존 팔 bringup을 정상 종료한 뒤 다시 플레이하세요. 보드 재시작은 필요하지 않습니다.')
        return None
    response=ssh.execute('cat ~/turtlebot3_ws/src/turtlebot3_manipulation_bringup/config/hardware_controller_manager.yaml',7)
    if response.returncode:raise ValueError('로봇의 팔 제어 설정을 읽지 못했습니다.')
    params=yaml.safe_load(response.stdout)
    params['controller_manager']['ros__parameters']['update_rate']=50
    params['arm_controller']['ros__parameters']['state_publish_rate']=50.
    local=Path(folder)/'arm_controllers.yaml';local.write_text(yaml.safe_dump(params,sort_keys=False))
    sid=Path(folder).name
    if not all(c.isalnum() or c in '-_' for c in sid):raise ValueError('Invalid session directory')
    target='turtlerider-manipulator/runtime/'+sid
    response=ssh.execute('mkdir -p ~/'+target,7)
    if response.returncode:raise ValueError('팔 실행 폴더를 준비하지 못했습니다.')
    subprocess.run(['scp','-q','-o','ControlPath='+str(ssh.socket),'-o','BatchMode=yes','-o','HostKeyAlias='+host+'.local',
                    str(ROOT/'manipulator.launch.py'),str(local),f'{ssh.user}@{ssh.ip}:~/{target}/'],check=True,timeout=15)
    neutral=shlex.quote(','.join(map(str,config['neutral_pose'])))
    rest=shlex.quote(','.join(map(str,config['supported_pose'])))
    rest_gripper=shlex.quote(str(config['supported_gripper_percent']))
    overlay='source "$HOME/'+workspace+'/install/local_setup.bash"; '
    return overlay+f'export TURTLERIDER_MANAGED_ARM=1 TURTLERIDER_ARM_NEUTRAL={neutral} TURTLERIDER_ARM_REST={rest} TURTLERIDER_ARM_REST_GRIPPER={rest_gripper}; '+\
           f'exec ros2 launch "$HOME/{target}/manipulator.launch.py" params_file:="$HOME/{target}/arm_controllers.yaml"'
