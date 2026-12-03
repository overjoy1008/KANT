#!/bin/bash

TEAM=2
NAME="park"
TURTLE="t${TEAM}_${NAME}_blue"

export ROS_DOMAIN_ID=50

# 거북이 생성
ros2 service call /spawn turtlesim/srv/Spawn \
"{x: 8.2, y: 12.2, theta: 0.0, name: '$TURTLE'}"

# 펜 색상 파란색으로 설정
ros2 service call /$TURTLE/set_pen turtlesim/srv/SetPen \
"{r: 0, g: 0, b: 255, width: 30, off: 0}"

# 이동 함수
move() {
    ros2 service call /$TURTLE/teleport_absolute \
    turtlesim/srv/TeleportAbsolute \
    "{x: $1, y: $2, theta: 0.0}" > /dev/null
}

# 좌우 반복 이동
for y in $(seq 12.2 0.4 19.8)
do
    move 8.2 "$y"
    move 13.8 "$y"
done

# 거북이 제거
ros2 service call /kill turtlesim/srv/Kill \
"{name: '$TURTLE'}"

echo "TEAM 2 - Blue Area Complete!"

