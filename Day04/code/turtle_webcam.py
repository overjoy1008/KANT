#!/usr/bin/env python3
"""Take a webcam photo and draw it in turtlesim."""

import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import cv2


def capture_photo(camera_index, destination):
    camera = cv2.VideoCapture(camera_index)
    window = 'Turtlesim Webcam - Space: Capture | Q / Esc: Cancel'
    preview_open = False
    black_since = None
    try:
        if not camera.isOpened():
            raise RuntimeError(f'카메라 {camera_index}번을 열 수 없습니다.')

        while True:
            ok, frame = camera.read()
            if not ok:
                raise RuntimeError('카메라에서 화면을 읽을 수 없습니다.')
            if frame.max() == 0:
                now = time.monotonic()
                if black_since is None:
                    black_since = now
                elif now - black_since >= 3:
                    raise RuntimeError(
                        f'/dev/video{camera_index}에서 3초 이상 완전히 검은 영상이 들어옵니다. '
                        '카메라 프라이버시 스위치와 렌즈 셔터를 확인하세요.'
                    )
            else:
                black_since = None
            cv2.imshow(window, frame)
            preview_open = True
            key = cv2.waitKey(20) & 0xFF
            if key in (27, ord('q'), ord('Q')) or cv2.getWindowProperty(
                window, cv2.WND_PROP_VISIBLE
            ) < 1:
                return False
            if key == ord(' ') and black_since is None:
                if not cv2.imwrite(str(destination), frame):
                    raise RuntimeError('촬영한 사진을 임시 파일에 저장할 수 없습니다.')
                return True
    finally:
        camera.release()
        if preview_open:
            cv2.destroyAllWindows()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--camera', type=int, default=0, help='웹캠 번호 (기본 0)')
    parser.add_argument('--colors', type=int, choices=range(1, 17), default=8,
                        metavar='1-16', help='최대 잉크 색상 수 (기본 8, 1은 검정 선화)')
    parser.add_argument('--resolution', type=int, choices=range(8, 321), default=192,
                        metavar='8-320', help='긴 변의 최대 샘플 수 (기본 192)')
    args = parser.parse_args()

    drawer = Path(__file__).resolve().with_name('turtle_photo.py')
    try:
        with TemporaryDirectory(prefix='turtle-webcam-') as directory:
            photo = Path(directory) / 'capture.png'
            if not capture_photo(args.camera, photo):
                return 0
            return subprocess.run([
                sys.executable, str(drawer), str(photo),
                '--colors', str(args.colors), '--resolution', str(args.resolution),
            ], check=False).returncode
    except KeyboardInterrupt:
        return 130
    except (RuntimeError, OSError, cv2.error) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    raise SystemExit(main())
