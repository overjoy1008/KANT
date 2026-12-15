#include "../manipulator_firmware/ArmMotion.h"
#include <cassert>
int main(){
 ArmMotion m;ArmFeedback f;f.valid=true;f.ready=true;f.torque=0;f.state=2;
 m.tick(0,f,false);assert(m.phase()==ArmMotion::OFF);
 assert(!m.request(true,false,1,f,false));assert(!m.request(false,false,1,f,true));
 assert(m.request(true,false,1,f,true));auto o=m.tick(1,f,true);assert(o.command==0xA6&&!o.pose);
 f.ack=1;f.result=1;f.state=4;f.torque=1;m.tick(1.1,f,true);
 f.state=0;m.tick(5.1,f,true);assert(m.phase()==ArmMotion::MOVING_ON);
 o=m.tick(6,f,false);assert(o.command==0x5A&&!o.pose&&m.phase()==ArmMotion::HOLDING);
 f.ack=2;m.tick(6.1,f,false);o=m.tick(20,f,true);assert(!o.pose&&o.command<0); // No auto resume.
 // An explicit Off still requires support even after reconnection.
 assert(!m.request(false,false,21,f,true));assert(m.request(false,true,21,f,true));
 o=m.tick(21,f,true);assert(o.command==0xA6);f.ack=3;m.tick(21.1,f,true);
 assert(m.phase()==ArmMotion::MOVING_OFF);o=m.tick(22,f,false);
 assert(o.command==0x5A&&!o.pose&&m.phase()==ArmMotion::HOLDING);
 // A slow robot-side scheduler must not jump to a later trajectory point.
 ArmMotion bounded;ArmFeedback live;live.valid=true;live.ready=true;live.torque=0;live.state=2;
 bounded.tick(0,live,true);assert(bounded.request(true,false,1,live,true));bounded.tick(1,live,true);
 live.ack=1;live.result=1;live.torque=1;live.state=0;bounded.tick(5,live,true);
 auto first=bounded.tick(5.02,live,true);auto delayed=bounded.tick(100,live,true);
 assert(first.pose&&delayed.pose&&std::fabs(delayed.position[1]-first.position[1])<.001);
 // An unacknowledged transition is cancelled with HOLD, never retried as OFF.
 ArmMotion timeout;ArmFeedback missing;missing.valid=true;missing.ready=true;
 missing.torque=0;missing.state=2;timeout.tick(0,missing,true);
 assert(timeout.request(true,false,1,missing,true));assert(timeout.tick(1,missing,true).command==0xA6);
 timeout.tick(3.1,missing,true);assert(timeout.phase()==ArmMotion::ERROR);
 assert(timeout.tick(3.2,missing,true).command==0x5A);
}
