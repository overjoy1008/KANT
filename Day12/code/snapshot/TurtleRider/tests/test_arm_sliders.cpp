#include "../manipulator_hardware/turtlebot3_manipulation_hardware/include/turtlebot3_manipulation_hardware/ArmMotion.h"
#include <cassert>

int main(){
 ArmMotion m;ArmFeedback f;f.valid=true;f.ready=true;f.position={{0,-1,.7,.3}};
 f.torque=0;f.state=2;m.tick(0,f,true);
 assert(!m.slide("rotation",30,0,f,true)); // Off cannot move.
 assert(m.request(true,false,1,f,true));m.tick(1,f,true);
 f.torque=1;f.state=0;f.ack=1;f.result=1;m.tick(1.1,f,true);
 double now=1.1;
 for(int i=0;i<150&&m.busy();++i){now+=.05;auto o=m.tick(now,f,true);if(o.pose)f.position=o.position;if(o.gripper)f.gripper=o.gripper_position;}
 assert(m.phase()==ArmMotion::ON);
 assert(!m.slide("rotation",91,now,f,true));assert(!m.slide("gripper",-1,now,f,true));
 assert(m.slide("rotation",60,now,f,true));assert(m.busy()&&m.gateWheels());
 assert(!m.slide("gripper",50,now,f,true)); // Reject another command during motion.
 for(int i=0;i<500&&m.busy();++i){now+=.05;auto o=m.tick(now,f,true);assert(o.command<0);
  if(o.pose){assert(std::fabs(o.position[0]-f.position[0])<.011);assert(o.position[1]==-1);f.position=o.position;}
  if(o.gripper){assert(o.gripper_position==0);f.gripper=o.gripper_position;}}
 assert(m.phase()==ArmMotion::ON&&std::fabs(f.position[0]-3.141592653589793/3)<.001);
 assert(m.slide("gripper",100,now,f,true));
 for(int i=0;i<500&&m.busy();++i){now+=.05;auto o=m.tick(now,f,true);
  if(o.pose){assert(std::fabs(o.position[0]-f.position[0])<1e-9);f.position=o.position;}
  if(o.gripper){assert(std::fabs(o.gripper_position-f.gripper)<.00026);f.gripper=o.gripper_position;}}
 assert(m.phase()==ArmMotion::ON&&std::fabs(f.gripper-.015)<1e-6);
 assert(m.slide("rotation",-60,now,f,true));
 auto delayed=m.tick(now+100,f,true);assert(delayed.pose&&m.progress()<2);
 auto held=m.tick(now+100.1,f,false);assert(held.command==0x5A&&!held.pose&&!held.gripper&&f.torque==1);
 assert(!m.slide("rotation",0,now+100.2,f,true)); // Requires explicit On after hold.
 // Off reaches zero rotation and 80% opening before the firmware release.
 ArmMotion off;ArmFeedback rest;rest.valid=true;rest.ready=true;rest.torque=1;rest.state=0;
 rest.position={{.4,-1,.7,.3}};rest.gripper=-.01;off.tick(0,rest,true);
 assert(off.request(false,true,1,rest,true));assert(off.tick(1,rest,true).command==0xA6);
 rest.ack=1;rest.result=1;now=1.1;off.tick(now,rest,true);
 for(int i=0;i<700&&off.phase()!=ArmMotion::RELEASING;++i){
  now+=.05;auto o=off.tick(now,rest,true);if(o.pose)rest.position=o.position;if(o.gripper)rest.gripper=o.gripper_position;
 }
 assert(off.phase()==ArmMotion::RELEASING&&std::fabs(rest.position[0])<1e-6&&std::fabs(rest.gripper-.01)<1e-6);
 assert(off.tick(now+.05,rest,true).command==0xA5);
 rest.ack=2;rest.state=1;off.tick(now+2,rest,true);assert(off.phase()==ArmMotion::RELEASING&&rest.torque==1);
 rest.state=2;rest.torque=0;off.tick(now+4.2,rest,true);assert(off.phase()==ArmMotion::OFF);
}
