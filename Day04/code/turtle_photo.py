#!/usr/bin/env python3
"""Trace a photo’s outlines in an already running turtlesim."""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby
from math import hypot
from pathlib import Path
import time

import cv2
import numpy as np
from PIL import Image, ImageOps
import rclpy
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from turtlesim.srv import SetPen, Spawn, TeleportAbsolute


CANVAS_CENTER = 5.5
DRAWING_SIZE = 9.4


def trace_paths(edges):
    neighbors = defaultdict(set)
    for first, second in edges:
        neighbors[first].add(second)
        neighbors[second].add(first)

    # Start with endpoints and follow the most continuous direction at junctions.
    for start in sorted(neighbors, key=lambda point: (len(neighbors[point]) != 1, point)):
        while neighbors[start]:
            path = [start]
            point = start
            while neighbors[point]:
                if len(path) == 1 or len(neighbors[point]) == 1:
                    next_point = min(neighbors[point])
                else:
                    previous = path[max(0, len(path) - 4)]
                    dx, dy = point[0] - previous[0], point[1] - previous[1]
                    next_point = max(
                        sorted(neighbors[point]),
                        key=lambda end: (
                            dx * (end[0] - point[0]) + dy * (end[1] - point[1])
                        ) / hypot(end[0] - point[0], end[1] - point[1]),
                    )
                neighbors[point].remove(next_point)
                neighbors[next_point].remove(point)
                path.append(next_point)
                point = next_point
                if point == start:
                    break
            yield path


def color_region_outlines(rgb, foreground, limit):
    hue, saturation, value = cv2.split(cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV))
    red = ((hue < 11) | (hue >= 170)) & (saturation >= 90) & (value >= 95)
    yellow = (hue >= 19) & (hue < 34) & (saturation >= 75) & (value >= 165)
    green = (hue >= 31) & (hue < 92) & (saturation >= 65) & (value >= 70)
    cream = (saturation <= 62) & (value >= 202)
    regions = [
        ((222, 62, 43), red),
        ((255, 213, 53), yellow & ~green),
        ((116, 183, 54), green),
        ((255, 248, 226), cream),
    ]
    kernel = np.ones((3, 3), np.uint8)
    interior = cv2.erode(foreground, kernel).astype(bool)
    outlines = {}
    for ink, selected in regions:
        mask = (selected & interior).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel) & interior
        contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL,
                                       cv2.CHAIN_APPROX_SIMPLE)
        lines = []
        for contour in contours:
            _, _, width, height = cv2.boundingRect(contour)
            # A narrow strip of sauce may be long even when it has little area.
            if max(width, height) < 5 or cv2.contourArea(contour) < 3:
                continue
            points = cv2.approxPolyDP(contour, 0.65, True).reshape(-1, 2)
            if len(points) >= 3:
                lines.append(np.vstack((points, points[0])))
        if lines:
            outlines[ink] = lines
    return dict(sorted(outlines.items(), key=lambda item: sum(
        cv2.arcLength(line, False) for line in item[1]
    ), reverse=True)[:limit])


def image_strokes(path, resolution, colors):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert('RGBA')
        image.thumbnail((resolution, resolution), Image.Resampling.LANCZOS)
    white = Image.new('RGBA', image.size, 'white')
    image = Image.alpha_composite(white, image).convert('RGB')
    rgb = np.asarray(image)
    height, width = rgb.shape[:2]
    step = DRAWING_SIZE / max(width, height)
    left = CANVAS_CENTER - width * step / 2
    top = CANVAS_CENTER + height * step / 2

    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    lab = cv2.bilateralFilter(lab, 7, 30, 2)
    detail = cv2.Canny(cv2.GaussianBlur(lab, (3, 3), 0.65), 30, 75, L2gradient=True)
    paths = []
    foreground = None
    border = np.concatenate((rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]))

    if np.mean(np.min(border, axis=1) >= 235) >= 0.65:
        # Trace the silhouette once on photos with a sufficiently white backdrop.
        mask = (np.min(rgb, axis=2) < 225).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        foreground = np.zeros_like(mask)
        min_area = max(8, width * height * 0.001)
        for contour in contours:
            if cv2.contourArea(contour) >= min_area:
                paths.append((contour.reshape(-1, 2), True, 0.65))
                cv2.drawContours(foreground, [contour], -1, 1, cv2.FILLED)
        if paths:
            interior = cv2.erode(foreground, np.ones((3, 3), np.uint8))
            detail[interior == 0] = 0

    points = {(int(x), int(y)) for y, x in zip(*np.nonzero(detail))}
    edges = []
    for x, y in sorted(points):
        for dx, dy in ((1, 0), (0, 1), (1, 1), (-1, 1)):
            end = (x + dx, y + dy)
            if end not in points:
                continue
            # Keep diagonal connections when no orthogonal connection exists.
            if dx and dy and ((x + dx, y) in points or (x, y + dy) in points):
                continue
            edges.append(((x, y), end))
    for path in trace_paths(edges):
        curve = np.asarray(path, dtype=np.float32)
        closed = path[0] == path[-1]
        paths.append((curve[:-1] if closed else curve, closed, 0.7))

    if colors > 1:
        # White page space should not consume the palette on a screen capture.
        samples = rgb[np.min(rgb, axis=2) < 235]
        if samples.size:
            swatch = Image.fromarray(samples.reshape(1, -1, 3))
            seed = swatch.quantize(colors=colors, dither=Image.Dither.NONE)
            # Keep white available for sampling, but derive the inks from the subject.
            ink_count = len(seed.getcolors())
            seed_colors = seed.getpalette()[:3 * ink_count]
            seed_colors.extend([255, 255, 255] * (256 - ink_count))
            seed.putpalette(seed_colors)
            indexed = image.quantize(palette=seed, dither=Image.Dither.NONE)
        else:
            indexed = image.quantize(colors=colors, dither=Image.Dither.NONE)
            ink_count = colors
        indices = np.asarray(indexed)
        palette = np.asarray(indexed.getpalette()).reshape(-1, 3)
        luma = palette @ np.array([0.299, 0.587, 0.114])
        # Preserve pale chromatic surfaces beside neutral shadows or white.
        priority = 255 - luma + 1.6 * np.ptp(palette, axis=1)
        priority[ink_count:] = -1

    strokes = defaultdict(list)
    for points, closed, epsilon in paths:
        curve = np.asarray(points, dtype=np.float32)
        if closed:
            curve = (np.roll(curve, 1, axis=0) + 2 * curve + np.roll(curve, -1, axis=0)) / 4
        else:
            curve[1:-1] = (curve[:-2] + 2 * curve[1:-1] + curve[2:]) / 4
        simplified = cv2.approxPolyDP(curve, epsilon, closed).reshape(-1, 2)
        if len(simplified) < (3 if closed else 2):
            continue
        if closed:
            simplified = np.vstack((simplified, simplified[0]))
        line = [(left + (float(x) + 0.5) * step, top - (float(y) + 0.5) * step)
                for x, y in simplified]
        if colors == 1:
            strokes[(0, 0, 0)].append(line)
            continue

        starts, ends = simplified[:-1], simplified[1:]
        samples = np.rint(starts[:, None, :] + (ends - starts)[:, None, :]
                          * np.array([0.25, 0.5, 0.75])[None, :, None]).astype(int)
        x = np.clip(samples[..., 0, None] + [-2, -1, 0, 1, 2], 0, width - 1)
        y = np.clip(samples[..., 1, None] + [-2, -1, 0, 1, 2], 0, height - 1)
        nearby = indices[y[..., :, None], x[..., None, :]].reshape(len(starts), 3, -1)
        choices = np.take_along_axis(nearby, priority[nearby].argmax(axis=-1)[..., None],
                                     axis=-1).squeeze(-1)
        picks = [
            int(np.bincount(sample[sample < ink_count], minlength=ink_count).argmax())
            for sample in choices
        ]
        start = 0
        for pick, run in groupby(picks):
            end = start + sum(1 for _ in run)
            ink = tuple(int(round(value * 0.78)) for value in palette[pick])
            strokes[ink].append(line[start:end + 1])
            start = end

    if colors > 1 and foreground is not None and foreground.any():
        accents = color_region_outlines(rgb, foreground, colors - 1)
        if accents:
            structural_inks = sorted(strokes, key=lambda ink: sum(map(len, strokes[ink])),
                                     reverse=True)
            keep = structural_inks[:colors - len(accents)]
            canvas_strokes = defaultdict(list)
            for ink, lines in strokes.items():
                nearest = min(keep, key=lambda target: sum(
                    (a - b) ** 2 for a, b in zip(ink, target)
                ))
                canvas_strokes[nearest].extend(lines)
            for ink, lines in accents.items():
                canvas_strokes[ink].extend([
                    [(left + (float(x) + 0.5) * step, top - (float(y) + 0.5) * step)
                     for x, y in line]
                    for line in lines
                ])
            strokes = canvas_strokes

    return strokes, 2


def call(node, client, request):
    future = client.call_async(request)
    rclpy.spin_until_future_complete(node, future, executor=node.executor, timeout_sec=3)
    if not future.done():
        raise RuntimeError(f'Service timed out: {client.srv_name}')
    return future.result()


def draw_color(turtle, color, strokes, width, park_x):
    node = Node(f'{turtle}_brush')
    executor = SingleThreadedExecutor()
    executor.add_node(node)
    try:
        pen = node.create_client(SetPen, f'{turtle}/set_pen')
        teleport = node.create_client(TeleportAbsolute, f'{turtle}/teleport_absolute')
        for service in (pen, teleport):
            if not service.wait_for_service(timeout_sec=5):
                raise RuntimeError(f'Service unavailable: {service.srv_name}')

        lift = SetPen.Request(off=1)
        ink = SetPen.Request(r=color[0], g=color[1], b=color[2], width=width)

        for (start_x, start_y), *rest in strokes:
            call(node, pen, lift)
            call(node, teleport, TeleportAbsolute.Request(x=start_x, y=start_y))
            time.sleep(0.032)  # Let the GUI apply this queued teleport with the pen up.
            call(node, pen, ink)
            for x, y in rest:
                call(node, teleport, TeleportAbsolute.Request(x=x, y=y))
                time.sleep(0.032)

        call(node, pen, lift)
        call(node, teleport, TeleportAbsolute.Request(x=park_x, y=0.25))
        print(f'{turtle} RGB{color}: {len(strokes)}획 완료', flush=True)
    finally:
        executor.shutdown()
        node.destroy_node()


def draw_photo(strokes, pen_width):
    node = Node('photo_setup')
    try:
        spawn = node.create_client(Spawn, 'spawn')
        if not spawn.wait_for_service(timeout_sec=5):
            raise RuntimeError(
                '실행 중인 turtlesim을 찾지 못했습니다. '
                '같은 ROS_DOMAIN_ID에서 ros2 run turtlesim turtlesim_node를 먼저 실행하세요.'
            )

        jobs = []
        for index, (color, lines) in enumerate(strokes.items()):
            turtle = f'turtle{index + 1}'
            park_x = 11.0 * (index + 1) / (len(strokes) + 1)
            existing_pen = node.create_client(SetPen, f'{turtle}/set_pen')
            try:
                exists = existing_pen.wait_for_service(timeout_sec=0.25)
            finally:
                node.destroy_client(existing_pen)
            if not exists:
                response = call(node, spawn, Spawn.Request(x=park_x, y=0.25, name=turtle))
                if response.name != turtle:
                    raise RuntimeError(f'{turtle} 생성에 실패했습니다.')
            jobs.append((turtle, color, lines, park_x))

        with ThreadPoolExecutor(max_workers=len(jobs)) as workers:
            futures = [
                workers.submit(draw_color, turtle, color, lines, pen_width, park_x)
                for turtle, color, lines, park_x in jobs
            ]
            for future in futures:
                future.result()
    finally:
        node.destroy_node()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path, help='PNG, JPEG 또는 Pillow에서 읽을 수 있는 이미지')
    parser.add_argument('--colors', type=int, choices=range(1, 17), default=8,
                        metavar='1-16', help='최대 잉크 색상 수 (기본 8, 1은 검정 선화)')
    parser.add_argument('--resolution', type=int, choices=range(8, 321), default=192,
                        metavar='8-320', help='긴 변의 최대 샘플 수 (기본 192)')
    args = parser.parse_args()

    try:
        strokes, pen_width = image_strokes(args.image, args.resolution, args.colors)
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        parser.exit(1, f'이미지를 읽을 수 없습니다. {error}\n')

    if not strokes:
        parser.exit(1, '이미지에서 그릴 만한 윤곽선을 찾지 못했습니다.\n')

    print(f'거북이 {len(strokes)}마리, 총 {sum(map(len, strokes.values()))}획', flush=True)
    rclpy.init()
    try:
        draw_photo(strokes, pen_width)
        print('그리기 완료.', flush=True)
        return 0
    except KeyboardInterrupt:
        return 130
    except (OSError, RuntimeError) as error:
        parser.exit(1, f'{error}\n')
    finally:
        rclpy.try_shutdown()


if __name__ == '__main__':
    raise SystemExit(main())
