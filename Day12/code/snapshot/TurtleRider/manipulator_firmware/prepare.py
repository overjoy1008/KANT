from pathlib import Path

def prepare(lib,changes,once,function):
    root=Path(__file__).resolve().parent
    def save(path,text):
        key=str(path.relative_to(lib));original=changes[key][0]
        path.write_text(text);changes[key]=(original,text)
    header=lib/'include/turtlebot3/open_manipulator_driver.h';text=header.read_text()
    text=once(text,'#include "Joint1Zero.h"','#include "Joint1Zero.h"\n#include "ArmTorque.h"')
    text=once(text,'class OpenManipulatorDriver\n{','class OpenManipulatorDriver : public ArmTorqueBus\n{')
    text=once(text,' private:\n','''  bool arm_initialize(uint32_t now) { return joint1_zero_ready() && arm_torque_.initialize(now); }
  void arm_lease(uint32_t now) { arm_torque_.lease(now); }
  bool arm_command(uint8_t value,uint32_t now) {
    if(value==0x5A)return arm_torque_.hold(now);
    if(!joint1_zero_ready())return false;
    return value==0xA6?arm_torque_.enable(now):(value==0xA5?arm_torque_.release(now):false);
  }
  void arm_tick(uint32_t now) { arm_torque_.tick(now); }
  uint8_t arm_state() const { return arm_torque_.state(); }
  uint8_t arm_progress() const { return arm_torque_.progress(); }
 private:
  ArmTorque arm_torque_{*this};
  bool sample(int32_t positions[5],uint16_t limits[5],uint16_t applied[5],bool enabled[5]) override;
  bool hold() override;
  bool caps(const uint16_t values[5]) override;
  bool torque(bool enabled) override;
''')
    save(header,text)
    cpp=lib/'src/turtlebot3/open_manipulator_driver.cpp';text=cpp.read_text()
    text=once(text,'static RecvInfoFromStatusInst_t read_result;', '''static RecvInfoFromStatusInst_t read_result;
static bool complete_joint_read(const ParamForSyncReadInst_t &request,const RecvInfoFromStatusInst_t &reply) {
  if(reply.id_count!=request.id_count)return false;
  for(int i=0;i<request.id_count;++i)if(reply.xel[i].id!=request.xel[i].id||reply.xel[i].length!=request.length||reply.xel[i].error!=0)return false;
  return true;
}''')
    text=text.replace('if(dxl.syncRead(sync_read_param, read_result)){','if(dxl.syncRead(sync_read_param, read_result) && complete_joint_read(sync_read_param, read_result)){')
    text=function(text,'set_torque',lambda _:'''bool OpenManipulatorDriver::set_torque(bool onoff)
{
  (void)onoff;
  if(!is_ready())return false;
  return arm_torque_.hold(millis()); // Legacy ON/OFF requests cannot bypass the ramp.
}
''')
    for name in ['write_goal_position_joint','write_goal_position_gripper']:
        text=function(text,name,lambda block:once(block,'  bool ret = false;','  bool ret = false;\n  if(!arm_torque_.mayMove())return false;'))
    text+='\n'+(root/'motor_bus.cpp.inc').read_text()
    save(cpp,text)
    (lib/'src/ArmTorque.h').write_text((root/'ArmTorque.h').read_text())
    core=lib/'src/turtlebot3/turtlebot3.cpp';text=core.read_text()
    text=once(text,'static uint32_t joint1_cw180_magic = 0x315A314A;','''static uint32_t joint1_cw180_magic = 0x345A314A;
static uint8_t arm_command=0,arm_state=2,arm_progress=0,arm_lease=0,arm_ack=0,arm_result=0;''')
    text=once(text,'  dxl_slave.addControlItem(408, joint1_cw180_ready);','''  dxl_slave.addControlItem(408, joint1_cw180_ready);
  dxl_slave.addControlItem(410, arm_command);
  dxl_slave.addControlItem(411, arm_state);
  dxl_slave.addControlItem(412, arm_progress);
  dxl_slave.addControlItem(413, arm_lease);
  dxl_slave.addControlItem(414, arm_ack);
  dxl_slave.addControlItem(415, arm_result);''')
    text=once(text,'      manipulator_driver.set_torque(true);','''      manipulator_driver.read_present_position(control_items.joint_present_position);
      manipulator_driver.arm_initialize(millis()); // Never automatically enable/release on boot.''')
    text=once(text,'    joint1_cw180_ready = manipulator_driver.joint1_zero_ready();','''    joint1_cw180_ready = manipulator_driver.joint1_zero_ready();
    static uint8_t last_arm_lease=0;
    if(arm_lease!=last_arm_lease){last_arm_lease=arm_lease;manipulator_driver.arm_lease(millis());}
    static bool last_ros_connection=false;
    bool connected=get_connection_state_with_ros2_node();
    if(last_ros_connection&&!connected)manipulator_driver.arm_command(0x5A,millis());
    last_ros_connection=connected;
    if(arm_command){arm_result=manipulator_driver.arm_command(arm_command,millis());arm_ack++;arm_command=0;}
    manipulator_driver.arm_tick(millis());
    arm_state=manipulator_driver.arm_state();arm_progress=manipulator_driver.arm_progress();''')
    save(core,text)
