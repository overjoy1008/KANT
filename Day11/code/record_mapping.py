"""Keep the latest SLAM map, robot pose, and actually traversed trajectory."""

import argparse
import json
import math
from pathlib import Path
import time

import rclpy
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from rclpy.time import Time
from cartographer_ros_msgs.srv import TrajectoryQuery
from nav_msgs.msg import OccupancyGrid, Odometry
from sensor_msgs.msg import LaserScan
from tf2_ros import Buffer, TransformException, TransformListener
import yaml


def coordinates(position, orientation):
    yaw = math.atan2(
        2 * (orientation.w * orientation.z + orientation.x * orientation.y),
        1 - 2 * (orientation.y * orientation.y + orientation.z * orientation.z),
    )
    return {"x": position.x, "y": position.y, "yaw": yaw}


def write_atomic(path, text):
    temporary = Path(str(path) + ".tmp")
    temporary.write_text(text)
    temporary.replace(path)


class MappingRecorder(Node):
    def __init__(self, prefix):
        super().__init__("mapping_route_recorder")
        self.prefix = prefix
        self.last_map = None
        self.last_pose = None
        self.route = []
        self.optimized_route = []
        self.scan_stamp = None
        self.scan_received = None
        self.velocity = None
        self.query = None
        self.buffer = Buffer()
        self.listener = TransformListener(self.buffer, self)
        map_qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.snapshot = self.create_publisher(OccupancyGrid, "/mapping_snapshot", map_qos)
        self.create_subscription(OccupancyGrid, "/map", self.receive_map, map_qos)
        self.create_subscription(LaserScan, "/scan", self.receive_scan, qos_profile_sensor_data)
        self.create_subscription(Odometry, "/odom", self.receive_odom, qos_profile_sensor_data)
        self.trajectory = self.create_client(TrajectoryQuery, "/trajectory_query")
        self.base_config = yaml.safe_load(
            (Path.home() / "turtlebot3_ws/install/turtlebot3_navigation2/share/"
             "turtlebot3_navigation2/param/waffle_pi.yaml").read_text()
        )
        self.create_timer(1.0, self.record)
        self.create_timer(2.0, self.query_trajectory)

    def receive_map(self, message):
        self.last_map = message

    def receive_scan(self, message):
        self.scan_stamp = message.header.stamp.sec + message.header.stamp.nanosec * 1e-9
        self.scan_received = time.monotonic()

    def receive_odom(self, message):
        self.velocity = {
            "linear": message.twist.twist.linear.x,
            "angular": message.twist.twist.angular.z,
        }

    def query_trajectory(self):
        if not self.trajectory.service_is_ready() or self.query is not None:
            return
        self.query = self.trajectory.call_async(TrajectoryQuery.Request(trajectory_id=0))
        self.query.add_done_callback(self.receive_trajectory)

    def receive_trajectory(self, future):
        self.query = None
        if future.cancelled() or future.exception() is not None:
            return
        response = future.result()
        if response is not None and response.status.code == 0:
            self.optimized_route = [
                coordinates(pose.pose.position, pose.pose.orientation)
                for pose in response.trajectory
            ]

    def record(self):
        if self.last_map is not None:
            self.snapshot.publish(self.last_map)
        try:
            transform = self.buffer.lookup_transform("map", "base_footprint", Time()).transform
        except TransformException:
            return
        self.last_pose = coordinates(transform.translation, transform.rotation)
        if not self.route or math.hypot(
            self.last_pose["x"] - self.route[-1]["x"],
            self.last_pose["y"] - self.route[-1]["y"],
        ) >= 0.1:
            self.route.append(self.last_pose.copy())
            print("Recorded route points:", len(self.route), flush=True)
        if self.last_map is None:
            return
        self.base_config["map_server"]["ros__parameters"]["yaml_filename"] = str(
            self.prefix.with_suffix(".yaml")
        )
        amcl = self.base_config["amcl"]["ros__parameters"]
        amcl["set_initial_pose"] = True
        amcl["initial_pose"] = {**self.last_pose, "z": 0.0}
        write_atomic(
            Path(str(self.prefix) + "_nav2.yaml"),
            yaml.safe_dump(self.base_config, sort_keys=False),
        )
        state = {
            "pose": self.last_pose,
            "route": self.route,
            "optimized_route": self.optimized_route,
            "velocity": self.velocity,
            "scan_receive_age": None if self.scan_received is None else time.monotonic() - self.scan_received,
            "scan_header_age": None if self.scan_stamp is None else time.time() - self.scan_stamp,
            "map_width": self.last_map.info.width,
            "map_height": self.last_map.info.height,
            "recorded_at": time.time(),
        }
        write_atomic(Path(str(self.prefix) + "_recording.json"), json.dumps(state))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prefix", required=True)
    args = parser.parse_args()
    prefix = Path(args.prefix).expanduser().resolve()
    prefix.parent.mkdir(parents=True, exist_ok=True)
    rclpy.init()
    recorder = MappingRecorder(prefix)
    try:
        rclpy.spin(recorder)
    except KeyboardInterrupt:
        pass
    finally:
        recorder.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
