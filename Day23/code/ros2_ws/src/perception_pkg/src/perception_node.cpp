#include <memory>

#include "my_interfaces/msg/detection.hpp"
#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/float64.hpp"

class PerceptionNode : public rclcpp::Node {
public:
  PerceptionNode() : Node("perception_node") {
    declare_parameter<double>("min_confidence", 0.5);
    publisher_ = create_publisher<my_interfaces::msg::Detection>("detection", 10);
    subscription_ = create_subscription<std_msgs::msg::Float64>(
        "camera/confidence", 10,
        [this](const std_msgs::msg::Float64 &sample) {
          const double threshold = get_parameter("min_confidence").as_double();
          my_interfaces::msg::Detection result;
          result.confidence = sample.data;
          result.detected = sample.data >= threshold;
          publisher_->publish(result);
          RCLCPP_INFO(get_logger(), "confidence=%.1f threshold=%.1f detected=%s",
                      result.confidence, threshold, result.detected ? "true" : "false");
        });
  }

private:
  rclcpp::Subscription<std_msgs::msg::Float64>::SharedPtr subscription_;
  rclcpp::Publisher<my_interfaces::msg::Detection>::SharedPtr publisher_;
};

int main(int argc, char **argv) {
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<PerceptionNode>());
  rclcpp::shutdown();
  return 0;
}
