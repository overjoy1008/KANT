"""Render compact TIL figures from recorded physical telemetry, never a robot."""
from pathlib import Path
import os
import gzip
import json
os.environ.setdefault('MPLCONFIGDIR', '/tmp/kant-day12-matplotlib')
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets'
FONT = FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
plt.rcParams['font.family'] = FONT.get_name()
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['font.size'] = 11


def transition_plot():
    with gzip.open(ROOT / 'code/evidence/physical_trial.jsonl.gz', 'rt') as stream:
        rows = [json.loads(line) for line in stream]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.7), layout='constrained')
    for ax, phase, title, color in zip(axes, ['engaging', 'releasing'],
            ['On: 토크 올리기', 'Off: 토크 내리기'], ['#ba242b', '#38576a']):
        start = next(i for i, row in enumerate(rows) if row['arm']['phase'] == phase)
        stop = next(i for i in range(start + 1, len(rows)) if rows[i]['arm']['phase'] != phase)
        begin = rows[start]['seconds']
        series = rows[start:stop]
        ax.plot([r['seconds'] - begin for r in series], [r['arm']['progress'] for r in series],
                color=color, linewidth=2.3)
        duration = rows[stop]['seconds'] - begin
        ax.set(title=title, xlabel='전환 시작 뒤 관찰 시간 (초)', ylabel='펌웨어 보고 진행률 (%)',
               xlim=(0, 4.6), ylim=(-3, 105), yticks=[0, 25, 50, 75, 100])
        ax.axvline(duration, color=color, alpha=.4, linestyle='--')
        ax.text(.97, .08, f'다음 상태 관찰: {duration:.3f}초', transform=ax.transAxes,
                ha='right', fontsize=11)
        ax.grid(alpha=.18)
        ax.spines[['top', 'right']].set_visible(False)
    fig.suptitle('52번 실물 토크 전환 기록 · TRARM4', fontsize=16)
    fig.savefig(ASSETS / 'manipulator-transition-record.png', dpi=125)
    plt.close(fig)


def architecture():
    fig, ax = plt.subplots(figsize=(11, 4.6), layout='constrained')
    ax.set(xlim=(0, 11), ylim=(0, 4.6));ax.axis('off')
    blocks = [
        (.15, '#f5f2f0', '노트북 · TurtleRider', 'On / Off · 슬라이더 요청\n진행 상태와 실제 위치 표시'),
        (3.85, '#f0f4f7', '라즈베리파이 · ROS 2', '비동기 요청 → 상태 머신\n느린 자세 이동 · 직렬 포트 1개'),
        (7.55, '#fff3ed', 'OpenCR · TRARM4', '약 4초 PWM 상한 전환\n모터 응답 검사 · 연결 감시'),
    ]
    for x, color, title, text in blocks:
        ax.add_patch(FancyBboxPatch((x, 2), 3.3, 1.75, boxstyle='round,pad=.05,rounding_size=.1',
                     facecolor=color, edgecolor='#c5c6ca'))
        ax.text(x+1.65, 3.27, title, ha='center', va='center', fontsize=13, fontweight='bold')
        ax.text(x+1.65, 2.62, text, ha='center', va='center', linespacing=1.8)
    for x in [3.5, 7.2]:
        ax.add_patch(FancyArrowPatch((x, 2.9), (x+.3, 2.9), arrowstyle='-|>', mutation_scale=16, color='#b6232a'))
    ax.text(5.5, 4.24, '연결이 끊겨도 Off 요청으로 바꾸지 않는다', ha='center', fontsize=17, fontweight='bold')
    ax.text(5.5, 1.45, '요청 접수 ≠ 이동 완료 · 상태 토픽과 관절 위치로 완료 확인', ha='center', fontsize=13)
    ax.text(5.5, .78, 'UI 갱신 중단 → 자세 유지(HOLD) · 토크 유지 · 재연결 후 자동 이동 금지', ha='center', fontsize=12, color='#8f1e25')
    ax.text(5.5, .25, '실제 단전·보드 재시작·모터 보호 정지는 별도: 팔 아래 물리적 받침 필요', ha='center', fontsize=10, color='#565b62')
    fig.savefig(ASSETS / 'manipulator-control-flow.png', dpi=125)
    plt.close(fig)


if __name__ == '__main__':
    ASSETS.mkdir(parents=True, exist_ok=True)
    transition_plot();architecture()
    print('Rendered recorded transition plot and implementation diagram.')
