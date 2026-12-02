#!/usr/bin/env bash
# 거북이 그림 스크립트
# 1) 다른 터미널에서 먼저 켭니다:  ros2 run turtlesim turtlesim_node
# 2) 이 파일을 실행합니다:          ./turtle_art.sh

T=turtle1    # 지금 움직일 거북이 이름

# pen 빨강 초록 파랑 굵기 : 펜 색(0~255)과 굵기를 정하고 펜을 내립니다
pen() { ros2 service call /$T/set_pen turtlesim/srv/SetPen "{r: $1, g: $2, b: $3, width: $4, 'off': 0}" > /dev/null; }

# up : 펜을 듭니다 (움직여도 선이 그려지지 않습니다)
up() { ros2 service call /$T/set_pen turtlesim/srv/SetPen "{'off': 1}" > /dev/null; }

# go x y : (x, y)로 옮깁니다. 펜이 내려가 있으면 지금 자리에서 직선이 그려집니다
go() { ros2 service call /$T/teleport_absolute turtlesim/srv/TeleportAbsolute "{x: $1, y: $2, theta: 0.0}" > /dev/null; }

# new x y 이름 : (x, y)에 새 거북이를 만들고, 그 거북이를 움직일 차례로 정합니다
new() { ros2 service call /spawn turtlesim/srv/Spawn "{x: $1, y: $2, theta: 0.0, name: '$3'}" > /dev/null; T=$3; }

# wipe : 그린 선을 모두 지웁니다
wipe() { ros2 service call /clear std_srvs/srv/Empty > /dev/null; }

# ---------- 여기부터 그림 ----------
# 화면은 가로 0~11, 세로 0~11 입니다. 가운데가 (5.5, 5.5) 입니다.

wipe

# 집의 벽 (빨간 사각형)
up;  go 3 2
pen 255 80 80 4
go 8 2; go 8 6; go 3 6; go 3 2

# 지붕 (노란 삼각형)
up;  go 3 6
pen 255 220 0 4
go 5.5 9; go 8 6

# 계단: 같은 일을 반복할 때는 for 를 씁니다
new 1 1 stairs
pen 255 255 255 2
for i in 1 2 3 4; do
  go $i $((i + 1))        # 위로 한 칸
  go $((i + 1)) $((i + 1))  # 오른쪽으로 한 칸
done

echo "다 그렸습니다."
