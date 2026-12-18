#!/usr/bin/env bash
# 34쪽의 세 명령을 각각 터미널에서 실행한다.
set -eo pipefail
cd -- "$(dirname -- "$0")"
if (( $# > 1 )) || [[ $# == 1 && $1 != --left ]]; then
    echo "사용법: bash run_sensor.sh [--left]" >&2
    exit 2
fi

source /opt/ros/jazzy/setup.bash
unset ROS_STATIC_PEERS ROS_LOCALHOST_ONLY ROS_DISCOVERY_SERVER
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST ROS_DOMAIN_ID=51
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp RCUTILS_CONSOLE_OUTPUT_FORMAT='{message}'

# Sim을 새로 만들면 /reset이 호출되므로 열려 있는 그림을 보호한다.
nodes="$(ros2 node list --no-daemon --spin-time 1.5)"
if grep -Eq '^/(turtlesim|sensor|teleop_turtle)$' <<< "$nodes"; then
    echo "기존 실습 창을 유지합니다. 새로 시작하려면 34쪽 터미널 세 개를 먼저 종료하세요."
    exit 0
fi

open_lesson_terminal() {
    local title="$1"
    shift
    gnome-terminal --window --title="Day15 · 34쪽 · $title" --geometry=88x13 \
        --working-directory="$PWD" -- bash -c '
        echo "노트북 전용 · ROS_DOMAIN_ID=$ROS_DOMAIN_ID · $ROS_AUTOMATIC_DISCOVERY_RANGE"
        echo "$ cd $PWD"
        echo "$ $*"
        exec "$@"
    ' bash "$@"
}

open_lesson_terminal "1. turtlesim" ros2 run turtlesim turtlesim_node
open_lesson_terminal "2. my_sensor.py" /usr/bin/python3 my_sensor.py "$@"
sleep 1.5
open_lesson_terminal "3. 방향키 조종" ros2 run turtlesim turtle_teleop_key
