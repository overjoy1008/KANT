"""Click a target to move a planar two-link arm."""

from time import monotonic

import numpy as np
from matplotlib.backend_bases import MouseButton
from matplotlib.patches import Circle


LINK_LENGTH = 1.0
REACH = 2 * LINK_LENGTH


def joint_positions(angles):
    directions = np.cumsum(angles)
    vectors = LINK_LENGTH * np.column_stack((np.cos(directions), np.sin(directions)))
    return np.vstack((np.zeros(2), np.cumsum(vectors, axis=0)))


def closest_ik(target, current):
    """Return the reachable joint posture closest to the current angles."""
    x, y = target
    distance = np.hypot(x, y)
    if not np.isfinite(distance) or distance > REACH + 1e-12:
        return None

    if distance == 0:
        candidates = np.array([[current[0], np.pi], [current[0], -np.pi]])
    else:
        elbow = 2 * np.arccos(np.clip(distance / REACH, 0, 1))
        elbows = np.array([elbow, -elbow])
        shoulders = np.arctan2(y, x) - elbows / 2
        candidates = np.column_stack((shoulders, elbows))

    # Compare the shortest angular displacement, including across ±180°.
    changes = (candidates - current + np.pi) % (2 * np.pi) - np.pi
    return current + changes[np.argmin(np.linalg.norm(changes, axis=1))]


class ClickIK:
    def __init__(self, ax):
        self.ax = ax
        self.canvas = ax.figure.canvas
        self.angles = np.zeros(2)
        self.start = self.angles.copy()
        self.goal = self.angles.copy()
        self.started_at = monotonic()
        self.duration = 0.0
        self.instruction = "Left-click inside the dashed circle."

        limit = REACH * 1.16
        ax.set(
            xlim=(-limit, limit), ylim=(-limit, limit),
            xlabel="x [m]", ylabel="y [m]", title="Click-to-move 2DoF arm",
        )
        ax.set_aspect("equal")
        ax.grid(alpha=0.35)
        ax.add_patch(Circle((0, 0), REACH, fill=False, linestyle="--", color="0.5"))
        self.arm, = ax.plot([], [], "o-", linewidth=3, label="Arm")
        self.tip, = ax.plot([], [], "o", color="tab:orange", label="End-effector")
        self.target, = ax.plot([], [], "x", markersize=10, markeredgewidth=2, label="Target")
        ax.legend(loc="upper left")
        self.status = ax.text(0.5, 0.03, "", ha="center", va="bottom", transform=ax.transAxes)

        self.timer = self.canvas.new_timer(interval=16)
        self.timer.add_callback(self.tick)
        self.canvas.mpl_connect("button_press_event", self.on_click)
        self.canvas.mpl_connect("close_event", self.on_close)
        self.draw()

    def on_click(self, event):
        if event.inaxes is not self.ax or event.button != MouseButton.LEFT:
            return

        # A new click starts from the pose reached at this exact time.
        now = monotonic()
        self.advance(now)
        target = np.array([event.xdata, event.ydata])
        goal = closest_ik(target, self.angles)
        self.target.set_data([target[0]], [target[1]])
        self.target.set_color("tab:red" if goal is None else "tab:green")

        if goal is None:
            self.instruction = "Outside the 2 m reach. Click inside the circle."
        else:
            self.start = self.angles.copy()
            self.goal = goal
            self.started_at = now
            travel = float(np.max(np.abs(self.goal - self.start)))
            self.duration = float(np.clip(travel / 2.5, 0.18, 1.3))
            self.instruction = f"Target: ({target[0]:.2f}, {target[1]:.2f}) m"
            self.timer.start()
        self.draw()

    def advance(self, now):
        if self.duration == 0:
            return
        progress = min(1.0, (now - self.started_at) / self.duration)
        blend = progress * progress * (3 - 2 * progress)
        self.angles = self.start + blend * (self.goal - self.start)
        if progress >= 1:
            self.duration = 0.0
            self.timer.stop()

    def tick(self):
        self.advance(monotonic())
        self.draw()

    def draw(self):
        points = joint_positions(self.angles)
        x, y = points[-1]
        self.arm.set_data(points[:, 0], points[:, 1])
        self.tip.set_data([x], [y])
        # Show equivalent angles in the conventional ±180° interval.
        theta1, theta2 = (np.rad2deg(self.angles) + 180) % 360 - 180
        self.status.set_text(
            f"{self.instruction}\n"
            f"Tip: ({x:z.2f}, {y:z.2f}) m   |   θ₁ {theta1:z.1f}°, θ₂ {theta2:z.1f}°"
        )
        self.canvas.draw_idle()

    def on_close(self, _event):
        self.timer.stop()


def main():
    import matplotlib

    matplotlib.use("TkAgg")
    import matplotlib.pyplot as plt

    _, ax = plt.subplots(figsize=(7, 7), layout="constrained")
    controller = ClickIK(ax)
    plt.show()
    return controller


if __name__ == "__main__":
    main()
