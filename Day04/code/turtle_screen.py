#!/usr/bin/env python3
"""Capture one X11 display and draw its outlines in turtlesim."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import cv2
import numpy as np
from PIL import ImageGrab


MONITOR = re.compile(
    r'^\s*\d+:\s+(\S+)\s+(\d+)/\d+x(\d+)/\d+([+-]\d+)([+-]\d+)',
    re.MULTILINE,
)


def active_displays():
    result = subprocess.run(
        ['xrandr', '--listactivemonitors'], check=True, capture_output=True, text=True,
    )
    displays = []
    for name, width, height, x, y in MONITOR.findall(result.stdout):
        width, height, x, y = map(int, (width, height, x, y))
        displays.append((name.lstrip('+*'), (x, y, x + width, y + height)))
    return displays


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--monitor', type=int, default=1, help='화면 번호 (기본 1)')
    parser.add_argument('--list', action='store_true', help='활성 화면 번호 표시')
    parser.add_argument('--delay', type=float, default=0, help='캡처 전 대기 시간(초)')
    parser.add_argument('--region', action='store_true', help='캡처한 화면에서 그릴 영역 선택')
    parser.add_argument('--colors', type=int, choices=range(1, 17), default=12, metavar='1-16')
    parser.add_argument('--resolution', type=int, choices=range(8, 321), default=256, metavar='8-320')
    args = parser.parse_args()
    if args.monitor < 1 or not 0 <= args.delay <= 300:
        parser.error('화면 번호는 1 이상, 대기 시간은 0~300초로 지정하세요.')

    if not os.environ.get('DISPLAY') or os.environ.get('XDG_SESSION_TYPE') == 'wayland':
        parser.exit(1, '캡처하려는 컴퓨터의 X11 그래픽 터미널에서 실행하세요.\n')
    try:
        displays = active_displays()
        if not displays:
            parser.exit(1, '활성 디스플레이를 찾을 수 없습니다.\n')
        if args.list:
            for number, (name, (x, y, right, bottom)) in enumerate(displays, start=1):
                print(f'{number}: {name} ({right - x}×{bottom - y}, 위치 {x},{y})')
            return 0
        if args.monitor > len(displays):
            parser.exit(1, f'{args.monitor}번 화면이 없습니다. --list로 화면 번호를 확인하세요.\n')
        name, bounds = displays[args.monitor - 1]
        print(f'{args.monitor}번 화면 ({name})을 캡처합니다.', flush=True)
        if args.delay:
            time.sleep(args.delay)
        with TemporaryDirectory(prefix='turtle-screen-') as directory:
            screenshot = Path(directory) / 'screen.png'
            capture = ImageGrab.grab(bbox=bounds, xdisplay=os.environ['DISPLAY'])
            if args.region:
                preview = capture.copy()
                preview.thumbnail((1100, 700))
                window = 'Select the image area - Enter: Confirm | Esc: Cancel'
                try:
                    x, y, width, height = cv2.selectROI(
                        window, cv2.cvtColor(np.asarray(preview), cv2.COLOR_RGB2BGR),
                        showCrosshair=False, fromCenter=False,
                    )
                finally:
                    cv2.destroyAllWindows()
                if width == 0 or height == 0:
                    return 0
                sx, sy = capture.width / preview.width, capture.height / preview.height
                capture = capture.crop((round(x * sx), round(y * sy),
                                        round((x + width) * sx), round((y + height) * sy)))
            capture.save(screenshot)
            drawer = Path(__file__).resolve().with_name('turtle_photo.py')
            return subprocess.run([
                sys.executable, str(drawer), str(screenshot),
                '--colors', str(args.colors), '--resolution', str(args.resolution),
            ], check=False).returncode
    except KeyboardInterrupt:
        return 130
    except subprocess.CalledProcessError as error:
        parser.exit(1, f'화면 목록을 가져올 수 없습니다. {error.stderr.strip()}\n')
    except (OSError, cv2.error) as error:
        parser.exit(1, f'화면을 캡처할 수 없습니다. {error}\n')


if __name__ == '__main__':
    raise SystemExit(main())
