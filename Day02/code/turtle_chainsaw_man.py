#!/usr/bin/env python3
"""Draw two stylized portraits using turtlesim pen and teleport services."""

import time

import rclpy
from rclpy.node import Node
from turtlesim.srv import SetPen, TeleportAbsolute

# Each row is a separate stroke, in local coordinates.
CHAINSAW = [
    [(0.4,0.3),(0.65,1.4),(1.75,2.0),(2.3,2.15),(3.2,1.95),(4.3,1.45),(4.75,0.3)],
    [(1.75,2.0),(2.05,1.03),(2.45,1.55),(2.95,1.02),(3.2,1.95)],
    [(2.45,1.55),(2.65,1.12),(2.48,0.35),(2.15,0.35),(2.24,1.13),(2.45,1.55)],
    [(2.07,2.45),(1.92,3.5),(2.32,4.55),(3.05,4.85),(3.89,4.55),
     (4.21,3.85),(3.92,3.15),(3.69,2.55),(3.19,2.2),(2.07,2.45)],
    [(2.92,4.77),(2.85,5.32),(3.12,5.65),(3.90,5.65),(4.13,5.37),
     (3.96,5.04),(3.44,5.04),(3.34,4.69)],
    [(2.13,4.13),(-0.18,4.89),(-0.35,4.71),(-0.25,4.47),(2.05,3.59)],
    [(-0.18,4.89),(-0.12,5.04),(0.13,4.79),(0.19,4.93),(0.44,4.69),
     (0.50,4.82),(0.75,4.59),(0.81,4.72),(1.06,4.48),(1.12,4.62),
     (1.37,4.38),(1.43,4.52),(1.68,4.28),(1.74,4.41),(1.99,4.18),(2.05,4.29),(2.13,4.13)],
    [(-0.25,4.47),(-0.11,4.33),(0.04,4.37),(0.20,4.22),(0.35,4.26),
     (0.51,4.12),(0.66,4.16),(0.82,4.00),(0.97,4.05),(1.13,3.90),
     (1.28,3.94),(1.44,3.79),(1.59,3.83),(1.75,3.68),(1.90,3.72),(2.05,3.59)],
    [(-0.10,4.68),(1.80,4.01)],
    [(2.09,3.46),(2.61,3.72),(3.41,3.51),(3.96,3.47)],
    [(2.11,3.29),(2.88,3.13),(3.93,3.38)],
    [(2.24,3.14),(2.43,2.86),(2.72,3.04),(2.95,2.72),(3.23,3.07),(3.46,2.84),(3.75,3.34)],
    [(2.38,4.09),(2.60,4.27),(2.92,4.23),(3.12,4.07)],
    [(3.55,4.38),(3.80,4.16),(3.95,3.87)],
]

REZE = [
    [(0.37,0.3),(0.62,1.23),(1.18,1.58),(1.96,1.83),(2.16,2.48)],
    [(3.02,2.5),(3.13,1.83),(3.92,1.55),(4.48,1.19),(4.66,0.3)],
    [(1.27,1.55),(1.89,0.95),(2.57,0.66),(3.16,0.92),(3.85,1.59)],
    [(2.07,2.16),(2.48,2.02),(3.08,2.13)],
    [(2.04,1.96),(2.45,1.81),(3.11,1.93)],
    [(3.02,2.08),(3.23,2.00),(3.34,1.88)],
    [(3.34,1.88),(3.44,1.96),(3.58,1.92),(3.63,1.81),(3.56,1.70),
     (3.42,1.70),(3.33,1.79),(3.34,1.88)],
    [(1.34,3.73),(1.51,3.05),(1.87,2.64),(2.49,2.37),(3.13,2.65),
     (3.48,3.16),(3.59,3.76)],
    [(1.34,3.18),(0.93,3.05),(1.03,3.66),(0.86,4.38),(1.16,4.98),
     (1.71,5.42),(2.46,5.55),(3.25,5.38),(3.89,4.9),(4.14,4.23),
     (4.02,3.5),(3.72,3.04),(3.54,3.59)],
    [(0.98,3.63),(1.43,4.0),(1.97,4.37),(2.44,4.92),(2.36,4.43),
     (2.13,4.06),(1.74,3.73),(1.48,3.40)],
    [(2.81,5.06),(2.68,4.63),(2.45,4.25),(2.09,3.94),(1.89,3.66),
     (2.24,3.77),(2.62,4.02),(2.89,4.35),(3.10,4.74)],
    [(3.10,4.74),(3.10,4.32),(3.26,3.97),(3.53,3.68),(3.60,3.42)],
    [(3.96,4.76),(4.33,4.98),(4.68,4.83),(4.78,4.39),(4.67,4.07),
     (4.4,3.71),(4.41,4.23),(4.09,4.36)],
    [(4.39,4.64),(4.53,4.88),(4.62,5.12)],
    [(1.59,3.64),(1.79,3.76),(2.07,3.72),(2.25,3.59)],
    [(2.77,3.6),(2.97,3.75),(3.24,3.76),(3.42,3.68)],
    [(1.87,3.69),(1.9,3.5),(2.01,3.5),(2.05,3.68)],
    [(3.02,3.71),(3.06,3.52),(3.16,3.53),(3.2,3.72)],
    [(2.52,3.49),(2.43,3.21),(2.55,3.19)],
    [(2.28,2.97),(2.51,2.88),(2.75,2.99)],
]


def send(node, client, request, executor=None):
    future = client.call_async(request)
    rclpy.spin_until_future_complete(node, future, executor=executor, timeout_sec=2.0)
    if not future.done():
        raise RuntimeError(f'No response from {client.srv_name}')
    future.result()


def draw(node, turtle, strokes, color, offset, executor=None):
    pen = node.create_client(SetPen, f'/{turtle}/set_pen')
    teleport = node.create_client(TeleportAbsolute, f'/{turtle}/teleport_absolute')
    for service in (pen, teleport):
        if not service.wait_for_service(timeout_sec=3.0):
            raise RuntimeError(f'Service unavailable: {service.srv_name}')
    r, g, b = color

    def move(point):
        x, y = point
        send(node, teleport, TeleportAbsolute.Request(x=x + offset, y=y + 2.25, theta=0.0), executor=executor)
        # Turtlesim applies queued teleports on its GUI update timer.
        time.sleep(0.032)

    for first, *rest in strokes:
        send(node, pen, SetPen.Request(off=1), executor=executor)
        move(first)
        send(node, pen, SetPen.Request(r=r, g=g, b=b, width=2, off=0), executor=executor)
        for point in rest:
            move(point)
    send(node, pen, SetPen.Request(off=1), executor=executor)
    move((0.2, -0.8))
    send(node, pen, SetPen.Request(r=r, g=g, b=b, width=2, off=0), executor=executor)
    print(f'{turtle}: {len(strokes)} strokes complete', flush=True)


def main():
    rclpy.init()
    node = Node('turtle_line_art')
    try:
        draw(node, 'turtle1', CHAINSAW, (255, 127, 90), 0.45)
        draw(node, 'turtle2', REZE, (241, 207, 255), 5.75)
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
