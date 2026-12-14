# 터틀봇 LiDAR 보기

ROS 2와 LiDAR 설정을 마친 Waffle Pi 기준이다. [SSH 접속 준비](ROBOT_SSH.md)를 확인한다. PC와 로봇의 `ROS_DOMAIN_ID`, `RMW_IMPLEMENTATION`이 같아야 한다.

## 1. PC 터미널 1에서 로봇에 SSH 접속

[번호로 IP를 검색](ROBOT_SSH.md#2-번호로-로봇-ip-찾기)한 뒤 아래 예시를 자신의 장비·현재 주소에 맞춘다. 고정 설정 전에는 검색한 IP를 쓴다.

```bash
ROBOT_USER="tb3-52"
ROBOT_IP="10.2.160.71"
ssh "${ROBOT_USER}@${ROBOT_IP}"
```

예시 터미널

```bash
ssh tb3-52@10.2.160.71
```

## 2. 로그인한 로봇 SSH 창에서 bringup 실행

`hostname`으로 본인 로봇에 접속했는지 확인한 뒤 실행한다. [조종 시험](ROBOT_CONTROL.md)에서 이미 bringup을 켰다면 그 창을 계속 사용한다.

```bash
source ~/.bashrc
printenv ROS_DOMAIN_ID RMW_IMPLEMENTATION TURTLEBOT3_MODEL LDS_MODEL
ros2 launch turtlebot3_bringup robot.launch.py
```

`LDS_MODEL`은 장비의 LiDAR 모델과 맞아야 한다. 52번에서 확인한 설정은 `LDS-03`이다.

## 3. PC 터미널 2에서 데이터와 RViz2 확인

```bash
source ~/.bashrc
printenv ROS_DOMAIN_ID RMW_IMPLEMENTATION TURTLEBOT3_MODEL
ros2 topic list
ros2 topic echo /scan --once --field header
```

`/scan`이 보이고 `stamp`와 `frame_id`가 출력되면 데이터를 받고 있다. 이어서 같은 PC 터미널에서 RViz2를 연다.

```bash
ros2 launch turtlebot3_bringup rviz2.launch.py
```

| RViz2 항목 | 설정 |
| --- | --- |
| Global Options → Fixed Frame | `odom` |
| LaserScan → Topic | `/scan` |
| LaserScan → Topic → Reliability Policy | `Best Effort` |

로봇 주변에 거리 측정점이 표시되고 주변 물체를 움직일 때 점의 위치가 바뀌면 정상이다. [확인한 LiDAR 데이터](assets/lidar-scan.png)

## 4. 종료

조종을 함께 했다면 먼저 조종 창에서 `s`로 정지한다. RViz2 창에서 `Ctrl+C`를 누르고, 이번 센서 시험을 위해 새로 켠 로봇 bringup 창도 `Ctrl+C`로 종료한다.

Waffle Pi 부록 41~43·63쪽을 참고했다.
