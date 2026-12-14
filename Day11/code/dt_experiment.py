"""107페이지의 dt 실험과 같은 시간 동안의 위치 오차를 비교합니다."""

import argparse
import json
import math
from pathlib import Path


def simulate(dt, seconds=None):
    if not math.isfinite(dt) or dt <= 0:
        raise ValueError('dt는 양수여야 합니다.')
    if seconds is None:
        # 강의자료와 동일하게 한 바퀴의 시간을 dt로 나누어 반올림합니다.
        steps = [dt] * round(2 * math.pi / dt)
    else:
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError('seconds는 양수여야 합니다.')
        whole_steps = math.floor(seconds / dt)
        steps = [dt] * whole_steps
        remainder = seconds - whole_steps * dt
        if remainder > 1e-12:
            steps.append(remainder)

    x = y = theta = elapsed = 0.0
    points = [[0.0, 0.0, 0.0]]
    max_position_error = 0.0
    for step in steps:
        x += math.cos(theta) * step
        y += math.sin(theta) * step
        theta += step
        elapsed += step
        # v=1, w=1인 연속 운동의 정확한 위치는 (sin(t), 1-cos(t))입니다.
        error = math.hypot(x - math.sin(elapsed), y - (1 - math.cos(elapsed)))
        max_position_error = max(max_position_error, error)
        points.append([round(elapsed, 9), round(x, 9), round(y, 9)])

    return {
        'dt': dt,
        'steps': len(steps),
        'duration': elapsed,
        'start_gap': math.hypot(x, y),
        'position_error': math.hypot(
            x - math.sin(elapsed), y - (1 - math.cos(elapsed))
        ),
        'max_position_error': max_position_error,
        'points': points,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dt', type=float, nargs='+', default=[1.0, 0.5, 0.1, 0.01])
    parser.add_argument('--seconds', type=float, help='모든 dt를 같은 시간 동안 비교')
    parser.add_argument('--json', type=Path, help='실험 결과와 경로 저장')
    args = parser.parse_args()
    try:
        results = [simulate(dt, args.seconds) for dt in args.dt]
    except ValueError as error:
        parser.error(str(error))

    if args.seconds is None:
        print('107페이지 코드 그대로: round(2*pi/dt)회 반복')
    else:
        print(f'같은 시간 비교: {args.seconds:g}초')
    print('dt(s)   steps   time(s)    start_gap    position_error')
    for result in results:
        print(
            f"{result['dt']:5g}   {result['steps']:5d}   "
            f"{result['duration']:7.3f}   {result['start_gap']:10.6f}   "
            f"{result['position_error']:14.6f}"
        )
    print('start_gap: 출발점과의 거리 / position_error: 같은 시각의 정확한 위치와 차이')
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(results, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    main()
