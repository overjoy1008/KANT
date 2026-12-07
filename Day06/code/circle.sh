#!/usr/bin/env bash

export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-41}"
exec ros2 topic pub --rate 1 /turtle1/cmd_vel geometry_msgs/msg/Twist "{linear: {x: 2.0}, angular: {z: 2.0}}"
