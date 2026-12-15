# 터틀봇 지도 작성과 저장

[지도 작성부터 자율주행까지 이어서 하기](ROBOT_NAVIGATION.md)

[SSH 접속 준비](ROBOT_SSH.md)와 [키보드 조종](ROBOT_CONTROL.md)을 마친 Waffle Pi 기준이다. **로봇을 바닥에 놓고 이동 공간과 케이블 여유를 확보한다.** PC와 로봇의 `ROS_DOMAIN_ID`, `RMW_IMPLEMENTATION`이 같아야 한다.

## 1. PC 터미널 1 → 로봇 SSH에서 bringup

[번호로 IP를 검색](ROBOT_SSH.md#2-번호로-로봇-ip-찾기)하고 아래 사용자명·IP를 바꾼다. 고정 설정 전에는 검색 결과를 사용한다.

```bash
ROBOT_USER="tb3-52"
ROBOT_IP="10.2.160.71"
ssh "${ROBOT_USER}@${ROBOT_IP}"
```

예시 터미널

```bash
ssh tb3-52@10.2.160.71
```

로그인 후 `hostname`으로 본인 로봇인지 확인하고 **같은 SSH 창**에서 실행한다. 이미 실행 중인 bringup은 그 창을 계속 사용한다.

```bash
source ~/.bashrc
printenv ROS_DOMAIN_ID RMW_IMPLEMENTATION
ros2 launch turtlebot3_bringup robot.launch.py
```

## 2. PC 터미널 2에서 지도 작성

```bash
source ~/.bashrc
printenv ROS_DOMAIN_ID RMW_IMPLEMENTATION
ros2 topic echo /scan --once --field header
ros2 launch turtlebot3_cartographer cartographer.launch.py
```

`/scan` 헤더가 출력되는지 확인한 뒤 마지막 명령을 실행한다. RViz2가 함께 열린다.

| RViz2 항목 | 설정 |
| --- | --- |
| Global Options → Fixed Frame | `map` |
| Map → Topic | `/map` |
| LaserScan → Topic → Reliability Policy | `Best Effort` |

검정은 벽·장애물, 흰색은 확인된 빈 공간, 회색은 미확인 영역이다.

## 3. PC 터미널 3에서 천천히 조종

```bash
source ~/.bashrc
ros2 run turtlebot3_teleop teleop_keyboard
```

이 터미널을 선택하고 `w/x`로 전후 속도, `a/d`로 회전 속도를 조절한다. `s`로 정지한다. 키를 뗀 뒤에도 속도가 유지된다. 급격한 속도 변경을 피하고 주변을 고르게 돌아본다.

## 4. PC 터미널 4에서 저장

조종 창에서 `s`로 정지한 뒤, **bringup과 Cartographer가 켜진 상태**에서 별도 PC 터미널에 입력한다.

```bash
source ~/.bashrc
ros2 run nav2_map_server map_saver_cli -f ~/map
ls -lh ~/map.pgm ~/map.yaml
```

`Map saved successfully`와 두 파일의 생성을 확인한다. `map.pgm`은 지도 이미지, `map.yaml`은 해상도·원점 등의 설정이다. 다른 지도를 저장할 때는 `~/map_room2`처럼 새 이름을 지정한다.

## 5. 종료

저장 성공을 확인한 뒤 조종 창과 Cartographer 창을 각각 `Ctrl+C`로 종료한다. 전체 실습을 마치면 로봇 SSH의 bringup 창도 `Ctrl+C`로 종료한다.

2026-12-14의 52번 실습 결과는 `~/map.pgm`, `~/map.yaml`에 저장했다. 156×163칸, 한 칸 5cm로 약 7.8×8.15m 범위다. LiDAR 표시를 위해 지도용 RViz2의 QoS를 `Best Effort`로 맞췄다.

Waffle Pi 부록 51쪽을 참고했다.
