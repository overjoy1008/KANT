# 로봇 검색 스크립트

`find_robot.sh`는 수업 배포본 `~/l1_materials/tb3_setup/find_robot.sh`의 복사본이다. 로컬 교재인 매니퓰레이션 부록 22·24·26쪽에서 사용한다.

프로그램은 노트북의 수업 배포본을 먼저 사용하고, 없으면 이 복사본을 사용한다. 같은 Wi-Fi만 검색하며 sudo는 사용하지 않는다. `ping`, `ip`, `dig`, `ssh-keyscan`, Python 3가 필요하다. `dig`가 없으면 `sudo apt install dnsutils`로 준비한다.

```bash
bash find_robot.sh tb3-52  # 정확한 이름으로 52번 검색
bash find_robot.sh         # 감지되는 로봇 전체 목록
```

배포본의 인자는 접두어가 아닌 정확한 이름 또는 MAC이다. `tb3`만 넘기면 정확히 일치하는 행을 못 찾았다고 출력하며 아래에 전체 후보가 나온다. 프로그램은 `tb3-52`처럼 전체 이름을 전달하고 일치한 행만 사용한다. SSH 로그인 뒤에도 `hostname`을 확인한다.
