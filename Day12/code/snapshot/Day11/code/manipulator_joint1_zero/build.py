"""Build the joint-1-only calibration firmware. Never uploads or moves motors."""
from pathlib import Path
import difflib
import hashlib
import json
import os
import shutil
import struct
import subprocess

ROOT=Path(__file__).resolve().parent
TOOLS=Path('/tmp/turtlerider-arduino')
WORK=Path('/tmp/tb3-joint1-build')

def once(text,old,new):
    if text.count(old)!=1:raise RuntimeError('Upstream mismatch: '+old[:90])
    return text.replace(old,new,1)

def function(text,name,change):
    start=text.index('bool OpenManipulatorDriver::'+name+'(')
    end=text.find('\nbool OpenManipulatorDriver::',start+1)
    if end<0:end=len(text)
    return text[:start]+change(text[start:end])+text[end:]

def main(destination=None, prepare_variant=None, version="J1CW180R3", work_dir=None):
    destination=Path(destination) if destination else ROOT
    destination.mkdir(parents=True,exist_ok=True)
    work=Path(work_dir) if work_dir else WORK
    source=json.loads((ROOT.parents[2]/'TurtleRider/firmware/upstream_sources.json').read_text())
    original=TOOLS/'core153/opencr'
    for name,digest in source['files'].items():
        if hashlib.sha256((original/'libraries/turtlebot3_ros2'/name).read_bytes()).hexdigest()!=digest:
            raise RuntimeError('Original source hash mismatch: '+name)
    work.mkdir(exist_ok=True)
    platform=work/'user/hardware/OpenCR/OpenCR'
    if platform.exists():shutil.rmtree(platform)
    platform.parent.mkdir(parents=True,exist_ok=True)
    shutil.copytree(original,platform)
    libraries=work/'user/libraries';libraries.mkdir(parents=True,exist_ok=True)
    dependency=libraries/'Dynamixel2Arduino'
    if dependency.is_symlink():dependency.unlink()
    elif dependency.exists():shutil.rmtree(dependency)
    shutil.copytree(TOOLS/'user/libraries/Dynamixel2Arduino',dependency)
    # The manipulation protocol has more than 100 registers. The stock 0.6.0
    # dependency defaults to 64 and silently omits the remaining arm registers.
    slave_header=dependency/'src/utility/slave.h'
    slave_header.write_text(once(slave_header.read_text(),
        '#define CONTROL_ITEM_MAX         64','#define CONTROL_ITEM_MAX         128'))
    lib=platform/'libraries/turtlebot3_ros2';changes={}
    header=lib/'include/turtlebot3/open_manipulator_driver.h';before=header.read_text()
    text=once(before,'#include <Dynamixel2Arduino.h>','#include <Dynamixel2Arduino.h>\n#include "Joint1Zero.h"')
    text=once(text,' private:\n','''  bool joint1_zero_ready() const { return joint1_config_ok_ && joint1_zero_.ready(); }
  int32_t joint1_zero_home() const { return joint1_zero_.home(); }

 private:
  Joint1Zero joint1_zero_;
  bool joint1_config_ok_ = false;
''')
    header.write_text(text);changes[str(header.relative_to(lib))]=(before,text)
    cpp=lib/'src/turtlebot3/open_manipulator_driver.cpp';before=cpp.read_text();text=before
    text=function(text,'is_connected',lambda block:once(block,'  is_connected_ = ret;','''  joint1_config_ok_ = ret &&
    dxl.readControlTableItem(ControlTableItem::OPERATING_MODE, motor_id_[JOINT_1]) == 4 &&
    dxl.readControlTableItem(ControlTableItem::HOMING_OFFSET, motor_id_[JOINT_1]) == 0 &&
    (dxl.readControlTableItem(ControlTableItem::DRIVE_MODE, motor_id_[JOINT_1]) & 1) == 0;
  is_connected_ = ret;'''))
    text=function(text,'set_torque',lambda block:once(block,'sync_write_param.xel[i].data[0] = onoff;','sync_write_param.xel[i].data[0] = onoff && (i != JOINT_1 || joint1_zero_ready());'))
    text=function(text,'read_present_position',lambda block:once(block,'    ret = true;','''    if (joint1_config_ok_) joint1_zero_.initialize(position_info.value[JOINT_1]);
    if (joint1_zero_ready()) position_info.value[JOINT_1] = joint1_zero_.reported(position_info.value[JOINT_1]);
    ret = true;'''))
    text=function(text,'read_goal_position',lambda block:once(block,'    ret = true;','''    if (joint1_zero_ready()) position_info.value[JOINT_1] = joint1_zero_.reported(position_info.value[JOINT_1]);
    ret = true;'''))
    def patch_write(block):
        block=once(block,'  sync_write_param.addr = 116;','''  int32_t joint1_raw;
  if (!joint1_zero_ready() || !joint1_zero_.target(position_info.value[JOINT_1], joint1_raw)) return false;
  sync_write_param.addr = 116;''')
        return once(block,'    memcpy(sync_write_param.xel[i].data, &position_info.value[i], sync_write_param.length);','''    int32_t position = i == JOINT_1 ? joint1_raw : position_info.value[i];
    memcpy(sync_write_param.xel[i].data, &position, sync_write_param.length);''')
    text=function(text,'write_goal_position_joint',patch_write)
    cpp.write_text(text);changes[str(cpp.relative_to(lib))]=(before,text)
    core=lib/'src/turtlebot3/turtlebot3.cpp';before=core.read_text()
    text=once(before,'static Turtlebot3Sensor sensors;','''static uint32_t joint1_cw180_magic = 0x315A314A;
static int32_t joint1_cw180_home = 0;
static uint8_t joint1_cw180_ready = 0;
static Turtlebot3Sensor sensors;''')
    text=once(text,'dxl_slave.addControlItem(ADDR_SOUND, control_items.buzzer_sound);','''dxl_slave.addControlItem(ADDR_SOUND, control_items.buzzer_sound);
  dxl_slave.addControlItem(400, joint1_cw180_magic);
  dxl_slave.addControlItem(404, joint1_cw180_home);
  dxl_slave.addControlItem(408, joint1_cw180_ready);''')
    text=once(text,'    manipulator_driver.read_present_position(control_items.joint_present_position);','''    manipulator_driver.read_present_position(control_items.joint_present_position);
    joint1_cw180_home = manipulator_driver.joint1_zero_home();
    joint1_cw180_ready = manipulator_driver.joint1_zero_ready();''')
    core.write_text(text);changes[str(core.relative_to(lib))]=(before,text)
    if prepare_variant is None:
        from add_gentle_release import prepare
    else:prepare=prepare_variant
    prepare(lib,changes,once,function)
    shutil.copy2(ROOT/'Joint1Zero.h',lib/'src/Joint1Zero.h')
    patch=''.join(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='a/'+name,tofile='b/'+name)) for name,(old,new) in changes.items())
    (destination/'joint1_zero.patch').write_text(patch)
    subprocess.run(['g++','-std=c++11','-Wall','-Wextra','-Werror',str(ROOT/'test_mapping.cpp'),'-o',str(work/'test_mapping')],check=True)
    subprocess.run([str(work/'test_mapping')],check=True)
    print('Mapping tests passed (±180, wrap, cold boot, no accumulated offsets).',flush=True)
    config=work/'config.yaml';config.write_text(f'directories:\n  data: {TOOLS}/data\n  downloads: {TOOLS}/downloads\n  user: {work}/user\n')
    gcc=next((TOOLS/'opencr_gcc').glob('*/bin/arm-none-eabi-g++')).parent.parent
    tools=next((TOOLS/'opencr_tools').glob('*'))
    output=work/'build';output.mkdir(exist_ok=True)
    env=os.environ.copy();env['ARDUINO_DIRECTORIES_DATA']=str(TOOLS/'data')
    command=[str(TOOLS/'cli/arduino-cli'),'--config-file',str(config),'compile','--fqbn','OpenCR:OpenCR:OpenCR','--build-path',str(output),'--build-property','runtime.tools.opencr_gcc.path='+str(gcc),'--build-property','runtime.tools.opencr_tools.path='+str(tools),str(lib/'examples/turtlebot3_manipulation')]
    subprocess.run(command,env=env,check=True)
    # Refuse an image compiled against another firmware variant's library.
    commands=json.loads((output/'compile_commands.json').read_text())
    arm_sources=[Path(row['file']).resolve() for row in commands
                 if Path(row['file']).name in ('open_manipulator_driver.cpp','turtlebot3.cpp')]
    expected={(lib/'src/turtlebot3'/name).resolve() for name in ('open_manipulator_driver.cpp','turtlebot3.cpp')}
    if set(arm_sources)!=expected:
        raise RuntimeError('Build used a different manipulator source tree; image was not packaged')
    payload=(output/'turtlebot3_manipulation.ino.bin').read_bytes()
    binary=destination/('joint1_cw180.opencr' if version=='J1CW180R3' else 'turtlerider_manipulator.opencr')
    binary.write_bytes(struct.pack('<I128s128sI1024s',0x5555AAAA,b'turtlebot3_manipulation',version.encode(),len(payload),b'')+payload)
    manifest={'name':'joint1_cw180','upstream_commit':source['commit'],'model':'turtlebot3_manipulation','zero':'camera-facing, originally clockwise 180 degrees','range_degrees':[-180,180],'joint1_operating_mode':4,'joint1_homing_offset':0,'sha256':hashlib.sha256(binary.read_bytes()).hexdigest(),'bytes':binary.stat().st_size,'protocol_magic':0x315A314A,'status_registers':{'magic':400,'raw_home_tick':404,'ready':408},'boot_note':'Start away from rear ±180 endpoint; ordinary stop holds the current pose. Use support for power-off/reset. No radio changes.'}
    manifest.update(version=version,protocol_magic=0x325A314A,normal_stop='hold position and keep torque',supported_release_ms=4000,release_registers={'command':410,'state':411,'progress':412},hard_power_loss='requires physical support')
    manifest.update(dependency_control_item_capacity=128,protocol_control_items=109,incomplete_motor_replies='reject without replacing held positions',board_reset_policy='physical support required; no automatic reset on communication errors')
    (destination/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    print('BUILD_OK',binary,manifest['sha256'],flush=True)

if __name__=='__main__':main()
