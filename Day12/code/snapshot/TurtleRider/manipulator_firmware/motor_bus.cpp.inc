static bool arm_read(Dynamixel2Arduino &dxl,uint16_t address,uint16_t size) {
  sync_read_param.addr=address;sync_read_param.length=size;sync_read_param.id_count=JOINT_MOTOR_NUM_MAX;
  return dxl.syncRead(sync_read_param,read_result)&&complete_joint_read(sync_read_param,read_result);
}

bool OpenManipulatorDriver::sample(int32_t positions[5],uint16_t limits[5],uint16_t applied[5],bool enabled[5]) {
  if(!is_ready()||!arm_read(dxl,132,4))return false;
  for(int i=0;i<5;++i)memcpy(&positions[i],read_result.xel[i].data,4);
  if(!arm_read(dxl,36,2))return false;
  for(int i=0;i<5;++i){memcpy(&limits[i],read_result.xel[i].data,2);if(limits[i]==0||limits[i]>885)return false;}
  if(!arm_read(dxl,100,2))return false;
  for(int i=0;i<5;++i){memcpy(&applied[i],read_result.xel[i].data,2);if(applied[i]>885)return false;}
  if(!arm_read(dxl,64,1))return false;
  for(int i=0;i<5;++i)enabled[i]=read_result.xel[i].data[0]!=0;
  return true;
}

bool OpenManipulatorDriver::hold() {
  if(!is_ready()||!arm_read(dxl,132,4))return false;
  sync_write_param.addr=116;sync_write_param.length=4;sync_write_param.id_count=5;
  for(int i=0;i<5;++i)memcpy(sync_write_param.xel[i].data,read_result.xel[i].data,4);
  return dxl.syncWrite(sync_write_param);
}

bool OpenManipulatorDriver::caps(const uint16_t values[5]) {
  if(!is_ready())return false;
  sync_write_param.addr=100;sync_write_param.length=2;sync_write_param.id_count=5;
  for(int i=0;i<5;++i)memcpy(sync_write_param.xel[i].data,&values[i],2);
  if(!dxl.syncWrite(sync_write_param)||!arm_read(dxl,100,2))return false;
  for(int i=0;i<5;++i){uint16_t value;memcpy(&value,read_result.xel[i].data,2);if(value!=values[i])return false;}
  return true;
}

bool OpenManipulatorDriver::torque(bool enabled) {
  if(!is_ready())return false;
  sync_write_param.addr=64;sync_write_param.length=1;sync_write_param.id_count=5;
  for(int i=0;i<5;++i)sync_write_param.xel[i].data[0]=enabled;
  if(!dxl.syncWrite(sync_write_param)||!arm_read(dxl,64,1))return false;
  for(int i=0;i<5;++i)if((read_result.xel[i].data[0]!=0)!=enabled)return false;
  torque_=enabled;return true;
}
