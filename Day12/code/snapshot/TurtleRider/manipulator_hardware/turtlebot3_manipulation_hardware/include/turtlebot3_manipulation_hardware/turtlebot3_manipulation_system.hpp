// Copyright 2022 ROBOTIS CO., LTD.
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.
//
// Author: Darby Lim

#ifndef TURTLEBOT3_MANIPULATION_HARDWARE__TURTLEBOT3_MANIPULATION_SYSTEM_HPP_
#define TURTLEBOT3_MANIPULATION_HARDWARE__TURTLEBOT3_MANIPULATION_SYSTEM_HPP_

#include <memory>
#include <atomic>
#include <chrono>
#include <mutex>
#include <thread>
#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/string.hpp"
#include "std_msgs/msg/u_int64.hpp"
#include "std_srvs/srv/trigger.hpp"
#include "std_srvs/srv/set_bool.hpp"
#include "rcl_interfaces/srv/set_parameters_atomically.hpp"
#include "turtlebot3_manipulation_hardware/ArmMotion.h"
#include <string>
#include <vector>

#include "hardware_interface/handle.hpp"
#include "hardware_interface/hardware_info.hpp"
#include "hardware_interface/system_interface.hpp"
#include "hardware_interface/types/hardware_interface_return_values.hpp"
#include "rclcpp/clock.hpp"
#include "rclcpp/duration.hpp"
#include "rclcpp/macros.hpp"
#include "rclcpp/time.hpp"
#include "rclcpp_lifecycle/node_interfaces/lifecycle_node_interface.hpp"
#include "rclcpp_lifecycle/state.hpp"

#include "turtlebot3_manipulation_hardware/opencr.hpp"
#include "turtlebot3_manipulation_hardware/visibility_control.h"

namespace robotis
{
namespace turtlebot3_manipulation_hardware
{
class TurtleBot3ManipulationSystemHardware
  : public hardware_interface::SystemInterface
{
public:
  RCLCPP_SHARED_PTR_DEFINITIONS(TurtleBot3ManipulationSystemHardware);
  ~TurtleBot3ManipulationSystemHardware() override;

  TURTLEBOT3_MANIPULATION_HARDWARE_PUBLIC
  hardware_interface::CallbackReturn on_init(
    const hardware_interface::HardwareInfo & info) override;

  TURTLEBOT3_MANIPULATION_HARDWARE_PUBLIC
  std::vector<hardware_interface::StateInterface> export_state_interfaces() override;

  TURTLEBOT3_MANIPULATION_HARDWARE_PUBLIC
  std::vector<hardware_interface::CommandInterface> export_command_interfaces() override;

  TURTLEBOT3_MANIPULATION_HARDWARE_PUBLIC
  hardware_interface::CallbackReturn on_activate(
    const rclcpp_lifecycle::State & previous_state) override;

  TURTLEBOT3_MANIPULATION_HARDWARE_PUBLIC
  hardware_interface::CallbackReturn on_deactivate(
    const rclcpp_lifecycle::State & previous_state) override;

  TURTLEBOT3_MANIPULATION_HARDWARE_PUBLIC
  hardware_interface::return_type read(
    const rclcpp::Time & time, const rclcpp::Duration & period) override;

  TURTLEBOT3_MANIPULATION_HARDWARE_PUBLIC
  hardware_interface::return_type write(
    const rclcpp::Time & time, const rclcpp::Duration & period) override;

private:
  void init_arm_interface();
  void read_arm_feedback(bool joints_valid);
  void update_arm_control();
  void publish_arm_state();
  bool arm_lease_alive() const;
  bool legacy_arm_enable();
  bool arm_managed_ = false;
  uint32_t arm_protocol_ = 0;
  ArmFeedback arm_feedback_;
  ArmMotion arm_motion_;
  double arm_feedback_at_ = 0, arm_poll_at_ = 0, arm_lease_sent_at_ = 0;
  uint8_t arm_lease_byte_ = 0;
  std::atomic<int> arm_request_{0};
  std::atomic<bool> arm_available_{false},arm_busy_{false};
  std::atomic<uint64_t> arm_lease_sequence_{0};
  std::atomic<int64_t> arm_lease_ns_{0};
  std::mutex arm_json_mutex_;
  std::mutex arm_move_mutex_;
  std::string arm_move_axis_;
  double arm_move_value_=0;
  uint64_t arm_move_id_=0,arm_reported_move_id_=0;
  std::string arm_json_;
  rclcpp::Node::SharedPtr arm_node_;
  std::shared_ptr<rclcpp::executors::SingleThreadedExecutor> arm_executor_;
  std::thread arm_thread_;
  rclcpp::Publisher<std_msgs::msg::String>::SharedPtr arm_publisher_;
  rclcpp::Subscription<std_msgs::msg::UInt64>::SharedPtr arm_lease_subscription_;
  rclcpp::Service<std_srvs::srv::Trigger>::SharedPtr arm_on_service_,arm_hold_service_;
  rclcpp::Service<std_srvs::srv::SetBool>::SharedPtr arm_off_service_;
  rclcpp::Service<rcl_interfaces::srv::SetParametersAtomically>::SharedPtr arm_move_service_;
  rclcpp::TimerBase::SharedPtr arm_timer_;
  uint8_t id_;
  std::string usb_port_;
  uint32_t baud_rate_;
  uint8_t heartbeat_;

  std::array<int32_t, 4> joints_acceleration_;
  std::array<int32_t, 4> joints_velocity_;

  int32_t gripper_acceleration_;
  int32_t gripper_velocity_;

  std::unique_ptr<OpenCR> opencr_;

  std::vector<double> dxl_wheel_commands_;
  std::vector<double> dxl_joint_commands_;
  std::vector<double> dxl_gripper_commands_;

  std::vector<double> dxl_positions_;
  std::vector<double> dxl_velocities_;

  std::vector<double> opencr_sensor_states_;
};
}  // namespace turtlebot3_manipulation_hardware
}  // namespace robotis
#endif  // TURTLEBOT3_MANIPULATION_HARDWARE__TURTLEBOT3_MANIPULATION_SYSTEM_HPP_

