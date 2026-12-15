#pragma once
#include <stdint.h>

class ArmTorqueBus {
 public:
  virtual ~ArmTorqueBus() {}
  virtual bool sample(int32_t positions[5], uint16_t limits[5], uint16_t applied[5], bool torque[5]) = 0;
  virtual bool hold() = 0;
  virtual bool caps(const uint16_t values[5]) = 0;
  virtual bool torque(bool enabled) = 0;
};

// MCU-local torque transitions. No network callback is allowed to drop torque.
class ArmTorque {
 public:
  enum State { ON=0, RELEASING=1, OFF=2, FAULT=3, ENGAGING=4, LOCKED=5 };
  explicit ArmTorque(ArmTorqueBus &bus):bus_(bus) {}
  State state() const { return state_; }
  uint8_t progress() const { return progress_; }
  bool mayMove() const { return state_==ON && leaseLive(now_); }
  bool leaseLive(uint32_t now) const { return lease_seen_ && uint32_t(now-lease_at_)<=1200; }
  void lease(uint32_t now) { lease_seen_=true;lease_at_=now; }

  bool initialize(uint32_t now) {
    now_=now;bool enabled[5];int32_t pos[5];
    if (!bus_.sample(pos,full_,caps_,enabled)) return fail();
    bool all_on=true,all_off=true;
    for(int i=0;i<5;++i){all_on&=enabled[i];all_off&=!enabled[i];}
    if(all_off){state_=OFF;return true;}
    if(!all_on)return fail();
    if(!bus_.hold())return fail();
    state_=LOCKED;return true;
  }

  bool enable(uint32_t now) {
    now_=now;
    if(!leaseLive(now))return false;
    bool enabled[5];int32_t pos[5];uint16_t full[5],applied[5];
    if(!bus_.sample(pos,full,applied,enabled)||!bus_.hold())return fail();
    bool all_off=true;for(int i=0;i<5;++i){all_off&=!enabled[i];full_[i]=full[i];}
    if(all_off){for(int i=0;i<5;++i)caps_[i]=0;
      if(!bus_.caps(caps_)||!bus_.torque(true))return fail();}
    else {for(int i=0;i<5;++i){if(!enabled[i])return fail();caps_[i]=applied[i];}}
    return beginEngage(now,false);
  }

  bool release(uint32_t now) {
    now_=now;
    if(!leaseLive(now)||state_!=ON)return false;
    bool enabled[5];uint16_t limits[5],applied[5];
    if(!bus_.sample(release_pose_,limits,applied,enabled)||!bus_.hold())return fail();
    for(int i=0;i<5;++i){if(!enabled[i])return fail();start_caps_[i]=caps_[i]=applied[i];}
    state_=RELEASING;start_=now;last_=now;ramp_elapsed_=0;progress_=0;return true;
  }

  bool hold(uint32_t now) {
    now_=now;
    if(state_==OFF)return true; // A lost connection never wakes a released arm.
    if(!bus_.hold())return fail();
    if(state_==RELEASING||state_==ENGAGING)return beginEngage(now,true);
    state_=LOCKED;progress_=0;return true;
  }

  void tick(uint32_t now) {
    now_=now;
    if(state_!=OFF && state_!=LOCKED && state_!=FAULT && !(state_==ENGAGING && lock_after_engage_) && !leaseLive(now)) {
      hold(now);return;
    }
    if((state_!=RELEASING&&state_!=ENGAGING)||uint32_t(now-last_)<50)return;
    uint32_t dt=uint32_t(now-last_);last_=now;
    // A stalled scheduler must not catch up by dropping the cap in one jump.
    if(dt>100)dt=100;
    ramp_elapsed_+=dt;if(ramp_elapsed_>4000)ramp_elapsed_=4000;
    const uint32_t elapsed=ramp_elapsed_;
    if(state_==RELEASING) {
      bool enabled[5];int32_t pos[5];uint16_t limits[5],applied[5];
      if(!bus_.sample(pos,limits,applied,enabled)){fail();return;}
      for(int i=0;i<4;++i)if(pos[i]-release_pose_[i]>34 || release_pose_[i]-pos[i]>34){hold(now);return;}
    }
    uint16_t next[5];
    for(int i=0;i<5;++i)next[i]=state_==RELEASING ? uint32_t(start_caps_[i])*(4000-elapsed)/4000
      : start_caps_[i]+uint32_t(full_[i]-start_caps_[i])*elapsed/4000;
    if(!bus_.caps(next)){fail();return;}
    for(int i=0;i<5;++i)caps_[i]=next[i];
    progress_=elapsed/40;
    if(elapsed==4000) {
      if(state_==RELEASING) {
        // Recheck the lease after all bus operations; OFF requires explicit intent.
        if(!leaseLive(now)){hold(now);return;}
        if(!bus_.torque(false)){fail();return;}
        state_=OFF;
        bus_.caps(full_); // Harmless while OFF; next enable first sets zero caps.
        for(int i=0;i<5;++i)caps_[i]=full_[i];
      } else state_=lock_after_engage_?LOCKED:ON;
    }
  }

 private:
  bool beginEngage(uint32_t now,bool locked) {
    for(int i=0;i<5;++i){if(caps_[i]>full_[i])caps_[i]=full_[i];start_caps_[i]=caps_[i];}
    state_=ENGAGING;lock_after_engage_=locked;start_=now;last_=now;ramp_elapsed_=0;progress_=0;return true;
  }
  bool fail(){state_=FAULT;return false;} // Preserve existing torque/caps on every error.
  ArmTorqueBus &bus_;
  State state_=OFF;uint8_t progress_=0;
  uint16_t full_[5]={885,885,885,885,885},caps_[5]={885,885,885,885,885},start_caps_[5]={0};
  int32_t release_pose_[5]={0};
  uint32_t now_=0,start_=0,last_=0,lease_at_=0,ramp_elapsed_=0;
  bool lease_seen_=false,lock_after_engage_=false;
};
