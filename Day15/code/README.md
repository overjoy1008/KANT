# Day15 · 2026-12-18 · 3D 회전과 4×4 좌표 변환

오전판은 54쪽, 오후판은 82쪽이다. 오전판 33~34쪽의 센서 실습은 오후판 35~36쪽에 있다.

## 오후판 48~71쪽

[19강 실습 노트북](19_w_time.ipynb)은 48~61쪽 계산, 63~70쪽 그림, 71쪽 turtlesim 관찰 및 72쪽 조건 변경을 담았다. 강의에서 제공한 `drive` 함수는 그대로 두었다. 별도 파일이 없는 환경에서는 노트북의 기본 `rot_z`를 쓴다.

- [점과 방향](../assets/p19-w-comparison.png) · [자세 지연](../assets/p19-pose-delay.png) · [명령 중단](../assets/p19-stop-path.png) · [2 m와 4 m 비교](../assets/p19-distance-error.png)
- [ROS 2 QoS](evidence/p71-qos.txt) · [정지 전후 자세](evidence/p71-pose.txt) · [실측 요약](evidence/p71-result.json)
- [노트북 재실행 확인](evidence/notebook-check.json) · [문제 해결 기록](troubleshooting.md) · [손계산 검산](quiz-check.md)

```bash
cd ~/l1_math
source ~/venvs/l1/bin/activate
jupyter lab notebooks/19_w_time.ipynb
```

71쪽의 정지 시간을 다시 재려면 아래 설정을 각 터미널에 적용한다. 새 turtlesim에서 첫 거북이가 오른쪽을 볼 때 [관찰 노드](ros2/observe_stop.py)를 먼저 켠다. 이 노드는 속도와 자세를 구독만 한다.

```bash
source /opt/ros/jazzy/setup.bash
unset ROS_STATIC_PEERS ROS_LOCALHOST_ONLY ROS_DISCOVERY_SERVER
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST ROS_DOMAIN_ID=92

# 터미널 1
ros2 run turtlesim turtlesim_node
# 터미널 2 · 이 README가 있는 폴더에서
/usr/bin/python3 ros2/observe_stop.py
# 터미널 3 · 3초 정도 달린 뒤 이 터미널에서만 Ctrl+C
ros2 topic pub -r 10 /turtle1/cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.5}}"
```

터미널 2에서 마지막 명령 수신부터 처음 정지한 자세 수신까지 걸린 시간과 x 변화량을 읽는다. x의 시작값은 마지막 명령 직전에 수신한 자세를 쓴다. 벽에 닿으면 실험 조건이 달라지므로 새 화면에서 시작한다.

## ROS 2 파라미터와 서비스

[원운동 노드](ros2/param_circle.py)와 [시각을 담는 버전](ros2/param_circle_tb3.py)은 기존 `l1_basics`의 파이썬 모듈 폴더에 넣었다. [등록 변경사항](ros2/registration.patch)은 기존 패키지의 `setup.py`와 `package.xml`에 적용한 내역이다. 설치가 끝난 환경에서는 다시 적용할 필요가 없다.

```bash
source /opt/ros/jazzy/setup.bash
cd ~/l1_ws
colcon build --symlink-install --packages-select l1_basics
source install/setup.bash
```

각 터미널에서 ROS 2와 워크스페이스를 불러오고 `ROS_STATIC_PEERS`를 해제한 뒤 `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`, `ROS_DOMAIN_ID=93`으로 맞췄다. [명령과 출력](evidence/param-circle.txt)에서 속도 변경과 정지·재개를 확인할 수 있다. 실물용 메시지는 별도 검사 토픽에서만 확인했다.

## Python 18~21단원

[센서 로그 복습 코드](python_day5.py)는 [센서 출력](p34-sensor-log.txt)을 읽고 딕셔너리와 집합으로 좌표를 센다. 임시 파일을 썼다가 읽고, 회문과 두 글자 묶음을 확인한다. [실행 결과](evidence/python-day5.txt)에는 화면에 표시된 소수 둘째 자리 기준으로 20개의 서로 다른 좌표가 있다.

## 오전판 34쪽 직접 조종 기록

![방향키로 조종한 뒤 주황색 거북이 앞에 보라색 센서가 놓이고 두 경로가 남은 화면](../assets/p34-my-route.png)

12시 15분에 저장한 turtlesim 원본 화면이다. [출발 화면](../assets/p34-start.png)에서는 주황색 거북이가 오른쪽을 보고 있었다. 방향키로 직접 조종한 뒤에는 왼쪽 위를 향했다. 거북이가 회전한 부분에서 노란 센서 궤적이 원호를 그린다. 센서를 거북이의 앞쪽 한 칸에 달았기 때문이다.

| 마지막 정지 상태 | 지도 x | 지도 y | 방향 |
| --- | ---: | ---: | ---: |
| 거북이 `turtle1` | 5.9493 | 6.1594 | 152.18° |
| 센서 `sensor` | 5.0649 | 6.6261 | 152.18° |

두 점의 거리는 **1.000칸**이었다. 거북이 입장에서 센서 위치를 다시 계산하면 앞쪽 1칸, 왼쪽 0칸이다. [저장 시점의 좌표](p34-my-route.json)와 [정지 후 6초간 두 위치를 읽은 기록](p34-pose-first.txt)에서 확인할 수 있다.

[조종 중 센서 출력](p34-sensor-log.txt)은 시작부터 캡처 시점까지 약 0.5초 간격으로 출력된 좌표 146개다. 소수 둘째 자리까지 기록되어 있다. 각 키를 누른 시각과 전체 주행 영상은 기록하지 않았다.

## 다시 실행하기

화면을 저장한 뒤 기존 실습을 종료한다. 3번 방향키 터미널에서는 `q`, 2번 센서와 1번 시뮬레이터 터미널에서는 차례로 `Ctrl+C`를 누른다. [실행 스크립트](run_sensor.sh)는 도메인 51의 로컬 통신만 사용하며, 기존 실습 노드가 보이면 새로 시작하지 않는다.

```bash
bash ~/robot_math/run_sensor.sh
```

3번 터미널을 클릭한 상태에서 ↑와 ↓로 전후 이동하고 ←와 →로 회전한다. 벽을 피해서 화면 가운데에서 확인한다. 왼쪽에 달아 보려면 종료 후 `bash ~/robot_math/run_sensor.sh --left`를 실행한다.

교재 순서대로 직접 실행할 때는 각 터미널에서 아래 환경을 먼저 적용한다.

```bash
source /opt/ros/jazzy/setup.bash
unset ROS_STATIC_PEERS ROS_LOCALHOST_ONLY ROS_DISCOVERY_SERVER
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST ROS_DOMAIN_ID=51 RMW_IMPLEMENTATION=rmw_fastrtps_cpp
```

1. `ros2 run turtlesim turtlesim_node`
2. `cd ~/robot_math && /usr/bin/python3 my_sensor.py`
3. `ros2 run turtlesim turtle_teleop_key`

[my_sensor.py](my_sensor.py)의 `sensor_position`은 거북이 기준의 점 `[1, 0, 0, 1]`에 4×4 변환 행렬을 곱한다. 왼쪽에 달면 `[0, 1, 0, 1]`을 쓴다. 마지막 값을 0으로 바꾸면 로봇의 위치가 더해지지 않아 방향만 남는다. [sim.py](sim.py)의 `Sim`을 생성하면 화면이 초기화되므로 기존 그림이 필요하면 먼저 저장한다.

## 오전판 6~32쪽 노트북

[실행 결과가 든 노트북](22_rotation3d.ipynb)과 [회전 함수](rotation.py)를 함께 보관했다. 실습 경로는 `~/l1_math/notebooks/22_rotation3d.ipynb`와 `~/l1_math/src/rotation.py`다.

```bash
cd ~/l1_math
source ~/venvs/l1/bin/activate
jupyter lab notebooks/22_rotation3d.ipynb
```

새 `Python (l1)` 커널에서 코드 셀 15개를 순서대로 실행했다. [90° 회전 순서 비교](../assets/p11-rotation.png)와 [30°로 바꾼 결과](../assets/p16-rotation.png)를 저장했다. 32쪽에서 컵은 (2, 4, 0.7)에 있고 로봇을 옮기면 (4, 3, 0.7)에 있다. 14쪽은 손으로 푼 1번과 4번의 답을 직접 넣어 확인할 수 있다. 18~20쪽 선택 실습은 교재 예시 번호 7로 계산했다.
