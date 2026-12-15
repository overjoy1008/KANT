from pathlib import Path

def prepare(lib,changes,once,function):
    root=Path(__file__).resolve().parent
    def save(path,text):
        key=str(path.relative_to(lib));original=changes[key][0]
        path.write_text(text);changes[key]=(original,text)
    header=lib/'include/turtlebot3/open_manipulator_driver.h';text=header.read_text()
    text=once(text,' private:\n','''  bool hold_joint_positions();
  bool request_supported_release(uint32_t now);
  void update_supported_release(uint32_t now);
  bool cancel_supported_release();
  uint8_t release_state() const { return release_state_; }
  uint8_t release_progress() const { return release_progress_; }
 private:
  uint8_t release_state_ = 0;
  uint8_t release_progress_ = 0;
  uint32_t release_start_ = 0;
  uint32_t release_last_ = 0;
  int32_t release_pwm_[JOINT_MOTOR_NUM_MAX] = {0};
  bool release_pwm_valid_ = false;
''')
    save(header,text)
    cpp=lib/'src/turtlebot3/open_manipulator_driver.cpp';text=cpp.read_text()
    text=once(text,'static RecvInfoFromStatusInst_t read_result;', '''static RecvInfoFromStatusInst_t read_result;

// The deprecated SDK API returns true even after only a partial reply.
// Never replace a held goal with incomplete or stale joint measurements.
static bool complete_joint_read(const ParamForSyncReadInst_t &request,
                                const RecvInfoFromStatusInst_t &reply)
{
  if (reply.id_count != request.id_count) return false;
  for (int i=0; i<request.id_count; ++i) {
    if (reply.xel[i].id != request.xel[i].id ||
        reply.xel[i].length != request.length || reply.xel[i].error != 0) return false;
  }
  return true;
}''')
    text=text.replace('if(dxl.syncRead(sync_read_param, read_result)){',
        'if(dxl.syncRead(sync_read_param, read_result) && complete_joint_read(sync_read_param, read_result)){')
    text=function(text,'set_torque',lambda block:once(block,'  sync_write_param.addr = 64;','''  if (!onoff) {
    if (release_state_ == 0) hold_joint_positions();
    return true;
  }
  if (release_state_ != 0) {
    if (!hold_joint_positions()) return false;
    if (release_pwm_valid_) {
      for (int i=0; i<JOINT_MOTOR_NUM_MAX; ++i) {
        if (!dxl.writeControlTableItem(ControlTableItem::GOAL_PWM, motor_id_[i], release_pwm_[i])) return false;
      }
    }
    release_state_ = 0;
    release_progress_ = 0;
  }
  if (!hold_joint_positions()) return false;
  sync_write_param.addr = 64;'''))
    text=function(text,'write_goal_position_joint',lambda block:once(block,'  bool ret = false;','  bool ret = false;\n  if (release_state_ != 0) return false;'))
    text=function(text,'write_goal_position_gripper',lambda block:once(block,'  bool ret = false;','  bool ret = false;\n  if (release_state_ != 0) return false;'))
    text+='\n'+(root/'gentle_release.cpp.inc').read_text()
    save(cpp,text)
    core=lib/'src/turtlebot3/turtlebot3.cpp';text=core.read_text()
    text=once(text,'    if(manipulator_driver.is_connected() == true){\n      manipulator_driver.set_torque(true);', '''    if(manipulator_driver.is_connected() == true){
      // Initialize the calibrated encoder reference before enabling joint1.
      manipulator_driver.read_present_position(control_items.joint_present_position);
      manipulator_driver.set_torque(true);''')
    text=once(text,'static uint32_t joint1_cw180_magic = 0x315A314A;','''static uint32_t joint1_cw180_magic = 0x325A314A;
static uint8_t supported_release_command = 0;
static uint8_t supported_release_state = 0;
static uint8_t supported_release_progress = 0;''')
    text=once(text,'  dxl_slave.addControlItem(408, joint1_cw180_ready);','''  dxl_slave.addControlItem(408, joint1_cw180_ready);
  dxl_slave.addControlItem(410, supported_release_command);
  dxl_slave.addControlItem(411, supported_release_state);
  dxl_slave.addControlItem(412, supported_release_progress);''')
    text=once(text,'    joint1_cw180_ready = manipulator_driver.joint1_zero_ready();','''    joint1_cw180_ready = manipulator_driver.joint1_zero_ready();
    static bool last_ros_connection = false;
    bool connected = get_connection_state_with_ros2_node();
    if (last_ros_connection && !connected) manipulator_driver.hold_joint_positions();
    last_ros_connection = connected;
    if (supported_release_command == 0xA5) manipulator_driver.request_supported_release(millis());
    if (supported_release_command == 0x5A) manipulator_driver.cancel_supported_release();
    supported_release_command = 0;
    manipulator_driver.update_supported_release(millis());
    supported_release_state = manipulator_driver.release_state();
    supported_release_progress = manipulator_driver.release_progress();''')
    save(core,text)
