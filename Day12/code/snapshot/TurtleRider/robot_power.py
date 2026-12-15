"""Explicit lobby power requests. Never updates firmware or changes arm torque."""
from pathlib import Path
import shlex
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parent

# Runs on the verified Pi, not on the notebook. Only the final shutdown command
# is privileged; all hardware checks are read-only.
REMOTE=r'''
import json,socket,subprocess,sys,time
from pathlib import Path
host,action,arm=sys.argv[1:]
if action not in ('reboot','shutdown'):raise SystemExit('Unsupported power action')
print('+ hostname',flush=True)
print(socket.gethostname(),flush=True)
if socket.gethostname()!=host:raise SystemExit('로봇 이름 불일치 · 전원 작업 중단')
password=sys.stdin.readline().rstrip('\n')
device=Path('/dev/ttyACM0')
if arm=='1' and not device.exists():raise SystemExit('OpenCR 상태를 확인할 수 없습니다. 전원을 유지하세요.')
if device.exists():
    print('+ fuser /dev/ttyACM0 (최대 6초 대기)',flush=True)
    for attempt in range(13):
        owner=subprocess.run(['fuser',str(device)],capture_output=True,text=True)
        if owner.returncode==1:break
        if owner.returncode!=0:raise SystemExit('직렬 포트 사용 상태 확인 실패 · 전원 유지')
        if attempt==12:raise SystemExit('기존 로봇 bringup이 실행 중입니다. 먼저 종료하세요. PID: '+owner.stdout.strip())
        time.sleep(.5)
if arm=='1':
    sys.path.insert(0,'/opt/ros/jazzy/lib/python3.12/site-packages')
    from dynamixel_sdk import PacketHandler,PortHandler,COMM_SUCCESS
    print('+ OpenCR 읽기 전용 확인 (1000000 baud; 재시작 없음)',flush=True)
    port=PortHandler(str(device));packet=PacketHandler(2.0)
    if not port.openPort() or not port.setBaudRate(1000000):raise SystemExit('OpenCR 연결 실패 · 전원 유지')
    def read(address,size=1):
        method=packet.read1ByteTxRx if size==1 else packet.read4ByteTxRx
        value,result,error=method(port,200,address)
        if result!=COMM_SUCCESS or error:raise RuntimeError('OpenCR 읽기 실패 · 전원 유지')
        return value
    try:
        values={'protocol':read(400,4),'ready':read(408),'state':read(411),'torque':read(199)}
        print(json.dumps(values),flush=True)
        if values['protocol'] not in (0x325A314A,0x345A314A) or values['ready']!=1:
            raise SystemExit('팔 상태를 확인할 수 없습니다. 전원을 유지하세요.')
        if values['torque']!=0 or values['state']!=2:
            raise SystemExit('팔이 아직 Off가 아닙니다. 플레이 → Manipulator Off → 초기 화면 순서로 진행하세요.')
    finally:port.closePort()
flag='-r' if action=='reboot' else '-h'
command=['sudo']+(['-S','-p',''] if password else ['-n'])+['/usr/sbin/shutdown',flag,'now']
print('+ sudo shutdown '+flag+' now',flush=True)
result=subprocess.run(command,input=password+'\n' if password else None,capture_output=True,text=True,timeout=10)
print(result.stdout+result.stderr,flush=True)
if result.returncode:raise SystemExit('sudo 인증 또는 Ubuntu 전원 요청 실패 · 자동 재시도하지 않습니다.')
print('POWER_ACCEPTED '+action,flush=True)
'''


def request(ssh,host,action,arm):
    if action=='poweroff':action='shutdown'
    if action not in ('reboot','shutdown'):raise ValueError('지원하지 않는 전원 명령입니다.')
    if ssh.host!=host or not ssh.ip:raise ValueError('현재 로봇 SSH 주소를 먼저 확인하세요.')
    command='python3 -u -c '+shlex.quote(REMOTE)+' '+shlex.join([host,action,'1' if arm else '0'])
    with tempfile.NamedTemporaryFile(prefix='turtlerider-power-',suffix='.log',delete=False) as log:
        path=Path(log.name)
        log.write(f'TurtleRider · {host} · {ssh.ip} · {action}\n로봇 SSH에서 실행한 명령과 결과입니다.\n'.encode())
        log.flush()
    # A visible terminal is required before sending any power command.
    opened=subprocess.run(['gnome-terminal','--title=TurtleRider · 로봇 전원','--','tail','-n','+1','-f',str(path)],
                          capture_output=True,text=True,timeout=8)
    if opened.returncode:raise RuntimeError('전원 작업 터미널을 열지 못했습니다. 전원 명령을 보내지 않았습니다.')
    password_file=ROOT/'.ssh-password'
    password=password_file.read_text().rstrip('\r\n') if password_file.is_file() else ''
    try:
        result=ssh.execute(command,25,input=password+'\n')
        output=result.stdout+result.stderr
        with path.open('a') as log:log.write(output+'\n')
        if result.returncode or 'POWER_ACCEPTED '+action not in result.stdout:
            raise RuntimeError(output.strip()[-1100:] or '전원 요청을 확인하지 못했습니다. 자동 재시도하지 않습니다.')
    except Exception as exc:
        with path.open('a') as log:log.write('전원 작업 중단: '+str(exc)+'\n')
        raise
