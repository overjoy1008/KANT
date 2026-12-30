#include <chrono>
#include <memory>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/float64.hpp"

class CameraNode : public rclcpp::Node {
public:
  CameraNode() : Node("camera_node") {
    publisher_ = create_publisher<std_msgs::msg::Float64>("camera/confidence", 10);
    timer_ = create_wall_timer(std::chrono::seconds(1), [this]() {
      // 실습용 입력값을 번갈아 발행한다.
      std_msgs::msg::Float64 sample;
      sample.data = high_ ? 0.8 : 0.6;
      publisher_->publish(sample);
      high_ = !high_;
    });
  }

private:
  bool high_ = false;
  rclcpp::Publisher<std_msgs::msg::Float64>::SharedPtr publisher_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char **argv) {
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<CameraNode>());
  rclcpp::shutdown();
  return 0;
}
