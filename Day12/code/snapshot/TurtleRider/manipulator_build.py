"""Build an isolated, versioned Pi controller overlay. No serial access/reset."""
from pathlib import Path
import hashlib
import json
import re
import shlex
import subprocess
import tempfile
import time

ROOT=Path(__file__).resolve().parent


def bundle():
    package=ROOT/'manipulator_hardware/turtlebot3_manipulation_hardware'
    files=sorted(p for p in package.rglob('*') if p.is_file())
    digest=hashlib.sha256()
    for path in files:
        digest.update(str(path.relative_to(package)).encode());digest.update(path.read_bytes())
    version=digest.hexdigest();workspace='turtlerider-manipulator/slider_ws/'+version[:12]
    return package,version,workspace


def cached(ssh):
    _,version,workspace=bundle()
    check=ssh.execute('cat ~/'+workspace+'/ready.sha256 2>/dev/null || true',5)
    if check.stdout.strip()!=version:raise ValueError('팔 제어기 초기 준비를 마친 뒤 플레이를 눌러 주세요.')
    return workspace


def ensure(ssh,progress=None):
    report=progress or (lambda *_:None)
    package,version,workspace=bundle()
    report('팔 제어기 캐시 확인 중',None)
    check=ssh.execute('cat ~/'+workspace+'/ready.sha256 2>/dev/null || true',5)
    if check.stdout.strip()==version:
        report('팔 제어기 준비 완료 · 기존 빌드 재사용',100);return workspace
    report('팔 제어기 최초 준비 · 파일 전송 중',0)
    print('TurtleRider · 팔 슬라이더 제어기 빌드 · 보드 재시작·팔 동작 없음',flush=True)
    result=ssh.execute('mkdir -p ~/'+workspace+'/src',5)
    if result.returncode:raise RuntimeError('팔 제어기 빌드 폴더 준비 실패')
    subprocess.run(['scp','-q','-r','-o','ControlPath='+str(ssh.socket),'-o','BatchMode=yes',
                    '-o','HostKeyAlias='+ssh.host+'.local',str(package),f'{ssh.user}@{ssh.ip}:~/{workspace}/src/'],check=True,timeout=25)
    build='set -e; source /opt/ros/jazzy/setup.bash; source ~/turtlebot3_ws/install/setup.bash; '+\
          'cd ~/'+workspace+'; export CMAKE_BUILD_PARALLEL_LEVEL=2 MAKEFLAGS=-j2; '+\
          'colcon build --symlink-install --parallel-workers 1 --event-handlers console_direct+ '+\
          '--packages-select turtlebot3_manipulation_hardware --cmake-args -DCMAKE_BUILD_TYPE=Release; '+\
          'printf %s '+shlex.quote(version)+' > ready.sha256'
    print('로봇 SSH$ '+build,flush=True)
    report('팔 제어기 최초 준비 중 · 다음부터 재사용',0)
    args=['ssh','-S',str(ssh.socket),'-o','BatchMode=yes','-o','ConnectTimeout=5',
          '-o','ServerAliveInterval=5','-o','ServerAliveCountMax=2',
          '-o','HostKeyAlias='+ssh.host+'.local',f'{ssh.user}@{ssh.ip}','bash -lc '+shlex.quote(build)]
    with tempfile.NamedTemporaryFile(prefix='turtlerider-build-',suffix='.log') as log:
        with open(log.name,encoding='utf-8',errors='replace') as reader:
            process=subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT)
            started=time.monotonic()
            try:
                while True:
                    for line in reader.readlines():
                        print(line,end='',flush=True)
                        match=re.search(r'\[\s*(\d+)%\]',line)
                        if match:report('팔 제어기 최초 준비 중 · 다음부터 재사용',min(95,int(match[1])))
                    if process.poll() is not None:
                        print(reader.read(),end='',flush=True);break
                    if time.monotonic()-started>240:raise TimeoutError('팔 제어기 준비 시간이 초과됐습니다.')
                    time.sleep(.15)
            finally:
                if process.poll() is None:process.kill();process.wait()
    if process.returncode:raise RuntimeError('팔 슬라이더 제어기 빌드 실패 · 보드는 재시작하지 않았습니다.')
    report('팔 제어기 준비 완료',100)
    return workspace


if __name__=='__main__':
    from robot import SSH
    config=json.loads((ROOT/'config.json').read_text());ssh=SSH()
    try:
        print('현재 로봇 주소 재검색 중 · '+config['host']+' · 보드 재시작·팔 동작 없음',flush=True)
        ssh.connect(config['host'],config['user'],'',lambda key,value:print('로봇 주소: '+value,flush=True) if key=='address' else None,refresh=True)
        config['ip']=ssh.ip;(ROOT/'config.json').write_text(json.dumps(config,ensure_ascii=False,indent=2))
        print('SLIDER_BUILD_OK '+ensure(ssh),flush=True)
    finally:ssh.close()
