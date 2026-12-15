# 터틀봇 카메라 보기

카메라 설치를 마친 Waffle Pi 기준이다. [SSH 접속 준비](ROBOT_SSH.md)를 확인한다. PC와 로봇의 `ROS_DOMAIN_ID`, `RMW_IMPLEMENTATION`이 같아야 한다.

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

## 2. 로그인한 로봇 SSH 창에서 카메라 실행

`hostname`으로 본인 로봇에 접속했는지 확인한 뒤 실행한다.

```bash
source ~/.bashrc
printenv ROS_DOMAIN_ID RMW_IMPLEMENTATION
ros2 pkg prefix camera_ros
```

52번은 `libcamera 0.5.2`와 별도 빌드한 `camera_ros 0.6.0` 조합을 사용한다. `camera_ros` 경로는 `~/tb3_camera_ws/install/camera_ros`다. 해당 환경을 다시 불러올 때는 같은 SSH 창에서 아래 명령을 실행한 후 카메라를 켠다. [기존 설치 기록](day10_til-2026-12-11.md#카메라를-한-장에서-실시간-영상으로-바꾸기)

```bash
source ~/tb3_camera_ws/install/local_setup.bash
```

이어서 카메라를 켜고 이 창을 유지한다.

```bash
ros2 launch turtlebot3_bringup camera.launch.py
```

## 3. PC 터미널 2에서 실시간 영상 보기

뷰어와 압축 이미지 플러그인을 처음 준비할 때 PC에서 설치한다.

```bash
sudo apt install -y ros-jazzy-rqt-image-view ros-jazzy-compressed-image-transport
```

```bash
source ~/.bashrc
printenv ROS_DOMAIN_ID RMW_IMPLEMENTATION
ros2 run rqt_image_view rqt_image_view
```

뷰어 상단에서 **`/camera/image_raw/compressed`**를 선택한다. 카메라 앞에서 손을 움직였을 때 화면이 계속 바뀌면 정상이다. [확인한 화면](assets/camera-rqt-v-sign.png)

## 4. 종료

PC 뷰어와 로봇 SSH의 카메라 실행 창에서 각각 `Ctrl+C`를 누른다.

Waffle Pi 부록 48~49쪽을 참고했다.
