#include <chrono>
#include <cmath>
#include <memory>
#include <stdexcept>

#include "my_interfaces/msg/detection.hpp"
#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/float64.hpp"

class ControlNode : public rclcpp::Node {
public:
  ControlNode() : Node("control_node") {
    const double rate = declare_parameter<double>("publish_rate", 10.0);
    const double max_speed = declare_parameter<double>("max_speed", 1.0);
    if (!std::isfinite(rate) || rate <= 0.0 || rate > 1000.0) {
      throw std::invalid_argument("publish_rate must be in (0, 1000] Hz");
    }
    publisher_ = create_publisher<std_msgs::msg::Float64>("simulated_speed", 10);
    subscription_ = create_subscription<my_interfaces::msg::Detection>(
        "detection", 10,
        [this, max_speed](const my_interfaces::msg::Detection &result) {
          speed_.data = result.detected ? max_speed : 0.0;
          RCLCPP_INFO(get_logger(), "simulated_speed=%.1f", speed_.data);
        });
    timer_ = create_wall_timer(std::chrono::duration<double>(1.0 / rate),
                               [this]() { publisher_->publish(speed_); });
  }

private:
  std_msgs::msg::Float64 speed_;
  rclcpp::Subscription<my_interfaces::msg::Detection>::SharedPtr subscription_;
  rclcpp::Publisher<std_msgs::msg::Float64>::SharedPtr publisher_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char **argv) {
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<ControlNode>());
  rclcpp::shutdown();
  return 0;
}
