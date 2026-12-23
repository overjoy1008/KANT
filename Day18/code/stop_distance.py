def compute_stop_distance(speed, decel=1.5):
    return speed ** 2 / (2 * decel)


if __name__ == "__main__":
    v = 1.2
    print("정지 거리", compute_stop_distance(v), "m")
