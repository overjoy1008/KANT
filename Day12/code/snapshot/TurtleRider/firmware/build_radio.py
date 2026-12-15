#!/usr/bin/env python3
"""Build only. Never upload or open a robot serial port."""
from pathlib import Path
import argparse
import difflib
import hashlib
import json
import os
import shutil
import subprocess
import struct

ROOT=Path(__file__).resolve().parent
COMMIT='68ec75d8a400949580ecf263e0105ea9743b878e'


def replace_once(text,old,new):
    if text.count(old)!=1:raise RuntimeError('Unexpected upstream source; refusing to patch: '+old[:70])
    return text.replace(old,new,1)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--arduino-root',type=Path,default=Path('/tmp/turtlerider-arduino'))
    args=parser.parse_args();work=args.arduino_root
    platform=work/'user/hardware/OpenCR/OpenCR'
    if platform.exists():shutil.rmtree(platform)
    shutil.copytree(work/'core153/opencr',platform)
    lib=platform/'libraries/turtlebot3_ros2'
    changes={}
    header=lib/'include/turtlebot3/turtlebot3_sensor.h';before=header.read_text()
    text=replace_once(before,'class Turtlebot3Sensor','''#include <TurtleRiderRadio.h>

class Turtlebot3Sensor''')
    text=replace_once(text,' private:\n',' private:\n  TurtleRiderRadio radio_;\n')
    header.write_text(text);changes[header.relative_to(lib).as_posix()]=(before,text)
    sensor=lib/'src/turtlebot3/turtlebot3_sensor.cpp';before=sensor.read_text()
    text=replace_once(before,'void Turtlebot3Sensor::onMelody()\n{','void Turtlebot3Sensor::onMelody()\n{\n  if (radio_.update(millis())) return;')
    text=replace_once(text,'void Turtlebot3Sensor::makeMelody(uint8_t index)\n{','''void Turtlebot3Sensor::makeMelody(uint8_t index)
{
  if (radio_.command(index, millis())) {
    is_melody_play_complete_ = true;
    return;
  }
  if (index == 1) {
    radio_.startup(millis());
    is_melody_play_complete_ = true;
    return;
  }
  radio_.cancel();''')
    sensor.write_text(text);changes[sensor.relative_to(lib).as_posix()]=(before,text)
    core=lib/'src/turtlebot3/turtlebot3.cpp';before=core.read_text()
    text=replace_once(before,'static Turtlebot3Sensor sensors;','static Turtlebot3Sensor sensors;\nstatic uint32_t turtlerider_radio_magic = 0x31525254;')
    text=replace_once(text,'dxl_slave.addControlItem(ADDR_SOUND, control_items.buzzer_sound);','dxl_slave.addControlItem(ADDR_SOUND, control_items.buzzer_sound);\n  dxl_slave.addControlItem(400, turtlerider_radio_magic);')
    core.write_text(text);changes[core.relative_to(lib).as_posix()]=(before,text)
    shutil.copy2(ROOT/'TurtleRiderRadio.h',lib/'src/TurtleRiderRadio.h')
    patch=''.join(''.join(difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile='a/'+path,tofile='b/'+path)) for path,(a,b) in changes.items())
    (ROOT/'radio.patch').write_text(patch)
    gcc=next((work/'opencr_gcc').glob('*/bin/arm-none-eabi-g++')).parent.parent
    tools=next((work/'opencr_tools').glob('*'))
    sketch=lib/'examples/turtlebot3_waffle'
    output=work/'build';output.mkdir(exist_ok=True)
    env=os.environ.copy();env['ARDUINO_DIRECTORIES_DATA']=str(work/'data')
    command=[str(work/'cli/arduino-cli'),'--config-file',str(work/'config.yaml'),'compile',
        '--fqbn','OpenCR:OpenCR:OpenCR','--build-path',str(output),
        '--build-property','runtime.tools.opencr_gcc.path='+str(gcc),
        '--build-property','runtime.tools.opencr_tools.path='+str(tools),str(sketch)]
    subprocess.run(command,env=env,check=True)
    binary=output/'turtlebot3_waffle.ino.bin'
    destination=ROOT/'turtlerider_waffle_radio.bin';shutil.copy2(binary,destination)
    payload=destination.read_bytes();destination=ROOT/'turtlerider_waffle_radio.opencr'
    destination.write_bytes(struct.pack('<I128s128sI1024s',0x5555AAAA,b'turtlerider',b'TRR125B8L',len(payload),b'')+payload)
    sha=hashlib.sha256(destination.read_bytes()).hexdigest()
    manifest={'protocol':'turtlerider-radio-1','model':'waffle','upstream_commit':COMMIT,
        'firmware_baseline':'official OpenCR source at '+COMMIT,'upstream_debug_label':'V221004R1','loader_commit':'57ac5807d07000b30bca0476b2ffefaca172e3d5','core':'1.5.3','binary':destination.name,'sha256':sha,
        'loader_sha256':hashlib.sha256((ROOT/'opencr_ld').read_bytes()).hexdigest(),
        'restore_sha256':hashlib.sha256((ROOT/'waffle_stock_restore.opencr').read_bytes()).hexdigest(),
        'dynamixel2arduino':'0.6.0','payload_sha256':hashlib.sha256(payload).hexdigest(),'payload_offset':1288,'size':destination.stat().st_size,'bpm':125,'eighth_ms':240,'notes':64,'lease_ms':1500,
        'articulation':'legato','boot_notes':[1,8,5,4,11,5,10,5],'boot_duration_ms':1920,
        'header_sha256':hashlib.sha256((ROOT/'TurtleRiderRadio.h').read_bytes()).hexdigest()}
    (ROOT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Built and hashed:',destination,sha,flush=True)


if __name__=='__main__':main()
