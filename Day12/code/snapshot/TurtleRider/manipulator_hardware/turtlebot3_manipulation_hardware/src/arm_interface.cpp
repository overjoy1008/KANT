#include "turtlebot3_manipulation_hardware/turtlebot3_manipulation_system.hpp"
#include <algorithm>
#include <cstdlib>
#include <sstream>
#include <stdexcept>

namespace robotis { namespace turtlebot3_manipulation_hardware {
namespace {
int64_t steady_ns(){return std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();}
double steady_s(){return steady_ns()/1e9;}
std::array<double,4> pose_env(const char* name,std::array<double,4> fallback){
 const char* value=std::getenv(name);if(!value)return fallback;
 std::string text(value);std::replace(text.begin(),text.end(),',',' ');std::istringstream in(text);
 for(double &number:fallback)if(!(in>>number)||!std::isfinite(number)||std::fabs(number)>3.142)throw std::runtime_error("Invalid manipulator pose setting");
 return fallback;
}
}

TurtleBot3ManipulationSystemHardware::~TurtleBot3ManipulationSystemHardware(){
 if(arm_executor_)arm_executor_->cancel();
 if(arm_thread_.joinable())arm_thread_.join();
 // OpenCR destructor only stops wheels. Never release the arm on shutdown.
}

bool TurtleBot3ManipulationSystemHardware::arm_lease_alive() const {
 return !arm_managed_ || (arm_lease_ns_.load()>0 && steady_ns()-arm_lease_ns_.load()<600000000);
}

void TurtleBot3ManipulationSystemHardware::init_arm_interface(){
 const char* rest_gripper=std::getenv("TURTLERIDER_ARM_REST_GRIPPER");
 const double rest_percent=rest_gripper?std::stod(rest_gripper):80.;
 if(!std::isfinite(rest_percent)||rest_percent<0||rest_percent>100)throw std::runtime_error("Invalid supported gripper percentage");
 arm_motion_.configure(pose_env("TURTLERIDER_ARM_NEUTRAL",{{0,-1,.7,.3}}),
                      pose_env("TURTLERIDER_ARM_REST",{{0,-2.1015536794,1.5109710761,.6273981422}}),-.01+.025*rest_percent/100.);
 arm_node_=std::make_shared<rclcpp::Node>("turtlerider_arm_hardware",rclcpp::NodeOptions().use_global_arguments(false));
 auto state_qos=rclcpp::QoS(1).reliable().transient_local();
 arm_publisher_=arm_node_->create_publisher<std_msgs::msg::String>("/turtlerider/manipulator/state",state_qos);
 auto lease_qos=rclcpp::QoS(1).reliable();lease_qos.lifespan(std::chrono::milliseconds(300));
 arm_lease_subscription_=arm_node_->create_subscription<std_msgs::msg::UInt64>("/turtlerider/manipulator/lease",lease_qos,
  [this](std_msgs::msg::UInt64::ConstSharedPtr message){
   const auto old=arm_lease_sequence_.exchange(message->data);
   if(old!=message->data)arm_lease_ns_=steady_ns();
  });
 auto accept=[this](int request,std::string &message){
  if(!arm_managed_){message="TurtleRider arm mode is not active";return false;}
  if(!arm_available_){message="Gradual torque firmware is not ready";return false;}
  if(!arm_lease_alive()){message="UI lease is unavailable; holding position";return false;}
  if(arm_busy_){message="Manipulator is transitioning";return false;}
  int empty=0;if(!arm_request_.compare_exchange_strong(empty,request)){message="Another arm request is pending";return false;}
  message="Queued; hardware state confirms completion";return true;
 };
 arm_on_service_=arm_node_->create_service<std_srvs::srv::Trigger>("/turtlerider/manipulator/on",
  [accept](std::shared_ptr<std_srvs::srv::Trigger::Request>,std::shared_ptr<std_srvs::srv::Trigger::Response> response){response->success=accept(1,response->message);});
 arm_off_service_=arm_node_->create_service<std_srvs::srv::SetBool>("/turtlerider/manipulator/off",
  [accept](std::shared_ptr<std_srvs::srv::SetBool::Request> request,std::shared_ptr<std_srvs::srv::SetBool::Response> response){
   if(!request->data){response->success=false;response->message="Confirm the fixed physical arm support first";return;}
   response->success=accept(2,response->message);
  });
 arm_hold_service_=arm_node_->create_service<std_srvs::srv::Trigger>("/turtlerider/manipulator/hold",
  [this](std::shared_ptr<std_srvs::srv::Trigger::Request>,std::shared_ptr<std_srvs::srv::Trigger::Response> response){
   arm_request_=3;response->success=true;response->message="Hold requested; no torque OFF";
  });
 arm_move_service_=arm_node_->create_service<rcl_interfaces::srv::SetParametersAtomically>("/turtlerider/manipulator/move",
  [this,accept](std::shared_ptr<rcl_interfaces::srv::SetParametersAtomically::Request> request,
                std::shared_ptr<rcl_interfaces::srv::SetParametersAtomically::Response> response){
   std::string axis;double value=0;int64_t id=-1;bool valid=request->parameters.size()==2;
   for(const auto &p:request->parameters){
    if(p.name=="move_id"&&p.value.type==2)id=p.value.integer_value;
    else if((p.name=="rotation"||p.name=="gripper")&&p.value.type==3){axis=p.name;value=p.value.double_value;}
    else valid=false;
   }
   if(!valid||id<0||axis.empty()||!std::isfinite(value)||(axis=="rotation"&&(value < -90||value>90))||(axis=="gripper"&&(value<0||value>100))){
    response->result.successful=false;response->result.reason="Invalid slider target";return;
   }
   std::lock_guard<std::mutex> guard(arm_move_mutex_);
   response->result.successful=accept(4,response->result.reason);
   if(response->result.successful){arm_move_axis_=axis;arm_move_value_=value;arm_move_id_=static_cast<uint64_t>(id);}
  });
 arm_timer_=arm_node_->create_wall_timer(std::chrono::milliseconds(100),[this](){
  std_msgs::msg::String message;{std::lock_guard<std::mutex> guard(arm_json_mutex_);message.data=arm_json_;}
  if(!message.data.empty())arm_publisher_->publish(message);
 });
 arm_executor_=std::make_shared<rclcpp::executors::SingleThreadedExecutor>();arm_executor_->add_node(arm_node_);
 arm_thread_=std::thread([this](){try { arm_executor_->spin(); } catch(const std::exception &e) { RCLCPP_ERROR(arm_node_->get_logger(),"Arm service executor stopped: %s",e.what()); }});
}

void TurtleBot3ManipulationSystemHardware::read_arm_feedback(bool joints_valid){
 const double now=steady_s();
 if(now-arm_poll_at_<.1){if(!joints_valid)arm_feedback_.valid=false;return;}
 arm_poll_at_=now;uint8_t data[16]={0};
 if(!opencr_->arm_status(data)){arm_feedback_.valid=false;arm_available_=false;return;}
 arm_protocol_=uint32_t(data[0])|(uint32_t(data[1])<<8)|(uint32_t(data[2])<<16)|(uint32_t(data[3])<<24);
 arm_feedback_.valid=joints_valid&&arm_protocol_==0x345A314A;
 arm_feedback_.ready=data[8]==1;arm_feedback_.state=data[11];arm_feedback_.progress=data[12];
 arm_feedback_.ack=data[14];arm_feedback_.result=data[15];
 arm_feedback_.torque=arm_feedback_.valid?opencr_->get_data<uint8_t>(199,1):-1;
 arm_feedback_.position=opencr_->get_joint_positions();arm_feedback_at_=now;
 arm_feedback_.gripper=opencr_->get_gripper_position();
 arm_available_=arm_feedback_.valid&&arm_feedback_.ready;
}

void TurtleBot3ManipulationSystemHardware::update_arm_control(){
 const double now=steady_s();const bool lease=arm_lease_alive();
 if(arm_protocol_==0x345A314A&&lease&&now-arm_lease_sent_at_>=.2){
  arm_lease_sent_at_=now;++arm_lease_byte_;opencr_->arm_write(413,arm_lease_byte_);
 }
 if(now-arm_feedback_at_>.35)arm_feedback_.valid=false;
 const int request=arm_request_.exchange(0);
 if(request==3)arm_motion_.hold(arm_feedback_);
 else if(request==1||request==2)arm_motion_.request(request==1,request==2,now,arm_feedback_,lease);
 else if(request==4){
  std::lock_guard<std::mutex> guard(arm_move_mutex_);arm_reported_move_id_=arm_move_id_;
  if(!arm_motion_.slide(arm_move_axis_,arm_move_value_,now,arm_feedback_,lease))arm_motion_.hold(arm_feedback_,"On 상태에서 정지 후 슬라이더를 조절하세요.");
 }
 if(arm_managed_){
  const auto output=arm_motion_.tick(now,arm_feedback_,lease);
  if(output.command>=0&&!opencr_->arm_write(410,static_cast<uint8_t>(output.command)))arm_motion_.hold(arm_feedback_,"모터 통신 확인 · 자세 유지");
  if(output.pose&&arm_feedback_.valid&&arm_feedback_.state==0){
   if(!opencr_->set_joint_positions(std::vector<double>(output.position.begin(),output.position.end())))arm_motion_.hold(arm_feedback_,"자세 명령 확인 · 토크 유지");
  }
  if(output.gripper&&arm_feedback_.valid&&arm_feedback_.state==0){
   if(!opencr_->set_gripper_position(output.gripper_position))arm_motion_.hold(arm_feedback_,"집게 통신 확인 · 토크 유지");
  }
 }
 arm_busy_=arm_motion_.busy();publish_arm_state();
}

void TurtleBot3ManipulationSystemHardware::publish_arm_state(){
 std::ostringstream out;
 const std::string phase=arm_managed_?arm_motion_.name():(arm_feedback_.torque==0?"off":"holding");
 out<<"{\"protocol\":"<<arm_protocol_<<",\"managed\":"<<(arm_managed_?"true":"false")
    <<",\"valid\":"<<(arm_feedback_.valid?"true":"false")<<",\"ready\":"<<(arm_feedback_.ready?"true":"false")
    <<",\"phase\":\""<<phase<<"\",\"progress\":"<<arm_motion_.progress()<<",\"torque\":";
 if(arm_feedback_.valid)out<<arm_feedback_.torque;else out<<"null";
 out<<",\"lease_alive\":"<<(arm_lease_alive()?"true":"false")<<",\"error\":\""<<arm_motion_.error()<<"\"}";
 std::string state=out.str();state.pop_back();
 std::ostringstream sliders;
 sliders<<",\"sliders\":true,\"move_id\":"<<arm_reported_move_id_
        <<",\"rotation\":"<<arm_feedback_.position[0]*180./3.141592653589793
        <<",\"gripper\":"<<std::fmax(0.,std::fmin(100.,(arm_feedback_.gripper+.01)/.025*100.))<<"}";
 std::lock_guard<std::mutex> guard(arm_json_mutex_);arm_json_=state+sliders.str();
}

bool TurtleBot3ManipulationSystemHardware::legacy_arm_enable(){
 const double started=steady_s();
 opencr_->arm_write(413,++arm_lease_byte_);
 if(!opencr_->arm_write(410,0xA6))return false;
 while(steady_s()-started<7){
  opencr_->send_heartbeat(heartbeat_++);opencr_->arm_write(413,++arm_lease_byte_);
  const bool ok=opencr_->read_all();read_arm_feedback(ok);
  if(arm_feedback_.valid&&arm_feedback_.state==0&&arm_feedback_.torque==1)return true;
  std::this_thread::sleep_for(std::chrono::milliseconds(100));
 }
 opencr_->arm_write(410,0x5A);return false;
}
} }
