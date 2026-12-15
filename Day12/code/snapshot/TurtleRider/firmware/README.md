# OpenCR 부저 라디오

사용자가 준 64음만 재생한다. **D major · 1=D4 · 125 BPM · 8분음표 간격 240ms**. 하이픈은 구간 구분이며 추가 쉼표를 넣지 않았다. 각 음은 다음 음까지 240ms 전체를 유지하며 의도적인 쉼을 두지 않는다. 곡은 정지할 때까지 반복한다.

부팅음은 `1 8 5 4 11 5 10 5`를 같은 D4·125 BPM 기준으로 한 번 재생한다(약 1.92초). 모터·센서·버튼 제어는 그대로 두고 `/sound`의 추가 명령 `64=재생`, `65=즉시 정지`, `66=재생 유지`를 넣었다. 보드의 정지 처리는 `noTone()`을 같은 호출 안에서 실행한다. 음은 길이 0의 `tone()`으로 다음 음·명시 정지·부팅음 종료까지 유지한다. 부팅음은 한 번 끝나면 끄고, 라디오는 유지 신호가 끊기면 끈다. 음마다 Wi-Fi 명령을 보내지 않는다. 유지 명령은 약 0.45초마다 한 번이며, 프로그램과 통신이 끊기면 1.5초 뒤 부저를 끈다. 정지 명령은 대기 중인 재생 응답을 기다리지 않고 보낸다. 실제 버튼→부저 지연에는 네트워크 전달 시간이 포함된다.

## 사용자만 시작하는 설치·재생

1. 로봇 연결 후 상단 라디오 ▶를 누르거나 **메뉴 → 부저 기능 설치**를 연다.
2. **설치 시작**을 직접 누른다. 지도·마커를 저장하고 조종·자체 실행한 bringup을 정리한다. 보드 재시작 시 새 부팅음 8음이 한 번 나온다. 설치 중 전원을 유지한다.
3. 설치 후 **플레이 → 라디오 ▶**를 직접 누른다. **■**는 즉시 정지 요청이며, R도 운전과 라디오를 정지한다.

설치·앱 시작·연결·플레이만으로 라디오는 재생되지 않는다. 데모의 라디오는 상태만 흉내 내며 소리를 내지 않는다. 최초 라디오의 실물 재생은 사용자가 정상이라고 확인했다. 이후 부팅 8음·연속음 변경은 가짜 부저에서 검증했고, 제가 실제 보드 업로드·재생을 실행하지 않았다.

Waffle 전용이다. 설치 전 호스트명, 파일 SHA-256, 기존 OpenCR 사용 프로세스, ARM 런타임과 현재 Waffle 모델 정보를 확인한다. 설치 후 소리를 내는 시험 대신 등록 주소 `400`의 프로토콜 표식을 읽어 확인한다. 업로드 파일은 공식 업로더와 같은 `.opencr` 컨테이너이며 원시 `.bin` 앞에 1,288바이트 헤더를 붙인다. 공식 파일 생성기의 결과와 바이트 단위로 일치함을 확인했다. 설치 확인은 로봇의 `~/turtlerider-radio/installed.json`에 기록한다. 다른 도구로 펌웨어를 다시 올렸으면 이 메뉴에서 부저 기능을 다시 설치한다.

원래 공식 Waffle 펌웨어는 설치 시 로봇의 `~/turtlerider-radio/rollback/waffle-official.opencr`에 둔다. 수동 복원이 필요하면 로봇에서 기존 bringup을 종료한 뒤, 설치 폴더의 `opencr_ld`를 사용한다. 다음 명령은 실제 보드를 다시 시작하므로 사용자가 직접 실행한다.

```bash
cd ~/turtlerider-radio/<설치된-해시-폴더>
./opencr_ld /dev/ttyACM0 115200 ../rollback/waffle-official.opencr 1
rm -f ../installed.json
```

## 빌드·가짜 부저 검증

공식 OpenCR 소스 커밋 `68ec75d8a400949580ecf263e0105ea9743b878e`, OpenCR 코어 1.5.3, Dynamixel2Arduino 0.6.0을 사용했다. 변경은 [radio.patch](radio.patch)와 [TurtleRiderRadio.h](TurtleRiderRadio.h)에 있다. 빌드 파일과 ARM 업로더·복구 파일의 체크섬은 [manifest.json](manifest.json)에 보존한다. 공식 바이너리와 사용자 정의 바이너리가 동일하다는 뜻은 아니다. 실물 주행·청음은 사용자 시험으로 남겼다.

```bash
# TurtleRider 폴더에서. 다운로드·컴파일만 하며 보드에 업로드하지 않는다.
python3 firmware/prepare_build.py
python3 firmware/build_radio.py

# 실제 스피커 대신 가짜 tone/noTone으로 검증
PYTHONPATH=. python3 -m pytest -q tests/test_radio.py
# localhost 도메인 223의 가짜 /sound 서버
python3 tests/check_radio_bridge.py
```

템포 참고: [Sweet Child O' Mine · 약 125 BPM](https://songbpm.com/%40guns-n-roses/sweet-child-o-mine-0d0e6dc4-b119-4131-8552-fc7262d9c368). 원곡 음원은 포함하지 않았다.
