#!/bin/bash
# 픽셀 아트 로봇팔 - turtlesim 1팀 미션용 (거북이 여러 마리가 위아래로 나눠 그림)
#   bash team1_part.sh          그리기
#   DRY=1 bash team1_part.sh    거북이 화면 없이 위치, 획 수만 확인

export TEAM=1           # 팀 번호 (1~6)
export NAME=team${TEAM}_turtle   # 거북이 이름: team1_turtle1, team1_turtle2, ... team1_turtle10
                                 # 끝나면 team1_turtle1만 남고 나머지는 사라짐
export TURTLES=10       # 함께 그릴 거북이 수 (많을수록 빠름)

# 구역 안 위치 (구역 좌표: 가로 0~3, 세로 0~4)
export SIZE=3.8         # 그림 높이 (구역 높이 4 중 3.8 사용)
export CX=1.5           # 그림 중심 가로 위치
export CY=2.0           # 그림 중심 세로 위치

# 1000x1000 캔버스 기준 팀 영역 (튜터님 공지): "왼쪽아래x 왼쪽아래y 오른쪽위x 오른쪽위y"
#   1팀 1 12 7 20 | 2팀 8 12 14 20 | 3팀 15 12 21 20
#   4팀 1 1 7 9    | 5팀 8 1 14 9   | 6팀 15 1 21 9
# 비워 두면 화면 크기를 재서 500x500 기준 표를 자동으로 늘려 씀
export AREA="1 12 7 20"

python3 - <<'PY'
import os, sys, time, math

ZONES = {1: (0.5, 6.0), 2: (4.0, 6.0), 3: (7.5, 6.0),
         4: (0.5, 0.5), 5: (4.0, 0.5), 6: (7.5, 0.5)}
GRID = ".......................................lllll...............|.....................................llggfffll.............|...................................llgggggffedl............|..................................llgggggffeeddl...........|................................lllggggggffeedcl...........|...............................lgglgggggffeeddcbl..........|.............................llggglggggfffeedccbl..........|............................lggggglfffffeeeddcbbl..........|..........................llgggggglffffeeeddcbbbl..........|........................llgggggggfleeeeedddccbbbl..........|.......................lgggggggfffledddddccbbbbcl..........|.....................llgggggggffffeldddcccbbbbblcl.........|....................lgggggggffffeeedlcccbbbbbbldcl.........|..................llgggggggfffeeeedddlbbbbbbcldddcl........|................llgggggggffffeeedddcccllllllleedddl........|...............lggggggggfffeeeedddccbbblddelllllllll.......|.............llgggggggffffeeedddcccbbbbbldlfffffffffllll...|............lgggggggffffeeeeddcccbbbbbbl.lffllffffffllffl..|..........lllggggggffffeeedddcccbbbbbll..lelfeleeeeleelel..|......llllfffllggffffeeedddcccbbbbbbl....llgfdcleeleeecll..|....llggggffeeelffffeeedddccbbbbbbll.....llgfdblddleeedcl..|...lggggggffeeddlfeeedddcccbbbbbll........lfecblccldeedcl..|..lggggggfffeeddcleedddccbbbbbbl..........lfecblbbbleeel...|.lgggggggfffeeddcldddcccbbbbbll...........lfeccllllleeedl..|.lggggggfffeeddccclcccbbbbbbl.............lfdbllll..leedl..|lggggggfffeeeddccblccbbbbbll.............lfedl.......ledl..|lggggffffeeeddccbbblbbbbbl...............lfecl.......leedl.|lfffffffeeedddccbbblbbbll................lfell.......lllll.|lffffffeeedddccbbbblbll..................lflkmmmmmmmmkkmkm.|lffffeeeedddccbbbbbll....................llkmkkkkmmkkkkkmm.|leeeeeeedddccbbbbbll....................llkkmmmmmmmmmmmmmil|.leeedddddccbbbbbbl.....................lljjjmmmmjjmmmmmjil|.lddddddcccbbbbbbcl.....................llmmmmmmmmmmmmmmiil|..lddcccccbbbbbbblcl.....................ljjjjjjjjjjjjjmim.|...lcccbbbbbbbbblccl......................mjjjjjjjjjjjjmim.|....lbbbbbbbbbclddccl.....................mjjjjjjjjjjjjmim.|.....lbbbbbbcdldddccl.....................mjjjjjjjjjjjjmim.|.....llllllllleedddccl....................mjjjjjjjjjjjjmim.|.....leeeeeeeeeedddccl....................mjjjjjjjjjjjjmim.|......leeeeeeeeedddccl....................mjjjjjjjjjjjjmim.|......leeeeeeeeeedddccl...................mjjjjjjjjjjjjmm..|.......leeeeeeeeedddccl...................mmmmmmmmmmmmmm...|.......leeeeeeeeeedddccl...................................|.......leeeeeeeeeedddccl...................................|........leeeeeeeeeedddcl...................................|........leeeeeeeeeedddccl..................................|.........leeeeeeeeedddccl..................................|.........leeeeeeeeeedddccl.................................|..........leeeeeeeeedddccl.................................|..........leeeeeeeeeedddccl................................|..........leeeeeeeeelllllll................................|...........leeeeeellffffedl................................|...........leeeeelgggggfffel...............................|............leeelggggggfffeel..............................|............leelgggggggfffeedl.............................|.............llgggggggfffeeedcl............................|.............lfgggggggfffeeddcl............................|.............lgggggggfffeeeddcbl...........................|..............lggggffffeeeddccbl...........................|..............lggfffffeeedddccbl...........................|.............lfffffffeeedddccbbl...........................|...........lllfffffeeeedddccbbbblll........................|.........llggleeeeeeeedddccbbbbblggll......................|.........lgggleeeeeeddddccbbbbbdlgggl......................|........lgggggldddddddcccbbbbbblggggl......................|........llggggldddddccccbbbbbbdlgggfl......................|........lflfggglccccccbbbbbbbclggflll......................|........lffllllllcbbbbbbbbbbclllllbbl......................|........lfffffffllcbbbbbbbbcllccbbbbl......................|........lffffffffflldccccclldcccbbbbl......................|.......lfffffffffffflllllldddcccbbbbbll....................|....llllffffffffffffeeeeeddddcccbbbbblflll.................|..llffflffffffffffffeeeeeddddcccbbbbblffffll...............|.lffffflffffffffffffeeeeeddddcccbbbbblffffffl..............|.lfffffflfffffffffffeeeeeddddcccbbbbblffffffl..............|.lfffffflfffffffffffeeeeeddddcccbbbblfffffffl..............|.llffffffllfffffffffeeeeeddddcccbbdlfffffelll..............|.lfllllffffllllfffffeeeeeddddddllllfffelllbbl..............|.lffffflllllfffllllllllllllllllfeelllllbbbbbl..............|.lffffffffffllllllllllllllllllllllcccbbbbbbbl..............|.lffffffffffffffeeeeeeeeedddddddcccccbbbbbbbl..............|.lffffffffffffffeeeeeeeeedddddddcccccbbbbbbbl..............|..llffffffffffffeeeeeeeeedddddddcccccbbbbbll...............|....lllfffffffffeeeeeeeeedddddddcccccbllll.................|.......lllllllffeeeeeeeeedddddddllllll.....................|..............llllllllllllllllll...........................".split("|")    # . 투명, a~g 회색 7단계, h~k 초록 4단계, l 테두리, m 블록 테두리
COLORS = {ch: rgb for ch, rgb in zip("abcdefghijklm", [(40, 40, 40), (73, 73, 73), (106, 106, 106), (140, 140, 140), (173, 173, 173), (206, 206, 206), (240, 240, 240), (30, 95, 30), (52, 140, 48), (92, 180, 72), (150, 220, 120), (18, 18, 18), (15, 50, 15)])}
PX_PER_UNIT = 500 / 11.088            # turtlesim 화면 1단위 = 약 45픽셀

team, name, T = int(os.environ["TEAM"]), os.environ["NAME"], int(os.environ["TURTLES"])
size, cx, cy = (float(os.environ[k]) for k in ("SIZE", "CX", "CY"))
zx, zy = ZONES[team]
R, C = len(GRID), len(GRID[0])
pu = size / R                                     # 그림 픽셀 1칸 = pu 단위
left, top = cx - C * pu / 2, cy + R * pu / 2       # 구역 좌표
width = max(1, math.ceil(pu * PX_PER_UNIT))        # 펜 굵기(화면 픽셀)

def runs(match):
    out = []
    for r, row in enumerate(GRID):
        c = 0
        while c < C:
            if match(row[c]):
                a = c
                while c + 1 < C and match(row[c + 1]): c += 1
                out.append((r, a, c))
            c += 1
    return out

# 같은 색이 이어지는 가로 구간 하나 = 획 하나
phases = [[(ch, x) for ch in COLORS for x in runs(lambda c, ch=ch: c == ch)]]
for ph in phases: ph.sort(key=lambda t: (t[1][0], t[1][1]))   # 위에서 아래로

KX = KY = 1.0                 # 화면 배율: 기본 turtlesim(500x500, 0~11) = 1, 1000x1000(0~22) = 2
def to_screen(r, c):          # 칸 중심 -> 화면 좌표 (구역 표는 0~11 기준이라 화면 크기에 맞춰 늘림)
    return (zx + left + (c + 0.5) * pu) * KX, (zy + top - (r + 0.5) * pu) * KY

AREA = os.environ.get("AREA", "").strip()
if AREA:                                                   # 영역을 화면 좌표로 직접 지정
    ax0, ay0, ax1, ay1 = (float(v) for v in AREA.split())
    q = min((ax1 - ax0) * 0.95 / C, (ay1 - ay0) * 0.95 / R)   # 그림 1칸 = q (화면 좌표)
    gx = (ax0 + ax1) / 2 - C * q / 2; gy = (ay0 + ay1) / 2 + R * q / 2
    def to_screen(r, c): return gx + (c + 0.5) * q, gy - (r + 0.5) * q
    width = max(1, math.ceil(q * PX_PER_UNIT))
    x0s, y0s = to_screen(R - 1, 0); x1s, y1s = to_screen(0, C - 1)
    print(f"[{name}] 영역 {ax0:g},{ay0:g} ~ {ax1:g},{ay1:g} 에 그림: 가로 {x0s:.2f}~{x1s:.2f}, 세로 {y0s:.2f}~{y1s:.2f}, 펜 굵기 {width}")
else:
    lo, hi = (left, top - R * pu), (left + C * pu, top)
    print(f"[{name}] 500x500 기준 {team}팀 구역: 가로 {zx + lo[0]:.2f}~{zx + hi[0]:.2f}, 세로 {zy + lo[1]:.2f}~{zy + hi[1]:.2f} (화면 크기를 재서 늘림)")
total = sum(len(p) for p in phases)
steps = sum(math.ceil(len(p) / T) for p in phases)
print(f"  획 {total}개, 거북이 {T}마리, 예상 {steps * 0.08:.0f}초 안팎")
if os.environ.get("DRY"):
    sys.exit(0)

import rclpy
from rclpy.node import Node
from turtlesim.srv import Spawn, Kill, SetPen, TeleportAbsolute

rclpy.init()
node = Node(f"arm_{name}")
names = [f"{name}{i}" for i in range(1, T + 1)]
name = names[0]

def client(kind, srv):
    c = node.create_client(kind, srv)
    if not c.wait_for_service(timeout_sec=5.0):
        sys.exit(f"{srv} 서비스를 찾지 못했습니다. ROS_DOMAIN_ID={os.environ.get('ROS_DOMAIN_ID', '0')}가 거북이 화면과 같은지 확인하세요.")
    return c

def batch(reqs, timeout=3.0):              # 여러 요청을 한꺼번에 보내고 모두 끝날 때까지 기다림
    futs = [c.call_async(r) for c, r in reqs]
    end = time.time() + timeout
    while not all(f.done() for f in futs) and time.time() < end:
        rclpy.spin_once(node, timeout_sec=0.02)

kill_c, spawn_c = client(Kill, "/kill"), client(Spawn, "/spawn")
batch([(kill_c, Kill.Request(name=n)) for n in names], timeout=1.5)     # 이전 실행에서 남은 거북이 정리
sx, sy = to_screen(R - 1, C // 2)
batch([(spawn_c, Spawn.Request(x=sx, y=sy, theta=1.57, name=n)) for n in names])
pen_c = {n: client(SetPen, f"/{n}/set_pen") for n in names}
tp_c = {n: client(TeleportAbsolute, f"/{n}/teleport_absolute") for n in names}

FRAME = 0.03
BASE = 11.088                 # 기본 turtlesim 화면 한 변 (500픽셀)   # turtlesim은 순간이동을 화면 갱신(약 16 ms) 때 처리하므로 펜을 바꾸기 전에 한 프레임 기다림
def pen(n, color, off):
    r, g, b = COLORS[color]
    return pen_c[n], SetPen.Request(r=r, g=g, b=b, width=width, off=off)
def tp(n, x, y):
    return tp_c[n], TeleportAbsolute.Request(x=x, y=y, theta=1.57)

if not AREA:
    # 화면 크기 재기: 내 거북이를 펜을 든 채 (1000, 1000)으로 보내면 turtlesim이 화면 끝에 붙여 놓음
    from turtlesim.msg import Pose
    got = {}
    node.create_subscription(Pose, f"/{name}/pose", lambda m: got.update(x=m.x, y=m.y), 10)
    batch([pen(name, "a", 1)]); time.sleep(FRAME)
    batch([tp(name, 1000.0, 1000.0)]); time.sleep(0.3)
    got.clear(); end = time.time() + 3
    while not got and time.time() < end:
        rclpy.spin_once(node, timeout_sec=0.05)
    W, H = got.get("x", BASE), got.get("y", BASE)
    KX, KY = W / BASE, H / BASE
    width = max(1, math.ceil(pu * KX * PX_PER_UNIT))
    x0s, y0s = to_screen(R - 1, 0); x1s, y1s = to_screen(0, C - 1)
    print(f"[{name}] 화면 크기 {W:.2f} x {H:.2f} (배율 {KX:.2f}), 그리는 범위: 가로 {x0s:.2f}~{x1s:.2f}, 세로 {y0s:.2f}~{y1s:.2f}, 펜 굵기 {width}")

t0 = time.time()
for pi, phase in enumerate(phases, 1):
    per = math.ceil(len(phase) / T)
    jobs = {n: phase[i * per:(i + 1) * per] for i, n in enumerate(names)}   # 거북이마다 위아래로 띠를 나눠 맡음
    for k in range(per):
        act = [(n, jobs[n][k]) for n in names if k < len(jobs[n])]
        segs = []
        for n, (col, (r, a, b)) in act:
            x0, y = to_screen(r, a); x1, _ = to_screen(r, b)
            segs.append((n, col, x0, x1 + 0.001, y))
        batch([pen(n, col, 1) for n, col, *_ in segs])                       # 펜 들고
        batch([tp(n, x0, y) for n, col, x0, x1, y in segs]); time.sleep(FRAME)  # 시작점으로
        batch([pen(n, col, 0) for n, col, *_ in segs])                       # 펜 내리고
        batch([tp(n, x1, y) for n, col, x0, x1, y in segs]); time.sleep(FRAME)  # 끝점까지 그음
        print(f"\r[{name}] 단계 {pi}/{len(phases)}  {k + 1}/{per}", end="", flush=True)

batch([pen(n, "a", 1) for n in names])
batch([(kill_c, Kill.Request(name=n)) for n in names[1:]])                    # 도우미 거북이 퇴장
ex, ey = to_screen(R - 1, C + 1)
batch([tp(name, ex, ey)])                                                     # 내 거북이는 그림 오른쪽 아래에 남김
print(f"\n[{name}] 완료: {time.time() - t0:.1f}초, ROS_DOMAIN_ID={os.environ.get('ROS_DOMAIN_ID', '0')}")
node.destroy_node(); rclpy.shutdown()
PY
