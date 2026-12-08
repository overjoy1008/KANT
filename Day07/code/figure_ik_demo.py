"""A mouse-driven 2D character that walks, crouches and jumps to reach."""

from dataclasses import dataclass
from time import monotonic

import numpy as np
from matplotlib.backend_bases import MouseButton

from click_ik_demo import closest_ik, joint_positions


ARM = 0.38
LEG = 0.44
SHOULDER = 1.27
TORSO = 0.52
MAX_CROUCH = 0.62
MAX_JUMP = 0.78
SAFE_REACH = 2 * ARM - 0.035
BODY_LIMIT = 4.0
TARGET_LIMIT = 4.3
REACH_TIME = 0.34
JUMP_TIME = 0.85


def ease(progress):
    progress = np.clip(progress, 0.0, 1.0)
    return progress * progress * (3 - 2 * progress)


def limb_points(root, end, length, preferred_angles):
    """Adapt the original unit-link IK solver to a shoulder or hip."""
    local = (end - root) / length
    distance = np.linalg.norm(local)
    if distance > 2:
        local *= 2 / distance
    angles = closest_ik(local, preferred_angles)
    return root + length * joint_positions(angles)


@dataclass
class Pose:
    x: float = 0.0
    facing: int = 1
    crouch: float = 0.0
    lift: float = 0.0
    gait: float = 0.0
    gait_strength: float = 0.0
    tuck: float = 0.0
    reach: float = 0.0
    status: str = "Idle"


@dataclass
class Move:
    target: np.ndarray
    start: Pose
    stop_x: float
    facing: int
    crouch: float
    jump: float
    started_at: float

    @property
    def walk_time(self):
        return abs(self.stop_x - self.start.x) / 1.9

    def sample(self, now):
        elapsed = max(0.0, now - self.started_at)
        if elapsed < self.walk_time:
            progress = elapsed / self.walk_time
            x = self.start.x + progress * (self.stop_x - self.start.x)
            gait = self.start.gait + abs(x - self.start.x) * 2 * np.pi / 0.74
            strength = min(1.0, self.start.gait_strength + elapsed * 9, (1 - progress) * 7)
            return Pose(x=x, facing=self.facing,
                        crouch=self.start.crouch * (1 - ease(elapsed / 0.2)),
                        gait=gait, gait_strength=strength, status="Walking")

        action_time = elapsed - self.walk_time
        initial_crouch = self.start.crouch if self.walk_time == 0 else 0.0
        if self.jump:
            progress = min(action_time / JUMP_TIME, 1.0)
            if progress < 1:
                # Parabolic lift with the highest pose halfway through.
                lift = 4 * self.jump * progress * (1 - progress)
                extension = ease(4 * progress) * ease(4 * (1 - progress))
                return Pose(x=self.stop_x, facing=self.facing, lift=lift,
                            crouch=initial_crouch * (1 - ease(4 * progress)),
                            tuck=np.sin(np.pi * progress), reach=extension, status="Jumping")
            return Pose(x=self.stop_x, facing=self.facing, status="Landed")

        progress = min(action_time / REACH_TIME, 1.0)
        blend = ease(progress)
        status = "Reached" if progress == 1 else ("Crouching" if self.crouch else "Reaching")
        return Pose(x=self.stop_x, facing=self.facing,
                    crouch=initial_crouch + blend * (self.crouch - initial_crouch),
                    reach=blend, status=status)


class FigureMotion:
    def __init__(self):
        self.pose = Pose()
        self.move = None
        self.target = None
        self.pending = None
        self.notice = "Click the scene to pick a target."
        self.touched = False

    def tick(self, now):
        if self.move is None:
            return
        self.pose = self.move.sample(now)
        hand = figure_points(self.pose, self.target)["front_arm"][-1]
        self.touched |= np.linalg.norm(hand - self.target) < 1e-6
        if self.pose.status == "Landed" and self.pending is not None:
            target = self.pending
            self.pending = None
            self._start(target, now)

    def click(self, x, y, now):
        max_height = SHOULDER + MAX_JUMP + 0.65
        if not np.isfinite([x, y]).all() or abs(x) > TARGET_LIMIT or not 0 <= y <= max_height:
            self.notice = f"Target outside the ground area or above {max_height:.2f} m."
            return False

        self.tick(now)
        target = np.array([x, y])
        if self.pose.status == "Jumping":
            self.pending = target
            self.notice = f"Next target: ({x:.2f}, {y:.2f}) m after landing."
        else:
            self._start(target, now)
        return True

    def _start(self, target, now):
        x, y = target
        separation = x - self.pose.x
        facing = (1 if separation > 0 else -1) if abs(separation) > 0.05 else self.pose.facing
        crouch = float(np.clip(SHOULDER - y - 0.44, 0.0, MAX_CROUCH))
        shoulder_y = SHOULDER - crouch
        available_vertical = max(0.0, y - SHOULDER - MAX_JUMP)
        max_gap = np.sqrt(max(0.0, SAFE_REACH**2 - available_vertical**2))

        if abs(separation) <= min(0.46, max_gap) and np.hypot(separation, y - shoulder_y) <= SAFE_REACH:
            stop_x = self.pose.x
        elif y > SHOULDER + 0.6 and abs(separation) <= min(0.34, max_gap):
            stop_x = self.pose.x
        else:
            stand_off = min(0.29, max_gap)
            stop_x = float(np.clip(x - facing * stand_off, -BODY_LIMIT, BODY_LIMIT))

        horizontal = abs(x - stop_x)
        vertical = np.sqrt(max(0.0, SAFE_REACH**2 - horizontal**2))
        required_lift = y - SHOULDER - vertical
        jump = min(MAX_JUMP, max(0.32, required_lift + 0.08)) if required_lift > 0 else 0.0
        self.move = Move(target, self.pose, stop_x, facing, crouch, jump, now)
        self.target = target
        self.touched = False
        self.notice = f"Target: ({x:.2f}, {y:.2f}) m"


def figure_points(pose, target):
    face = pose.facing
    hip = np.array([pose.x, SHOULDER - TORSO - pose.crouch + pose.lift])
    shoulder = hip + np.array([0.0, TORSO])
    head = shoulder + np.array([0.0, 0.205])
    swing = np.sin(pose.gait) * pose.gait_strength
    hand_rest = shoulder + np.array([face * (0.17 - 0.14 * swing), -0.52])
    hand_goal = hand_rest if target is None else hand_rest + pose.reach * (target - hand_rest)
    back_hand = shoulder + np.array([face * (-0.16 + 0.15 * swing), -0.51 + 0.13 * pose.tuck])

    crouch_fraction = pose.crouch / MAX_CROUCH
    front_foot = np.array([
        pose.x + face * (0.105 + 0.23 * swing + 0.15 * pose.tuck - 0.25 * crouch_fraction),
        0.055 + pose.lift + max(0, np.cos(pose.gait)) * pose.gait_strength * 0.13 + 0.03 * pose.tuck,
    ])
    back_foot = np.array([
        pose.x - face * (0.105 + 0.23 * swing + 0.08 * pose.tuck + 0.12 * crouch_fraction),
        0.055 + pose.lift + max(0, -np.cos(pose.gait)) * pose.gait_strength * 0.13 + 0.14 * pose.tuck,
    ])
    arm_bend = np.array([-np.pi / 2, face * 0.85])
    def leg_points(foot):
        offset = foot - hip
        distance = np.linalg.norm(offset)
        normal = np.array([-offset[1], offset[0]]) / distance if distance else np.array([1.0, 0.0])
        if distance > 2 * LEG:
            offset *= 2 * LEG / distance
        ankle = hip + offset
        midpoint = (hip + ankle) / 2
        knee_offset = normal * np.sqrt(max(0.0, LEG**2 - min(distance / 2, LEG)**2))
        if knee_offset[0] * face < 0:
            knee_offset = -knee_offset
        knee = midpoint + knee_offset
        if knee[1] < pose.lift:
            # Flip the knee if the forward solution falls below the floor.
            knee = midpoint - knee_offset
        toe = ankle + [0.12 * face, 0.0]
        return np.vstack([hip, knee, ankle, toe])

    return {
        "spine": np.vstack([hip, shoulder, head]),
        "front_leg": leg_points(front_foot),
        "back_leg": leg_points(back_foot),
        "front_arm": limb_points(shoulder, hand_goal, ARM, arm_bend),
        "back_arm": limb_points(shoulder, back_hand, ARM, np.array([-np.pi / 2, -face * 0.85])),
    }


class FigureScene:
    def __init__(self, ax):
        self.ax = ax
        self.canvas = ax.figure.canvas
        self.motion = FigureMotion()

        ax.set(xlim=(-4.55, 4.55), ylim=(-0.25, 3.0), xlabel="x [m]", ylabel="height [m]")
        ax.set_aspect("equal")
        ax.set_facecolor("#f3f7fa")
        ax.grid(color="#dbe5ee", linewidth=0.7)
        ax.axhspan(-0.25, 0, color="#dde7e9")
        ax.axhline(0, color="#8ba1ac", linewidth=1.3)
        self.edges = {
            name: ax.plot(
                [], [], "o-", color=color, linewidth=width, markersize=5.5,
                markerfacecolor="white", markeredgewidth=1.65,
                solid_capstyle="round", zorder=order,
            )[0]
            for name, color, width, order in (
                ("back_leg", "#7999ad", 2.1, 2), ("back_arm", "#bd947b", 2.1, 3),
                ("front_leg", "#254e69", 2.8, 4), ("spine", "#247f8e", 2.8, 5),
                ("front_arm", "#c95c29", 2.8, 6),
            )
        }
        self.mark, = ax.plot([], [], "x", color="#d14e42", markersize=10, markeredgewidth=2, zorder=10)
        self.status = ax.set_title("", loc="left", color="#203748", fontsize=11, pad=12)
        self.timer = self.canvas.new_timer(interval=16)
        self.timer.add_callback(self.update)
        self.canvas.mpl_connect("button_press_event", self.click)
        self.canvas.mpl_connect("close_event", self.close)
        self.draw()

    def click(self, event):
        if event.inaxes is not self.ax or event.button != MouseButton.LEFT:
            return
        self.motion.click(event.xdata, event.ydata, monotonic())
        self.update()
        if self.motion.move is not None and self.motion.pose.status not in {"Reached", "Landed"}:
            self.timer.start()

    def update(self):
        self.motion.tick(monotonic())
        self.draw()
        if self.motion.pose.status in {"Reached", "Landed"}:
            self.timer.stop()

    def draw(self):
        pose = self.motion.pose
        points = figure_points(pose, self.motion.target)
        for name, line in self.edges.items():
            line.set_data(*points[name].T)
        marker = self.motion.pending if self.motion.pending is not None else self.motion.target
        if marker is not None:
            tx, ty = marker
            self.mark.set_data([tx], [ty])
            self.mark.set_color("#33916c" if self.motion.touched and self.motion.pending is None else "#d14e42")
        touched = " · touched target" if self.motion.touched else ""
        self.status.set_text(f"{pose.status}{touched}  |  {self.motion.notice}")
        self.canvas.draw_idle()

    def close(self, _event):
        self.timer.stop()


def main():
    import matplotlib

    matplotlib.use("TkAgg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(11, 5), layout="constrained")
    scene = FigureScene(ax)
    plt.show()
    return scene


if __name__ == "__main__":
    main()
