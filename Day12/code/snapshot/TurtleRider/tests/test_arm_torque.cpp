#include "../manipulator_firmware/ArmTorque.h"
#include <cassert>
#include <vector>

struct Bus:ArmTorqueBus {
 bool on=false,healthy=true;uint16_t pwm[5]={885,885,885,885,885};int32_t pos[5]={0,700,3000,2400,2048};
 int off_writes=0;std::vector<int> enable_caps;
 bool sample(int32_t p[5],uint16_t limit[5],uint16_t applied[5],bool torque_state[5]) override {
  if(!healthy)return false;
  for(int i=0;i<5;++i){p[i]=pos[i];limit[i]=885;applied[i]=pwm[i];torque_state[i]=on;}return true;
 }
 bool hold()override{return healthy;}
 bool caps(const uint16_t p[5])override {if(!healthy)return false;for(int i=0;i<5;++i)pwm[i]=p[i];return true;}
 bool torque(bool value)override {if(!healthy)return false;if(value)enable_caps.push_back(pwm[0]);else++off_writes;on=value;return true;}
};
void tick(ArmTorque &a,uint32_t from,uint32_t until,bool lease=true) {
 for(uint32_t t=from;t<=until;t+=50){if(lease&&t%200==0)a.lease(t);a.tick(t);}
}
int main(){
 Bus b;ArmTorque a(b);assert(a.initialize(0));assert(a.state()==ArmTorque::OFF&&!b.on);
 assert(!a.enable(1));a.lease(10);assert(a.enable(10));assert(b.on&&b.enable_caps.back()==0);
 tick(a,50,2000);assert(b.pwm[0]>300&&b.pwm[0]<600);assert(b.off_writes==0);
 tick(a,2050,4050);assert(a.state()==ArmTorque::ON&&b.pwm[0]==885);
 a.lease(4100);assert(a.release(4100));tick(a,4100,6000);assert(b.pwm[0]>300&&b.pwm[0]<600);
 // Lose the entire app/ROS lease mid-release. It must never turn torque off.
 tick(a,6050,11500,false);assert(b.on&&b.off_writes==0);assert(a.state()==ArmTorque::LOCKED&&b.pwm[0]==885);
 for(int i=0;i<10;++i){a.hold(12000+i);}assert(b.on&&b.off_writes==0);
 a.lease(13000);assert(a.enable(13000));tick(a,13000,17000);assert(a.state()==ArmTorque::ON);
 a.lease(17200);assert(a.release(17200));tick(a,17200,21200);assert(a.state()==ArmTorque::OFF&&!b.on&&b.off_writes==1);
 a.hold(21300);assert(!b.on&&b.off_writes==1);
 // Communication faults preserve the last cap and do not issue torque OFF.
 a.lease(22000);assert(a.enable(22000));tick(a,22000,26000);a.lease(26200);assert(a.release(26200));
 b.healthy=false;a.tick(26300);assert(a.state()==ArmTorque::FAULT&&b.on&&b.off_writes==1);
 // A support that slips cancels release locally before OFF.
 b.healthy=true;a.lease(27000);assert(a.enable(27000));tick(a,27000,31000);a.lease(31200);assert(a.release(31200));
 b.pos[1]+=40;a.tick(31300);tick(a,31350,36000,false);assert(b.on&&b.off_writes==1&&a.state()==ArmTorque::LOCKED);
 // A pre-existing partially limited holding motor is ramped from its actual cap.
 Bus c;c.on=true;for(int i=0;i<5;++i)c.pwm[i]=100;ArmTorque d(c);assert(d.initialize(0));
 d.lease(1);assert(d.enable(1));d.lease(1000);d.tick(1000);assert(c.pwm[0]>100&&c.pwm[0]<400);
 // Even a long MCU scheduling pause with a delayed lease cannot jump to zero PWM.
 Bus slow;ArmTorque guarded(slow);assert(guarded.initialize(0));guarded.lease(0);assert(guarded.enable(0));
 tick(guarded,50,4000);assert(guarded.state()==ArmTorque::ON);
 guarded.lease(4200);assert(guarded.release(4200));guarded.tick(4300);int before=slow.pwm[0];
 guarded.lease(10000);guarded.tick(10000);
 assert(slow.on&&slow.off_writes==0&&before-slow.pwm[0]<=23&&slow.pwm[0]>800);
}
