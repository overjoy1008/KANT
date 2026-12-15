
bool OpenManipulatorDriver::hold_joint_positions()
{
  if (is_ready() == false) return false;
  sync_read_param.addr = 132;
  sync_read_param.length = 4;
  sync_read_param.id_count = JOINT_MOTOR_NUM_MAX;
  if (!dxl.syncRead(sync_read_param, read_result) ||
      !complete_joint_read(sync_read_param, read_result)) return false;
  sync_write_param.addr = 116;
  sync_write_param.length = 4;
  sync_write_param.id_count = JOINT_MOTOR_NUM_MAX;
  for (int i=0; i<JOINT_MOTOR_NUM_MAX; ++i) {
    memcpy(sync_write_param.xel[i].data, read_result.xel[i].data, 4);
  }
  return dxl.syncWrite(sync_write_param);
}

bool OpenManipulatorDriver::request_supported_release(uint32_t now)
{
  if (is_ready() == false || release_state_ == 1) return false;
  if (!hold_joint_positions()) { release_state_ = 3; return false; }
  for (int i=0; i<JOINT_MOTOR_NUM_MAX; ++i) {
    int32_t pwm = dxl.readControlTableItem(ControlTableItem::GOAL_PWM, motor_id_[i]);
    if (dxl.getLastLibErrCode() != 0 || dxl.getLastStatusPacketError() != 0 || pwm < 0 || pwm > 885) {
      release_state_ = 3; return false;
    }
    release_pwm_[i] = pwm;
  }
  release_pwm_valid_ = true;
  release_start_ = now;
  release_last_ = now - 50;
  release_progress_ = 0;
  release_state_ = 1;
  return true;
}

void OpenManipulatorDriver::update_supported_release(uint32_t now)
{
  if (release_state_ != 1 || static_cast<uint32_t>(now-release_last_) < 50) return;
  release_last_ = now;
  uint32_t elapsed = static_cast<uint32_t>(now-release_start_);
  if (elapsed > 4000) elapsed = 4000;
  release_progress_ = elapsed / 40;
  bool ok = true;
  for (int i=0; i<JOINT_MOTOR_NUM_MAX; ++i) {
    int32_t cap = release_pwm_[i] * (4000-elapsed) / 4000;
    if (!dxl.writeControlTableItem(ControlTableItem::GOAL_PWM, motor_id_[i], cap)) ok = false;
  }
  if (!ok) { release_state_ = 3; return; }
  if (elapsed == 4000) {
    for (int i=0; i<JOINT_MOTOR_NUM_MAX; ++i) {
      if (!dxl.writeControlTableItem(ControlTableItem::TORQUE_ENABLE, motor_id_[i], 0)) ok = false;
    }
    release_state_ = ok ? 2 : 3;
    if (ok) {
      torque_ = false;
      for (int i=0; i<JOINT_MOTOR_NUM_MAX; ++i) {
        dxl.writeControlTableItem(ControlTableItem::GOAL_PWM, motor_id_[i], release_pwm_[i]);
      }
    }
  }
}

bool OpenManipulatorDriver::cancel_supported_release()
{
  if (release_state_ == 2) return true; // Never re-enable an already released arm.
  if (!hold_joint_positions()) return false;
  if (release_pwm_valid_) {
    for (int i=0; i<JOINT_MOTOR_NUM_MAX; ++i) {
      if (!dxl.writeControlTableItem(ControlTableItem::GOAL_PWM, motor_id_[i], release_pwm_[i])) return false;
    }
  }
  release_state_ = 0;
  release_progress_ = 0;
  return true;
}
