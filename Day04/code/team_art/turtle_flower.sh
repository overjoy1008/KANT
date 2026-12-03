
#!/usr/bin/env bash
# 해바라기 + 구역 테두리 (거북이 2마리)
# 초기 위치: (8, 12)
# 구역 범위: X = 8~14, Y = 12~20
# 구역 크기: 6 x 8

T=turtle1

# ---------- 우리 팀 설정 ----------
OX=8.0
OY=12.0
TEAM=team2

# ---------- 기본 함수 ----------
pen() {
  ros2 service call /$T/set_pen turtlesim/srv/SetPen \
  "{r: $1, g: $2, b: $3, width: $4, 'off': 0}" > /dev/null
}

up() {
  ros2 service call /$T/set_pen turtlesim/srv/SetPen \
  "{'off': 1}" > /dev/null
}

# 상대 좌표를 실제 좌표로 변환
go() {
  local X Y

  X=$(awk -v a="$1" -v o="$OX" 'BEGIN{printf "%.2f",a+o}')
  Y=$(awk -v a="$2" -v o="$OY" 'BEGIN{printf "%.2f",a+o}')

  ros2 service call /$T/teleport_absolute turtlesim/srv/TeleportAbsolute \
  "{x: $X, y: $Y, theta: 0.0}" > /dev/null
}

# 새 거북이 생성
new() {
  ros2 service call /spawn turtlesim/srv/Spawn \
  "{x: $OX, y: $OY, theta: 0.0, name: '$1'}" > /dev/null

  T=$1
}

R=0
G=0
B=0
W=3

# ---------- 타원 ----------
ell() {
  local pts x y first=1

  pts=$(awk -v cx="$1" -v cy="$2" -v rx="$3" -v ry="$4" \
  -v a0="$5" -v a1="$6" 'BEGIN{
    n=32
    pi=3.14159265

    for(i=0;i<=n;i++){
      a=(a0+(a1-a0)*i/n)*pi/180
      printf "%.2f %.2f\n",
      cx+rx*cos(a), cy+ry*sin(a)
    }
  }')

  while read -r x y; do
    if [ $first = 1 ]; then
      up
      go "$x" "$y"
      pen $R $G $B $W
      first=0
    else
      go "$x" "$y"
    fi
  done <<< "$pts"
}

# ---------- 꽃잎 ----------
FX=3.0
FY=5.7

petal() {
  local pts x y first=1

  pts=$(awk -v fx="$FX" -v fy="$FY" \
  -v a="$1" -v tr="$2" -v br="$3" -v hw="$4" 'BEGIN{

    pi=3.14159265

    a1=(a-hw)*pi/180
    a2=a*pi/180
    a3=(a+hw)*pi/180

    printf "%.2f %.2f\n",fx+br*cos(a1),fy+br*sin(a1)
    printf "%.2f %.2f\n",fx+tr*cos(a2),fy+tr*sin(a2)
    printf "%.2f %.2f\n",fx+br*cos(a3),fy+br*sin(a3)
    printf "%.2f %.2f\n",fx+br*cos(a1),fy+br*sin(a1)
  }')

  while read -r x y; do
    if [ $first = 1 ]; then
      up
      go "$x" "$y"
      pen $R $G $B $W
      first=0
    else
      go "$x" "$y"
    fi
  done <<< "$pts"
}

# =========================================
# 거북이 1 : 구역 테두리
# =========================================

new ${TEAM}_frame

up
go 0 0
pen 255 255 255 3

go 6 0
go 6 8
go 0 8
go 0 0

up

# =========================================
# 거북이 2 : 해바라기
# =========================================

new ${TEAM}_flower

# 1) 줄기
up
go 3 3.5
pen 40 150 40 4

go 3 0

# 2) 잎
up
go 3 2.0
pen 60 180 60 3

go 1.4 2.6
go 0.8 2.0
go 3 1.4

up
go 3 1.2
pen 60 180 60 3

go 4.6 1.8
go 5.2 1.2
go 3 0.7

# 3) 바깥 꽃잎
R=255
G=190
B=0
W=3

for a in 0 30 60 90 120 150 180 210 240 270 300 330; do
  petal $a 2.2 1.0 13
done

# 4) 안쪽 꽃잎
R=255
G=235
B=50
W=3

for a in 15 45 75 105 135 165 195 225 255 285 315 345; do
  petal $a 1.8 1.0 11
done

# 5) 꽃심
R=90
G=50
B=20
W=4

ell 3 5.7 1.0 1.0 0 360

R=60
G=30
B=10
W=4

ell 3 5.7 0.66 0.66 0 360

R=120
G=75
B=30
W=4

ell 3 5.7 0.3 0.3 0 360

up

echo "해바라기와 구역 테두리 완성!"

