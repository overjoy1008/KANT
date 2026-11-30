# 2026-11-30 · 1차 수업 — 로보틱스 AI와 ROS 2 첫 설정

## 왜 로보틱스 AI를 쓰는가

강의 초반에는 자동차 차체 용접과 무거운 화물의 이송을 예로 들었다. 같은 작업을 반복해도 결과가 일정해야 하고, 고온이나 유해 가스처럼 사람이 오래 작업하기 어려운 환경에서도 공정을 수행해야 하기 때문이다.

로봇은 센서로 주변을 읽고, 다음 행동을 결정하고, 모터나 집게를 움직여 실제 환경을 바꾼다. 조명, 물체 위치, 사람의 이동처럼 매번 달라지는 조건에서 AI는 카메라나 센서 데이터로 상황을 파악하는 데 쓰인다. 예를 들어 카메라에서 부품의 위치와 방향을 추정하면 로봇 팔은 그 결과를 바탕으로 집을 위치를 정할 수 있다.

강의에서 나온 식탁 위 컵 잡기에도 같은 원리가 적용된다. 로봇은 컵의 위치를 찾고, 집게가 닿도록 팔을 움직여야 한다. 컵 위치가 달라지면 목표 위치도 다시 계산해야 한다.

이 원리를 산업별로 다시 생각해 본 예시는 다음과 같다.

1. **제조** — 컨베이어 위 부품의 위치와 방향이 매번 다르다. 카메라로 부품의 위치·방향을 추정하고, 로봇 팔이 집어서 다음 공정으로 옮긴다.
2. **물류** — 통로에 사람과 카트가 수시로 들어온다. 이동 로봇이 주변 장애물을 감지하고, 상황에 따라 경로를 다시 계산하거나 정지한다.
3. **농업** — 과일 위치가 제각각이고 잎에 가려지기도 한다. 영상에서 익은 과일과 위치를 파악하고, 로봇 팔이 접근할 대상을 고른다.

## 로봇은 왜 늦거나 실수하면 안 되는가

강의에서는 앞차가 급정지했을 때 자율주행차가 어떻게 제동해야 하는지 물었다. 제동 판단이 늦거나 앞차를 놓치면 그 사이에도 차량은 계속 움직인다.

센서 입력부터 모터가 반응할 때까지 센서 처리, 추론, 통신, 제어에 각각 시간이 걸린다. 예를 들어 초속 1 m로 움직이는 물류 로봇이 사람을 감지하고도 200 ms 뒤에 제동을 시작하면, **제동을 시작하기 전에만 20 cm**를 더 이동한다. 실제 정지까지는 제동 거리도 더해진다. 평균 응답 시간에 더해 혼잡하거나 부하가 클 때 응답 시간이 얼마나 길어지는지도 봐야 한다.

오류의 비용도 행동에 따라 다르다. 사람을 놓치면 충돌로 이어질 수 있고, 빈 통로를 장애물로 오인하면 불필요한 정지로 작업이 느려진다. 안전에 직접 영향을 주는 정지와 속도 제한은 현장의 독립적인 안전 센서나 제어기가 맡도록 설계할 수 있다.

## 임베디드 v/s 엣지 v/s 클라우드

강의에서 배달 로봇을 예로 들어 바퀴 제어, 현장 센서 처리, 원격 학습을 어디에 둘지 살펴봤다.

1. **임베디드** — 로봇 내부의 마이크로컨트롤러·전용 제어기에서 바퀴 엔코더를 읽고 모터 속도를 제어한다. 안전 정지 신호도 현장에서 처리한다.
2. **엣지** — 로봇에 탑재한 연산 보드 또는 가까운 현장 서버에서 카메라·LiDAR 데이터를 처리해 장애물을 파악하고 로컬 경로를 계산한다.
3. **클라우드** — 원격 서버에서 여러 로봇의 로그를 모아 분석하고, GPU 서버에서 시뮬레이션이나 모델 학습을 돌린다.

임베디드는 장치에 내장된 전용 컴퓨터를, 엣지는 데이터가 생기는 곳 가까이에서 연산하는 방식을 가리킨다. 그래서 로봇에 내장된 AI 보드는 두 범주에 모두 해당할 수 있다. 네트워크가 끊겨도 현장 감지와 안전 정지가 작동해야 하므로, 즉시 필요한 제어를 어디에 둘지부터 정한다. 강의에서 PC의 `ping`으로 확인한 왕복 시간은 네트워크 지연의 한 부분이다. 카메라 영상을 계속 전송하면 대역폭도 사용하므로, 로봇에서 영상을 처리하고 필요한 결과만 보내는 방식을 생각해 볼 수 있다.

## Ubuntu 24.04 + ROS 2 Jazzy 설정

ROS 2는 센서, 판단 로직, 모터 제어처럼 역할이 다른 프로그램이 데이터를 주고받을 수 있도록 해준다. 실습에서는 Ubuntu 24.04 위에 Jazzy를 설치하고 두 프로그램(노드)이 메시지를 주고받는지 확인한다.

### 1. Ubuntu 버전과 UTF-8 확인

```bash
lsb_release -a       # Ubuntu 24.04 / noble 확인
locale              # UTF-8 로캘 확인
```

UTF-8 로캘이 필요할 때 설정한다.

```bash
sudo apt update
sudo apt install -y locales
sudo locale-gen en_US.UTF-8
sudo update-locale LANG=en_US.UTF-8
export LANG=en_US.UTF-8
```

### 2. ROS 2 APT 저장소 등록 및 Desktop 설치

```bash
sudo apt update
sudo apt install -y software-properties-common curl
sudo add-apt-repository -y universe

ROS_APT_SOURCE_VERSION=$(curl -fsSL -o /dev/null -w '%{url_effective}' \
  https://github.com/ros-infrastructure/ros-apt-source/releases/latest | awk -F/ '{print $NF}')
curl -fL -o /tmp/ros2-apt-source.deb \
  "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ROS_APT_SOURCE_VERSION}/ros2-apt-source_${ROS_APT_SOURCE_VERSION}.noble_all.deb" &&
  sudo dpkg -i /tmp/ros2-apt-source.deb

sudo apt update
sudo apt upgrade
sudo apt install -y ros-jazzy-desktop
```

Desktop 패키지에는 ROS 2와 RViz2, 데모 노드가 포함된다. ROS 패키지를 직접 개발할 때는 `sudo apt install -y ros-dev-tools`로 빌드 도구를 추가한다.

### 3. 환경 활성화와 통신 확인

```bash
source /opt/ros/jazzy/setup.bash
echo "$ROS_DISTRO"    # jazzy
ros2 doctor --report
```

터미널 A에서 발행 노드를 실행한다.

```bash
source /opt/ros/jazzy/setup.bash
ros2 run demo_nodes_cpp talker
```

터미널 B에서 구독 노드를 실행한다.

```bash
source /opt/ros/jazzy/setup.bash
ros2 run demo_nodes_py listener
```

A에 `Publishing`, B에 `I heard`가 출력되면 두 노드가 메시지를 주고받고 있는 것이다. 두 노드를 실행한 상태에서 별도 터미널로 토픽과 메시지를 확인할 수 있다.

```bash
source /opt/ros/jazzy/setup.bash
ros2 node list
ros2 topic list
ros2 topic echo /chatter
```

## 오늘의 정리

로봇 설계에서는 어떤 판단을 해야 하는지와 함께 **언제까지 판단해야 하는지**가 중요하다. 물류 로봇을 예로 들면 여러 대의 운행 이력을 모아 분석하는 일은 원격에서 처리할 수 있고, 눈앞에 사람이 들어왔을 때 멈추는 동작은 현장에서 처리해야 한다. ROS 2 첫 실습에서는 `talker`와 `listener`로 이런 시스템을 구성하는 노드가 토픽을 통해 데이터를 주고받는 방식을 확인할 수 있다.
