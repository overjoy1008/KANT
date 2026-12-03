#!/usr/bin/env bash
# 6팀 all.sh : 팀원 두 명의 그림을 한 번에 그립니다
# 1) 화면 담당 PC에서 먼저 켭니다:  ros2 run turtlesim turtlesim_node
# 2) 이 파일을 실행합니다:          bash all.sh
TEAM=6

# 팀별 구역의 왼쪽 아래 구석 (화면 좌표)
case $TEAM in
  1) OX=0.5; OY=6.0 ;;  2) OX=4.0; OY=6.0 ;;  3) OX=7.5; OY=6.0 ;;
  4) OX=0.5; OY=0.5 ;;  5) OX=4.0; OY=0.5 ;;  6) OX=7.5; OY=0.5 ;;
esac

# pen 빨강 초록 파랑 굵기 : 펜 색(0~255)과 굵기를 정하고 펜을 내립니다
pen() { ros2 service call /$T/set_pen turtlesim/srv/SetPen "{r: $1, g: $2, b: $3, width: $4, 'off': 0}" > /dev/null; }

# up : 펜을 듭니다 (움직여도 선이 그려지지 않습니다)
up()  { ros2 service call /$T/set_pen turtlesim/srv/SetPen "{'off': 1}" > /dev/null; }

# go x y : 우리 구역 왼쪽 아래 기준 (가로 0~3, 세로 0~4)
go() {
  X=$(awk "BEGIN{print $OX + $1}"); Y=$(awk "BEGIN{print $OY + $2}")
  ros2 service call /$T/teleport_absolute turtlesim/srv/TeleportAbsolute "{x: $X, y: $Y, theta: 0.0}" > /dev/null
}

# start 이름 : 우리 구역 구석에 그 사람의 거북이를 만들고, 펜을 든 채로 시작합니다
# (wipe는 쓰지 않습니다! 다른 팀 그림까지 지워집니다)
start() {
  T=t${TEAM}_$1
  ros2 service call /spawn turtlesim/srv/Spawn "{x: $OX, y: $OY, theta: 0.0, name: '$T'}" > /dev/null 2>&1
  up
}

# ---------- 팀원 1 (w315): 숫자 6, 왼쪽 절반 ----------
start w315
go 1.2 3.5
pen 80 200 255 4
go 0.3 3.5; go 0.3 0.5; go 1.2 0.5; go 1.2 2.0; go 0.3 2.0
up

# ---------- 팀원 2 (leesoohwan): 집, 오른쪽 절반 ----------
start leesoohwan
# 집의 벽 (빨간 사각형)
go 1.8 0.5
pen 255 80 80 4
go 2.8 0.5; go 2.8 2.0; go 1.8 2.0; go 1.8 0.5
up
# 지붕 (노란 삼각형)
go 1.8 2.0
pen 255 220 0 4
go 2.3 3.0; go 2.8 2.0
up

echo "6팀 다 그렸습니다."
