"""User-triggered installation; probing only reads a receipt, never serial."""
from pathlib import Path
import hashlib
import json
import shlex
import subprocess
from radio import PROTOCOL

ROOT=Path(__file__).resolve().parent


def bundle():
    folder=ROOT/'firmware';data=json.loads((folder/'manifest.json').read_text())
    if data['protocol']!=PROTOCOL or data['model']!='waffle':raise ValueError('부저 펌웨어 형식이 다릅니다.')
    for name,key in [('turtlerider_waffle_radio.opencr','sha256'),('opencr_ld','loader_sha256'),('waffle_stock_restore.opencr','restore_sha256')]:
        if hashlib.sha256((folder/name).read_bytes()).hexdigest()!=data[key]:raise ValueError('부저 펌웨어 파일 검증 실패: '+name)
    return data


def installed(ssh):
    try:
        expected=bundle();result=ssh.execute('cat ~/turtlerider-radio/installed.json 2>/dev/null || true',5)
        receipt=json.loads(result.stdout)
        return receipt.get('protocol')==PROTOCOL and receipt.get('sha256')==expected['sha256'] and receipt.get('verified') is True
    except (OSError,ValueError,KeyError,AttributeError,subprocess.TimeoutExpired):return False


def install(ssh,host,event):
    data=bundle();result=ssh.execute('hostname',5)
    if result.stdout.strip()!=host:raise ValueError('로봇 이름 확인 실패. 설치를 중단했습니다.')
    directory='turtlerider-radio/'+data['sha256'][:12]
    response=ssh.execute('mkdir -p ~/'+directory+' && chmod 700 ~/turtlerider-radio ~/'+directory,5)
    if response.returncode:raise RuntimeError('부저 설치 폴더를 만들 수 없습니다.')
    paths=[ROOT/'firmware'/name for name in ('turtlerider_waffle_radio.opencr','opencr_ld','waffle_stock_restore.opencr','manifest.json','install_on_robot.py')]
    args=['scp','-q','-o','ControlPath='+str(ssh.socket),'-o','BatchMode=yes','-o','HostKeyAlias='+host+'.local',
        *map(str,paths),f'{ssh.user}@{ssh.ip}:~/{directory}/']
    subprocess.run(args,capture_output=True,text=True,check=True,timeout=20)
    event('부저 기능 설치 중 · OpenCR 재시작 · 라디오는 자동 재생하지 않습니다.')
    command='source /opt/ros/jazzy/setup.bash; python3 ~/'+directory+'/install_on_robot.py --host '+shlex.quote(host)
    response=ssh.execute('bash -lc '+shlex.quote(command),90)
    if response.returncode:raise RuntimeError('부저 설치 실패: '+(response.stderr+response.stdout)[-1400:])
    if not installed(ssh):raise RuntimeError('부저 설치 완료 상태를 확인하지 못했습니다.')
    event('부저 설치 완료 · 플레이 후 재생 버튼을 눌러 주세요.')
