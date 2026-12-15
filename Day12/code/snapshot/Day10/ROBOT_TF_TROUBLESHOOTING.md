# 자율주행 중 TF 시간 지연 — 2026-12-14

[자율주행 실행 방법](ROBOT_NAVIGATION.md)에서 발생한 오류와 실제 대응 기록이다.

## 증상

주행 도중 아래 오류로 목표가 중단됐다. `102`는 경로 추종 중 TF 변환 오류다.

```text
Transform data too old when converting from map to odom
Unable to transform robot pose into global plan's frame
status: 6, error_code: 102, succeeded: false
```

LiDAR 데이터가 늦으면 Collision Monitor가 일시적으로 로봇을 정지시키는 경고도 발생했다.

## 확인한 내용

| 측정 항목 | 관측 결과 |
|---|---|
| 노트북·로봇 시계 | 양쪽 NTP 동기화 정상, SSH 왕복 시간으로 추정한 시계 차이 약 0.04초 |
| 로봇 내부 TF 수신 지연 | 비교 측정 중 최대 약 0.29초 |
| 노트북 TF 수신 지연 | 같은 비교에서 Reliable 최대 약 2.75초, Best Effort 최대 약 0.21초 |

**무선망에서 DDS Reliable 방식으로 TF를 전달할 때 생기는 지연이 주요 의심 원인이다.** 위 비교는 진단용 측정이며, 무선 손실·재전송 자체를 직접 측정한 결과는 아니다.

## 실제 대응

1. 정지 위치를 보존하고 Nav2를 독립 프로세스(`use_composition:=False`)로 재실행했다. 이후에도 TF 오류가 한 번 더 발생했다.
2. 위치·센서 갱신이 정상으로 돌아온 뒤 **저장된 같은 목표**를 재전송해 도착했다. Collision Monitor와 센서 지연 시 취소 기능은 유지했다.
3. 초기 피드백의 `Remaining 0.0`은 도착 판정에서 제외하고, 최종 결과 `status: 4`, `error_code: 0`, `succeeded: true`를 확인했다.

재시도 명령은 PC에서 실행한다. 로봇의 정지와 LiDAR·현재 위치 갱신을 먼저 확인하고, 기존 지도와 Nav2를 유지한다.

```bash
python3 "$HOME/Documents/KANT/Day10/code/navigate_farthest.py" \
  --prefix "$HOME/map_room2" --retry-goal --execute
```

장비·지도·폴더 경로는 본인 값으로 바꾼다. 이미 이동한 뒤 Nav2까지 재시작하면 **현재 위치를 다시 설정**해야 한다.

## 결과와 한계

계획 경로 약 2.06m인 목표 도착과 출발 위치 복귀 모두 성공했다. 복귀는 약 28초였고, RViz의 `reached`, 결과 JSON의 성공 상태, 사용자의 실물 확인이 일치했다. **간헐적인 TF 전송 지연은 남아 있어 근본 해결 완료로 보지는 않는다.**

결과 파일: `~/map_room2_navigation_result.json`, `~/map_room2_return_result.json`.

첨부 화면의 저장 확인 창은 RViz 표시 설정(`.rviz`) 저장 여부다. 앞서 저장한 지도(`.yaml`·`.pgm`)와는 별개다.
