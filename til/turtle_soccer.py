#!/usr/bin/env python3
"""Two-player soccer on an existing ROS 2 turtlesim instance."""

import math
import time
import tkinter as tk

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from turtlesim.msg import Pose

PLAYERS = ('turtle1', 'turtle2')
COLORS = ('#67c5ff', '#ffad70')
SIZE = 420
PAD = 20
FIELD = 11.0
MIDDLE = FIELD / 2
GOAL_HALF = 1.4
CONTACT = 0.54
BALL_RADIUS = 0.22
WIN_SCORE = 3


def screen(x, y):
    scale = (SIZE - 2 * PAD) / FIELD
    return PAD + x * scale, SIZE - PAD - y * scale


class Match:
    def __init__(self):
        self.reset()

    def reset(self):
        self.scores = dict.fromkeys(PLAYERS, 0)
        self.last_goal = None
        self.winner = None
        self.kickoff_delay = 0.0
        self.center_ball()

    def center_ball(self):
        self.x = self.y = MIDDLE
        self.vx = self.vy = 0.0

    def step(self, dt, players):
        if self.winner:
            return
        if self.kickoff_delay > 0:
            self.kickoff_delay -= dt
            return

        # Move the ball out of the closest overlapping turtle.
        nearest = min(players, key=lambda p: math.hypot(self.x - p[0], self.y - p[1]))
        x, y, heading, speed = nearest
        dx, dy = self.x - x, self.y - y
        distance = math.hypot(dx, dy)
        if distance < CONTACT:
            if distance < 0.01:
                dx, dy = math.cos(heading), math.sin(heading)
            else:
                dx, dy = dx / distance, dy / distance
            self.x, self.y = x + CONTACT * dx, y + CONTACT * dy
            toward_ball = speed * (math.cos(heading) * dx + math.sin(heading) * dy)
            if toward_ball > 0.05:
                kick = min(8.0, 1.0 + 2.4 * toward_ball)
                self.vx, self.vy = kick * dx, kick * dy

        self.x += self.vx * dt
        self.y += self.vy * dt

        if self.x <= BALL_RADIUS or self.x >= FIELD - BALL_RADIUS:
            if abs(self.y - MIDDLE) <= GOAL_HALF - BALL_RADIUS:
                self.goal(PLAYERS[1] if self.x < MIDDLE else PLAYERS[0])
                return
            self.x = max(BALL_RADIUS, min(FIELD - BALL_RADIUS, self.x))
            self.vx *= -0.65
        if self.y <= BALL_RADIUS or self.y >= FIELD - BALL_RADIUS:
            self.y = max(BALL_RADIUS, min(FIELD - BALL_RADIUS, self.y))
            self.vy *= -0.65

        drag = math.exp(-1.25 * dt)
        self.vx *= drag
        self.vy *= drag

    def goal(self, player):
        self.scores[player] += 1
        self.last_goal = player
        self.center_ball()
        self.kickoff_delay = 1.1
        if self.scores[player] == WIN_SCORE:
            self.winner = player


class SoccerBoard:
    def __init__(self, root, node):
        self.root = root
        self.node = node
        self.match = Match()
        self.poses = {}
        self.publishers = [0, 0]
        self.last_tick = self.check_after = time.monotonic()
        self.subscriptions = [
            node.create_subscription(
                Pose, f'/{player}/pose',
                lambda pose, name=player: self.on_pose(name, pose),
                qos_profile_sensor_data,
            )
            for player in PLAYERS
        ]

        root.title('터틀 축구')
        root.configure(bg='#15251d', padx=16, pady=12)
        self.score = tk.Label(root, bg='#15251d', fg='#ffffff', font=('sans', 18, 'bold'))
        self.score.pack()
        self.canvas = tk.Canvas(root, width=SIZE, height=SIZE, bg='#244c35', highlightthickness=0)
        self.canvas.pack(pady=8)
        self.status = tk.Label(root, bg='#15251d', fg='#e7f4eb', width=49, wraplength=SIZE, height=2)
        self.status.pack()
        tk.Button(root, text='새 경기', command=self.match.reset).pack(anchor='e')
        root.after(0, self.tick)

    def on_pose(self, player, pose):
        self.poses[player] = ((pose.x, pose.y, pose.theta, pose.linear_velocity), time.monotonic())

    def tick(self):
        start = time.monotonic()
        if start >= self.check_after:
            self.publishers = [self.node.count_publishers(f'/{p}/pose') for p in PLAYERS]
            self.check_after = start + 0.5
        for _ in range(12):
            rclpy.spin_once(self.node, timeout_sec=0)
        now = time.monotonic()
        ready = self.publishers == [1, 1] and all(
            p in self.poses and now - self.poses[p][1] < 1 for p in PLAYERS
        )
        if ready:
            self.match.step(min(now - self.last_tick, 0.05), [self.poses[p][0] for p in PLAYERS])
        self.last_tick = now
        self.draw(ready)
        self.root.after(25, self.tick)

    def draw(self, ready):
        match = self.match
        self.score.config(text='   ·   '.join(f'{p}  {match.scores[p]}' for p in PLAYERS))
        canvas = self.canvas
        canvas.delete('all')
        left, top = screen(0, FIELD)
        right, bottom = screen(FIELD, 0)
        mid_x, mid_y = screen(MIDDLE, MIDDLE)
        _, goal_top = screen(0, MIDDLE + GOAL_HALF)
        _, goal_bottom = screen(0, MIDDLE - GOAL_HALF)
        white = '#d1e9d7'
        canvas.create_rectangle(left, top, right, bottom, outline=white, width=2)
        canvas.create_line(mid_x, top, mid_x, bottom, fill=white, width=2)
        canvas.create_oval(mid_x-40, mid_y-40, mid_x+40, mid_y+40, outline=white, width=2)
        canvas.create_rectangle(left-12, goal_top, left+3, goal_bottom, fill=COLORS[0], outline='')
        canvas.create_rectangle(right-3, goal_top, right+12, goal_bottom, fill=COLORS[1], outline='')
        canvas.create_text(105, 34, text='turtle1 골대', fill=COLORS[0])
        canvas.create_text(315, 34, text='turtle2 골대', fill=COLORS[1])
        for player, color in zip(PLAYERS, COLORS):
            if player in self.poses:
                (x, y, heading, _), _ = self.poses[player]
                x, y = screen(x, y)
                canvas.create_oval(x-10, y-10, x+10, y+10, fill=color, outline='')
                canvas.create_line(x, y, x+16*math.cos(heading), y-16*math.sin(heading),
                                   fill=color, width=3)
        x, y = screen(match.x, match.y)
        canvas.create_oval(x-8, y-8, x+8, y+8, fill='#ffffff', outline='#243629', width=2)
        if not ready:
            message = '거북이 두 마리가 있는 turtlesim 한 대에 연결되기를 기다리는 중입니다.'
        elif match.winner:
            message = f'{match.winner} 승리! 새 경기를 눌러 다시 시작하세요.'
        elif match.kickoff_delay > 0:
            message = f'{match.last_goal} 골! 잠시 후 중앙에서 재개합니다.'
        else:
            message = '파랑은 오른쪽 골대, 주황은 왼쪽 골대로 · 3골 선승'
        self.status.config(text=message)


def main():
    rclpy.init()
    node = Node('turtle_soccer')
    try:
        root = tk.Tk()
        SoccerBoard(root, node)
        root.mainloop()
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
