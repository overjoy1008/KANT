# 터틀봇 바퀴 키보드 시험

ROS 2와 TurtleBot3 설치를 마친 Waffle Pi 기준이다. [SSH 접속 준비](ROBOT_SSH.md)를 확인하고 **양쪽 바퀴를 받침 위에 띄운 상태**에서 시작한다.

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

로그인이 성공하면 **같은 SSH 창**에서 로봇 이름을 확인한다.

```bash
hostname
```

본인 로봇 이름이 나오면 이어서 실행한다. bringup은 조종하는 동안 켜 둔다.

```bash
source ~/.bashrc
printenv ROS_DOMAIN_ID RMW_IMPLEMENTATION TURTLEBOT3_MODEL
ros2 launch turtlebot3_bringup robot.launch.py
```

## 2. PC 터미널 2에서 토픽 확인과 조종

PC에서 새 터미널을 열어 실행한다. `ROS_DOMAIN_ID`와 `RMW_IMPLEMENTATION`은 로봇 SSH 창에서 확인한 값과 같아야 한다. 52번에서 사용한 값은 `82`, `rmw_fastrtps_cpp`이고 모델은 `waffle_pi`다.

```bash
source ~/.bashrc
printenv ROS_DOMAIN_ID RMW_IMPLEMENTATION TURTLEBOT3_MODEL
ros2 topic list
```

`/cmd_vel`, `/odom`, `/scan`, `/imu`, `/battery_state`가 보이면 같은 PC 터미널에서 조종을 시작한다.

```bash
ros2 run turtlebot3_teleop teleop_keyboard
```

**이 조종 터미널을 선택하고 영문 입력 상태**에서 키를 누른다. 각 방향은 `s`로 정지한 상태에서 시험한다.

| 키 | 정지 상태에서의 동작 |
| --- | --- |
| `w` | 앞으로 속도를 한 칸 올림 |
| `x` | 뒤로 속도를 한 칸 올림 |
| `a` | 왼쪽 회전 속도를 한 칸 올림 |
| `d` | 오른쪽 회전 속도를 한 칸 올림 |
| `s` 또는 스페이스 | 정지 |

시험 순서는 `w` 두 번 → `s` → `x` 두 번 → `s` → `a` 두 번 → `s` → `d` 두 번 → `s`다. 키를 뗀 뒤에도 설정한 속도가 유지되므로 정지 키를 누른다.

## 3. PC 터미널 3에서 LiDAR 보기 · 선택

```bash
source ~/.bashrc
ros2 launch turtlebot3_bringup rviz2.launch.py
```

RViz2의 `Fixed Frame`을 `odom`으로 두고 로봇 모델과 LiDAR 점을 확인한다.

## 4. 시험 종료

조종 창에서 `s`를 눌러 바퀴가 멈춘 것을 확인한 뒤 `Ctrl+C`로 조종을 종료한다. 로봇 SSH의 bringup 창과 RViz2 창도 각각 `Ctrl+C`로 종료한다.

실행 순서는 Waffle Pi 부록 41~44쪽, 키보드 시험은 매니퓰레이션 부록 59쪽을 참고했다.
