# Day12 코드와 검증 기록

2026-12-15 TurtleRider 추가 작업의 로컬 보존본이다. 계속 개발할 원본은 [루트 TurtleRider](../../TurtleRider/)다. 이 문서를 만드는 동안 로봇 명령·전원 조작·펌웨어 업로드는 실행하지 않았다.

## 코드 보존본

- [프로그램·사용법](snapshot/TurtleRider/README.md): Python 서버와 웹 UI, ROS 연결, 주행·지도, 팔·전원 기능.
- [앱 상태와 요청](snapshot/TurtleRider/engine.py), [ROS 전달](snapshot/TurtleRider/robot.py), [팔 모델](snapshot/TurtleRider/manipulator.py).
- [OpenCR 토크 전환](snapshot/TurtleRider/manipulator_firmware/ArmTorque.h)과 [검증한 TRARM4 매니페스트](snapshot/TurtleRider/manipulator_firmware/manifest.json).
- [최신 팔 제어기](snapshot/TurtleRider/manipulator_hardware/turtlebot3_manipulation_hardware/)와 [격리 빌드·캐시](snapshot/TurtleRider/manipulator_build.py).
- [전원 처리](snapshot/TurtleRider/robot_power.py), [세션·전원 검사](snapshot/TurtleRider/tests/test_session_power.py).
- [영점 보정 공용 빌더](snapshot/Day11/code/manipulator_joint1_zero/build.py): 펌웨어 빌더가 사용하는 원래 상대 경로를 유지하려고 Day11 경로도 함께 보존했다.

필요한 모듈·웹 파일·설정·제어 패키지·관련 펌웨어를 함께 보존했다. 인증 파일, 개인 연결 설정, 세션 폴더와 캐시는 제외했다. 펌웨어 파일이 있다고 자동으로 업로드되는 것은 아니다. 수동 업로드·보드 재시작에는 새 허용이 필요하다. Arduino 도구 캐시와 ROS 설치 자체는 이 보존본에 포함하지 않는다.

로봇 명령 없는 보존본 데모:

```bash
cd Day12/code/snapshot/TurtleRider
./run.sh --demo --port 8775
```

실물 작업은 유지보수 중인 루트 TurtleRider에서 이어간다. 보존본의 예전 경로·로봇 주소·관절 자세를 현재 값으로 단정하지 않는다.

## 검증 자료

| 파일 | 의미 |
|---|---|
| [원본 부록 결과](evidence/appendix_result.json) | 팔·그리퍼·종이컵 시험 단계별 결과 |
| [보정 동작 결과](evidence/joint1_motion_result.json) | 새 영점·좌우 15°·받침 복귀 |
| [최초 TRARM4 실물 결과](evidence/trarm4_physical_result.json) | On/Off 약 4초, 바퀴 속도 0, 마지막 Off |
| [연결 유실 시험](evidence/trarm4_physical_linkloss.json) | 노트북 3초 일시 정지 중 토크·자세 유지 |
| [압축 전환 기록](evidence/physical_trial.jsonl.gz) | 당시 UI 상태·관절값 원시 기록 |
| [로컬 검사](evidence/local_feature_tests.log) | 최신 슬라이더·준비·세션·전원 단위 검사 21개 |
| [이전 종료 요청](evidence/power_earlier_accepted.log) | 이전 구현의 접수 기록. 최신 전원 코드의 실물 완료 증거는 아님 |
| [이후 인증 오류](evidence/power_later_auth_failure_1.log) | 로봇 SSH 인증이 거절된 기록 |

최초 실물 결과의 받침 자세는 최신 코드의 0°·집게 80% Off 자세와 다르다. 최신 슬라이더·새 Off 자세·전원 경로는 실물 후속 확인이 필요하다.

[source_manifest.json](source_manifest.json)은 보존 파일별 SHA-256과 크기를 담는다. [collect_snapshot.py](collect_snapshot.py)는 원본을 다시 복사하므로, 이 날짜의 기록을 유지하려면 다시 실행하지 않는다. [render_results.py](render_results.py)는 압축 실물 로그에서 본문 그림을 재생성하며 로봇에 연결하지 않는다.

```bash
python3 Day12/code/render_results.py
```
