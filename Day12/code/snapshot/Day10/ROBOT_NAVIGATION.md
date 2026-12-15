# 새 지도에서 바로 자율주행하기

부록 51~52쪽을 바탕으로 **직접 조종해 새 지도 작성 → 정지 위치 자동 기록 → 지도 저장 → Nav2 → 실제 주행 경로 중 가장 먼 유효 지점**으로 이어간다.

위치·궤적 기록과 자동 목표 선택은 이 실습용 보조 스크립트로 수행한다.

실습 중 발생한 시간 지연과 재시도 내역은 [TF 지연 트러블슈팅](ROBOT_TF_TROUBLESHOOTING.md)을 참고한다.

## 1. 각 PC 터미널의 공통 설정

[SSH 안내](ROBOT_SSH.md)의 `find_robot.sh`로 현재 IP를 확인한다. `10.2.160.71`은 52번에서 현재 확인한 주소다. 다른 장비·Wi-Fi에서는 검색 결과로 바꾼다. 아래 예시를 본인의 장비와 KANT 폴더 위치에 맞춘다. 지도 이름은 각 터미널에서 같게 설정하고 새 실습마다 새 이름을 쓴다.

```bash
source ~/.bashrc
ROBOT_USER="tb3-52"
ROBOT_IP="10.2.160.71"
KANT_DIR="$HOME/Documents/KANT"
MAP_PREFIX="$HOME/map_room2"
export ROS_STATIC_PEERS="$ROBOT_IP"
```

예시 터미널

```bash
export ROS_STATIC_PEERS=10.2.160.71
```

PC와 로봇의 `ROS_DOMAIN_ID`, `RMW_IMPLEMENTATION`이 같아야 한다.

## 2. PC 터미널 1 → 로봇 SSH에서 bringup

```bash
ssh "${ROBOT_USER}@${ROBOT_IP}"
```

예시 터미널

```bash
ssh tb3-52@10.2.160.71
```

로그인 후 `hostname`으로 본인 로봇인지 확인하고 같은 SSH 창에서 실행한다.

```bash
source ~/.bashrc
ros2 launch turtlebot3_bringup robot.launch.py
```

## 3. 새 지도와 주행 경로 기록 시작

PC 터미널 4에서 기록기를 켠다. 지도 스냅샷, 현재 좌표·방향, 실제 궤적, Nav2 초기 위치 설정을 자동 기록한다.

```bash
python3 "$KANT_DIR/Day10/code/record_mapping.py" --prefix "$MAP_PREFIX" &
RECORDER_PID=$!
```

PC 터미널 2에서 지도를 연다.

```bash
ros2 launch turtlebot3_cartographer cartographer.launch.py
```

PC 터미널 3에서 조종을 시작한다. `w/x`는 전후 속도, `a/d`는 회전, `s`는 정지다. 벽·모서리가 구분되도록 천천히 이동한다.

```bash
ros2 run turtlebot3_teleop teleop_keyboard
```

## 4. 조종 종료 → 자동 전환

조종 창에서 **`s`로 정지한 뒤 `Ctrl+C`로 조종을 종료**한다. 로봇은 그 자리에 두고 전원을 유지한다. 에이전트와 진행할 때는 이 종료를 완료 신호로 감지해 아래 저장·전환을 수행한다.

PC 터미널 4에서 기록기가 유지하는 지도 스냅샷을 저장한다.

```bash
ros2 run nav2_map_server map_saver_cli -t /mapping_snapshot -f "$MAP_PREFIX"
ls -lh "${MAP_PREFIX}.yaml" "${MAP_PREFIX}.pgm" "${MAP_PREFIX}_nav2.yaml"
```

PC 터미널 2의 Cartographer를 `Ctrl+C`로 종료하고, 저장을 확인한 뒤 PC 터미널 4의 기록기를 종료한다.

```bash
kill -INT "$RECORDER_PID"
```

## 5. 기록한 정지 위치에서 Nav2 시작

PC 터미널 2에서 실행한다. `_nav2.yaml`의 정지 좌표·방향이 초기 위치로 자동 적용된다. 이번 PC는 소프트웨어 렌더링을 사용하고 Nav2 노드를 독립 프로세스로 실행했다.

```bash
export LIBGL_ALWAYS_SOFTWARE=1
ros2 launch turtlebot3_navigation2 navigation2.launch.py \
  map:="${MAP_PREFIX}.yaml" params_file:="${MAP_PREFIX}_nav2.yaml" \
  use_composition:=False
```

PC 터미널 4에서 두 노드가 `active [3]`인지 확인한다. LiDAR 점과 지도 벽도 맞아야 한다.

```bash
ros2 lifecycle get /amcl
ros2 lifecycle get /bt_navigator
```

## 6. 실제 다닌 경로에서 가장 먼 목표로 이동

PC 터미널 4에서 실행한다. 기록된 궤적의 약 15cm 간격 후보마다 Nav2 경로를 계산하고, 현재 위치에서 계산된 경로 길이가 가장 긴 유효 지점으로 주행한다.

```bash
python3 "$KANT_DIR/Day10/code/navigate_farthest.py" --prefix "$MAP_PREFIX" --execute
```

결과의 `succeeded: true`가 도착 성공이다. 센서 갱신이 끊기면 목표를 취소한다. 목표와 결과는 `_goal.yaml`, `_navigation_result.json`에 저장된다.

TF 지연 등으로 중단되면 로봇이 정지했는지와 Nav2 로그를 먼저 확인한다. 지연이 회복되고 위치가 맞으면 **목표를 바꾸지 않고** 재시도할 수 있다. 첫 피드백의 거리 `0`만으로 도착을 판단하지 않는다.

```bash
python3 "$KANT_DIR/Day10/code/navigate_farthest.py" --prefix "$MAP_PREFIX" --retry-goal --execute
```

주행 중 이 스크립트 창의 `Ctrl+C`는 목표를 취소한다. Nav2를 재시작해야 한다면 원래 정지 위치 설정을 그대로 적용하지 말고, 이동한 현재 위치를 다시 설정한다.

## 7. 버튼으로 출발 위치에 복귀

Nav2와 로봇 bringup을 유지한 상태에서 PC 터미널 4에서 실행한다.

```bash
python3 "$KANT_DIR/Day10/code/return_to_start.py" --prefix "$MAP_PREFIX"
```

**출발 위치로 돌아가기**를 누르면 지도 작성을 마치고 자율주행을 시작했던 좌표·방향으로 복귀한다. **복귀 중단**은 목표를 취소한다. 복귀 중 창을 닫아도 취소를 요청한다. 결과는 `_return_result.json`에 저장되며, 기존 목적지·도착 결과는 보존된다.

2026-12-14 실물 복귀도 `status: 4`, `error_code: 0`, `succeeded: true`로 확인했다(RViz `reached`, 약 28초).

## 8. 종료

Nav2와 bringup을 `Ctrl+C`로 종료한 뒤 [안전 종료 안내](ROBOT_SHUTDOWN.md)에 따라 **로봇 SSH에서 `sudo shutdown now` → 종료 완료 → OpenCR 스위치 OFF** 순서로 마무리한다.

2026-12-14 검증: 새 지도 `~/map_room2.yaml` 저장 → 기록 경로의 후보 30개 비교 → 계획 경로 약 2.06m인 목표 `(1.504, -1.356)`로 실제 주행 → 같은 목표 재시도 후 `status: 4`, `error_code: 0`, `succeeded: true` 확인. 최종 위치 오차는 약 5cm였고 로봇은 정지했다. 중간에 TF 지연 오류 `102`로 두 번 중단됐으며, 무선 TF 전송 지연은 완전히 해소된 상태가 아니다.
