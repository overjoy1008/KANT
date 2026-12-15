#!/usr/bin/python3
"""One explicit upload only. Never retries/reverts/restarts automatically."""
import argparse,hashlib,json,os,socket,struct,subprocess,sys,time
from pathlib import Path

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--approved-restart',action='store_true')
parser.add_argument('--supported',action='store_true')
parser.add_argument('--host',default='tb3-52')
args=parser.parse_args()
if not args.approved_restart or not args.supported:parser.error('Fresh user approval and rigid physical arm support are required.')
if socket.gethostname()!=args.host:raise RuntimeError('Wrong robot hostname; no upload attempted')
ROOT=Path(__file__).resolve().parent;BASE=Path.home()/'turtlerider-manipulator'
m=json.loads((ROOT/'manifest.json').read_text());binary=ROOT/'turtlerider_manipulator.opencr'
if hashlib.sha256(binary.read_bytes()).hexdigest()!=m['sha256']:raise RuntimeError('Image hash mismatch')
if m['protocol_magic']!=0x345A314A:raise RuntimeError('Unexpected firmware protocol')
header=struct.unpack('<I128s128sI1024s',binary.read_bytes()[:1288])
if header[0]!=0x5555AAAA or header[3]!=binary.stat().st_size-1288:raise RuntimeError('Invalid OpenCR container')
owner=subprocess.run(['fuser','/dev/ttyACM0'],capture_output=True,text=True)
if owner.stdout.strip():raise RuntimeError('OpenCR serial port is in use; stop the owner without restarting the board first')
sys.path.insert(0,'/opt/ros/jazzy/lib/python3.12/site-packages')
from dynamixel_sdk import PacketHandler,PortHandler,COMM_SUCCESS

def probe():
 port=PortHandler('/dev/ttyACM0');packet=PacketHandler(2.0)
 if not port.openPort() or not port.setBaudRate(1000000):raise RuntimeError('OpenCR port unavailable')
 def read(address,size=4):
  value,result,error=(packet.read1ByteTxRx if size==1 else packet.read4ByteTxRx)(port,200,address)
  if result!=COMM_SUCCESS or error:raise RuntimeError('OpenCR read failed: '+str((address,result,error)))
  return value
 try:return {'protocol':read(400),'ready':read(408,1),'state':read(411,1),'torque':read(199,1),'voltage':read(42)/100,'millis':read(10)}
 finally:port.closePort()

before=probe();print('BEFORE',json.dumps(before),flush=True)
if before['protocol'] not in [0x325A314A,0x345A314A] or not before['ready']:raise RuntimeError('Arm calibration is unavailable')
if before['state']!=2 or before['torque']!=0:raise RuntimeError('Arm must already be OFF on its support; no automatic release attempted')
if before['voltage']<11.5:raise RuntimeError('Stable 12V wall supply is required')
receipt=BASE/'installed.json'
if receipt.exists():
 existing=json.loads(receipt.read_text())
 if existing.get('sha256')==m['sha256'] and existing.get('verified') and before['protocol']==0x345A314A:
  print('ALREADY_INSTALLED; no board restart required',flush=True);sys.exit(0)
 (BASE/'installed.before.json').write_text(receipt.read_text())
loader=Path.home()/'tb3_joint1_zero/uploader-raw/opencr_ld_shell'
if not loader.is_file():raise RuntimeError('Verified raw-serial uploader is missing; no upload attempted')
links=list(Path('/dev/serial/by-id').glob('usb-ROBOTIS_OpenCR*'))
if len(links)!=1 or links[0].resolve()!=Path('/dev/ttyACM0'):raise RuntimeError('OpenCR USB identity is ambiguous')
record={'host':args.host,'sha256':m['sha256'],'protocol':m['protocol_magic'],'verified':False,'approved_restart':True,'support_confirmed':True}
receipt.write_text(json.dumps(record,indent=2)+'\n')
print('ONE_USER_APPROVED_OPENCR_UPLOAD: physical support must remain in place.',flush=True)
# The fixed uploader has exactly one attempt, retains CRC verification, and returns failures.
r=subprocess.run([str(loader),'/dev/ttyACM0','115200',str(binary),'1'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=70)
print(r.stdout,flush=True)
if r.returncode or '[OK] CRC Check' not in r.stdout or '[OK] Download' not in r.stdout:
 raise RuntimeError('Upload failed. No retry or automatic restore: a new reset requires user approval.')
started=time.monotonic();after=None;last=''
while time.monotonic()-started<35:
 try:
  value=probe()
  if value['protocol']==0x345A314A and value['ready']==1:
   after=value;break
 except Exception as error:last=str(error)
 time.sleep(.5)
if after is None:raise RuntimeError('Protocol did not recover; no automatic restart. '+last)
if after['state']!=2 or after['torque']!=0:raise RuntimeError('Unexpected arm torque state after boot; keep physical support in place')
record.update(verified=True,readback=after,version='TRARM4',normal_stop='hold; never automatic torque OFF',ramp_ms=4000,lease_timeout_ms=1200)
receipt.write_text(json.dumps(record,indent=2)+'\n')
# Let the existing standalone launcher recognize the compatible calibrated coordinates.
legacy=Path.home()/'tb3_joint1_zero/check_ready.py'
if legacy.exists():
 text=legacy.read_text()
 text=text.replace('if magic!=0x325A314A:', 'if magic not in (0x325A314A,0x345A314A):')
 legacy.write_text(text)
print('INSTALLED_VERIFIED',json.dumps(record),flush=True)
print('No On/Off motion trial has been started. Arm remains OFF on its support.',flush=True)
