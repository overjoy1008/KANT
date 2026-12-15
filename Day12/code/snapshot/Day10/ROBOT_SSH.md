# 터틀봇 SSH 접속

[바퀴](ROBOT_CONTROL.md) · [카메라](ROBOT_CAMERA.md) · [LiDAR](ROBOT_LIDAR.md) · [맵핑](ROBOT_MAPPING.md) · [자율주행](ROBOT_NAVIGATION.md) · [종료](ROBOT_SHUTDOWN.md)

매니퓰레이션 부록 24~28쪽 기준. 로봇을 켜고 1~3분 기다린다. 아래는 **노트북 터미널**에서 실행한다. 노트북과 로봇은 같은 Wi-Fi에 연결한다.

## 1. 노트북 Wi-Fi와 IP 확인

```bash
nmcli device status
WIFI_INTERFACE=$(nmcli -t -f DEVICE,TYPE device status | awk -F: '$2=="wifi" {print $1; exit}')
ip -4 addr show "$WIFI_INTERFACE"
```

`DEVICE`와 `inet`이 내 Wi-Fi 장치명과 IP다. 예시 터미널: `ip -4 addr show wlp128s20f3`. 장치명과 노트북 IP는 사람·네트워크마다 다르다.

## 2. 번호로 로봇 IP 찾기

```bash
cd ~/l1_materials/tb3_setup
ROBOT_NUMBER=52
ROBOT_USER=$(printf 'tb3-%02d' "$ROBOT_NUMBER")
bash find_robot.sh "$ROBOT_USER"
```

예시 터미널:

```bash
bash find_robot.sh tb3-52
```

출력에서 **NAME이 내 로봇 이름인 행**의 IP를 사용한다. 전체 목록은 `bash find_robot.sh`다. 배포본은 정확한 이름을 비교하므로 `tb3`만 넘기면 일치 실패 안내와 전체 후보가 나온다. `.local`이 막혀도 이 스크립트로 찾을 수 있어, KANT에서는 이 방법을 먼저 쓴다.

## 3. ping → SSH

`ROBOT_IP`는 방금 찾은 값으로 바꾼다. 아래 `10.2.160.71`은 52번이 이번 부팅에서 받은 주소이며, 같은 주소를 고정 설정에도 추가했다. 다른 장비는 실제 검색 결과를 사용한다. 새 터미널에서는 변수를 다시 설정한다.

```bash
ROBOT_IP="10.2.160.71"
ROBOT="${ROBOT_USER}@${ROBOT_IP}"
ping -I "$WIFI_INTERFACE" -c 3 "$ROBOT_IP"
ssh "$ROBOT"
```

예시 터미널:

```bash
ping -I wlp128s20f3 -c 3 10.2.160.71
ssh tb3-52@10.2.160.71
```

로그인한 **로봇 SSH 창**에서 확인한다. `hostname`은 `tb3-52`여야 한다. ping 성공만으로 내 로봇이라고 판단하지 않는다.

```bash
hostname
hostname -I
```

## 4. 고정 IP 추가 · 처음 한 번

**2026-12-14 확인 완료: `tb3-52` · `10.2.160.71/23` · DHCP 유지 · 동일 주소 고정 추가 · SSH 재접속 성공.**

설정 파일: `/etc/netplan/50-cloud-init.yaml`. 백업: 로봇의 `~/netplan_backup_20261214_152234.yaml`. 재부팅 후의 동작은 아직 별도로 시험하지 않았다.

부록 27~28쪽의 방법이다. 확인한 현재 주소로 `ROBOT`을 설정한 **노트북**에서 실행한다. 다른 장비는 강사에게 배정받은 주소만 사용한다.

```bash
cd ~/l1_materials/tb3_setup
scp set_fixed_ip.sh "$ROBOT:~/" && ssh -t "$ROBOT" 'bash ~/set_fixed_ip.sh 10.2.160.71'
```

스크립트는 기존 netplan을 백업하고 **DHCP를 유지한 채** `10.2.160.71/23`을 추가한다. 다른 기기의 사용이 감지되면 중단한다. 응답이 없다는 것만으로 공유기의 DHCP 배정 범위에서 제외됐다는 뜻은 아니다.

적용 후 노트북에서 새 주소로 ping·SSH를 다시 확인한다.

```bash
ping -c 3 10.2.160.71
ssh tb3-52@10.2.160.71
# 로그인한 로봇에서
bash ~/set_fixed_ip.sh --show
```

`고정 주소: ['10.2.160.71/23']`과 `hostname`이 확인되면 완료다. 로봇에서 `bash ~/set_fixed_ip.sh --remove`로 추가 주소를 지울 수 있다. 노트북의 `ROBOT`·`ROS_STATIC_PEERS`도 같은 주소를 사용한다.

```bash
# 노트북의 각 ROS 터미널 · 52번 예시
export ROBOT=tb3-52@10.2.160.71
export ROS_STATIC_PEERS=10.2.160.71
ssh "$ROBOT"
```

## TurtleRider

```bash
cd ~/Documents/KANT/TurtleRider
./run.sh
```

번호 `52` 하나만 입력하면 `tb3-52`·사용자명·도메인 `82`를 정하고, 수업용 검색 스크립트 → IP → ping → SSH 확인을 진행한다. 연결되면 플레이가 나타난다. 인증 후에도 로봇 이름을 확인하며 다른 번호의 검색 결과는 사용하지 않는다.

`.local`은 해당 Wi-Fi에서 mDNS가 통할 때의 보조 수단이다. `getent ahostsv4 tb3-52.local`로 조회할 수 있으면 `ssh tb3-52@tb3-52.local`도 가능하다. KANT에서는 mDNS 설정을 반복하기보다 2번으로 현재 IP를 찾는다.
