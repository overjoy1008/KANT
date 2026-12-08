from math import hypot


class Vector2:
    """평면에서 x, y 두 성분을 가진 벡터."""

    def __init__(self, x, y):
        self.x, self.y = x, y

    def __add__(self, other):
        if not isinstance(other, Vector2):
            return NotImplemented
        return Vector2(self.x + other.x, self.y + other.y)

    def __sub__(self, other):
        if not isinstance(other, Vector2):
            return NotImplemented
        return Vector2(self.x - other.x, self.y - other.y)

    def __eq__(self, other):
        if not isinstance(other, Vector2):
            return NotImplemented
        return self.x == other.x and self.y == other.y

    def __abs__(self):
        return hypot(self.x, self.y)

    def __repr__(self):
        return f"Vector2({self.x:.2f}, {self.y:.2f})"


if __name__ == "__main__":
    goal = Vector2(4.0, 6.0)
    me = Vector2(1.0, 2.0)
    print(goal - me)
    print(Vector2(1.0, 2.0) == me, goal == me)
    print(abs(goal - me))
