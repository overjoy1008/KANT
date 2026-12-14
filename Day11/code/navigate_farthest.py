"""Plan to recorded route points and optionally navigate to the farthest valid one."""

import argparse
import json
import math
from pathlib import Path
import time

from action_msgs.msg import GoalStatus
from action_msgs.srv import CancelGoal
from geometry_msgs.msg import PoseStamped
from nav2_msgs.action import ComputePathToPose, NavigateToPose
import rclpy
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.signals import SignalHandlerOptions
from sensor_msgs.msg import LaserScan
import yaml


class RouteNavigator(Node):
    def __init__(self):
        super().__init__("recorded_route_navigator")
        self.planner = ActionClient(self, ComputePathToPose, "/compute_path_to_pose")
        self.navigator = ActionClient(self, NavigateToPose, "/navigate_to_pose")
        self.scan_received = None
        self.scan_stamp = None
        self.active_goal = None
        self.goal_sent = False
        self.cancel_client = self.create_client(CancelGoal, "/navigate_to_pose/_action/cancel_goal")
        self.last_feedback = 0.0
        self.path_feedback_received = False
        self.create_subscription(LaserScan, "/scan", self.receive_scan, qos_profile_sensor_data)

    def receive_scan(self, message):
        self.scan_received = time.monotonic()
        self.scan_stamp = message.header.stamp.sec + message.header.stamp.nanosec * 1e-9

    def wait(self, future, timeout=8):
        rclpy.spin_until_future_complete(self, future, timeout_sec=timeout)
        if not future.done():
            raise TimeoutError("ROS action response timed out")
        return future.result()

    def pose(self, point):
        pose = PoseStamped()
        pose.header.frame_id = "map"
        pose.header.stamp = self.get_clock().now().to_msg()
        pose.pose.position.x = float(point["x"])
        pose.pose.position.y = float(point["y"])
        pose.pose.orientation.z = math.sin(point["yaw"] / 2)
        pose.pose.orientation.w = math.cos(point["yaw"] / 2)
        return pose

    def choose(self, recording):
        if not self.planner.wait_for_server(timeout_sec=10):
            raise RuntimeError("Nav2 planner is not ready")
        route = recording["optimized_route"] or recording["route"]
        current = recording["pose"]
        visited = set()
        best = None
        checked = 0
        for point in route:
            cell = (math.floor(point["x"] / 0.15), math.floor(point["y"] / 0.15))
            if cell in visited:
                continue
            visited.add(cell)
            if math.hypot(point["x"] - current["x"], point["y"] - current["y"]) < 0.5:
                continue
            request = ComputePathToPose.Goal()
            request.goal = self.pose(point)
            request.planner_id = "GridBased"
            request.use_start = False
            handle = self.wait(self.planner.send_goal_async(request))
            if not handle.accepted:
                continue
            result_future = handle.get_result_async()
            try:
                response = self.wait(result_future)
            except TimeoutError:
                self.wait(handle.cancel_goal_async())
                raise
            checked += 1
            if response.status != GoalStatus.STATUS_SUCCEEDED or response.result.error_code:
                continue
            path = response.result.path.poses
            if not path:
                continue
            endpoint = path[-1].pose.position
            if math.hypot(endpoint.x - point["x"], endpoint.y - point["y"]) > 0.15:
                continue
            distance = sum(
                math.hypot(b.pose.position.x - a.pose.position.x, b.pose.position.y - a.pose.position.y)
                for a, b in zip(path, path[1:])
            )
            if best is None or distance > best["planned_distance"]:
                best = {"pose": point, "planned_distance": distance}
        if best is None:
            raise RuntimeError("No recorded route point has a valid path at least 0.5 m away")
        best["candidates_checked"] = checked
        return best

    def feedback(self, message):
        if time.monotonic() - self.last_feedback >= 3:
            distance = message.feedback.distance_remaining
            self.path_feedback_received |= distance > 0
            print(
                f"Remaining {distance:.2f} m" if self.path_feedback_received else "Waiting for path feedback",
                "; recoveries", message.feedback.number_of_recoveries,
                flush=True,
            )
            self.last_feedback = time.monotonic()

    def cancel(self):
        if self.active_goal is not None:
            self.wait(self.active_goal.cancel_goal_async(), timeout=5)
            self.active_goal = None
        elif self.goal_sent and self.cancel_client.wait_for_service(timeout_sec=2):
            self.wait(self.cancel_client.call_async(CancelGoal.Request()), timeout=5)
        self.goal_sent = False

    def execute(self, selected):
        if not self.navigator.wait_for_server(timeout_sec=10):
            raise RuntimeError("Nav2 navigator is not ready")
        deadline = time.monotonic() + 5
        while self.scan_received is None and time.monotonic() < deadline:
            rclpy.spin_once(self, timeout_sec=0.1)
        if self.scan_received is None or abs(time.time() - self.scan_stamp) > 1:
            raise RuntimeError("Fresh LiDAR data is required before navigation")
        request = NavigateToPose.Goal()
        request.pose = self.pose(selected["pose"])
        self.goal_sent = True
        self.active_goal = self.wait(
            self.navigator.send_goal_async(request, feedback_callback=self.feedback)
        )
        if not self.active_goal.accepted:
            self.active_goal = None
            self.goal_sent = False
            raise RuntimeError("Navigation goal was rejected")
        future = self.active_goal.get_result_async()
        deadline = time.monotonic() + 180
        while not future.done():
            rclpy.spin_once(self, timeout_sec=0.1)
            if time.monotonic() - self.scan_received > 1.5 or abs(time.time() - self.scan_stamp) > 1.5:
                self.cancel()
                raise RuntimeError("Navigation canceled because LiDAR updates stopped")
            if time.monotonic() > deadline:
                self.cancel()
                raise TimeoutError("Navigation exceeded 180 seconds")
        response = future.result()
        self.active_goal = None
        self.goal_sent = False
        return {
            **selected,
            "status": response.status,
            "error_code": response.result.error_code,
            "error_message": response.result.error_msg,
            "succeeded": response.status == GoalStatus.STATUS_SUCCEEDED,
            "finished_at": time.time(),
        }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prefix", required=True)
    parser.add_argument("--execute", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--retry-goal", action="store_true", help="Reuse the saved target after an interrupted attempt")
    mode.add_argument("--return-to-start", action="store_true", help="Return to the pose recorded when mapping ended")
    args = parser.parse_args()
    prefix = Path(args.prefix).expanduser().resolve()
    recording = json.loads(Path(str(prefix) + "_recording.json").read_text())
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = RouteNavigator()
    try:
        goal_file = Path(str(prefix) + ("_return_goal.yaml" if args.return_to_start else "_goal.yaml"))
        if args.return_to_start:
            selected = {"pose": recording["pose"], "destination": "mapping_stop_pose"}
        else:
            selected = yaml.safe_load(goal_file.read_text()) if args.retry_goal else node.choose(recording)
        goal_file.write_text(yaml.safe_dump(selected))
        label = "Return target" if args.return_to_start else "Reusing saved target" if args.retry_goal else "Selected recorded target"
        print(label, selected, flush=True)
        if args.execute:
            result = node.execute(selected)
            result_suffix = "_return_result.json" if args.return_to_start else "_navigation_result.json"
            Path(str(prefix) + result_suffix).write_text(json.dumps(result))
            print(json.dumps(result), flush=True)
            if not result["succeeded"]:
                print("Navigation stopped before arrival; check the Nav2 log for the reported error code.", flush=True)
                return 1
        return 0
    except KeyboardInterrupt:
        node.cancel()
        return 130
    except Exception:
        node.cancel()
        raise
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
