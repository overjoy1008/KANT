"""24쪽 실험용. 마지막 줄의 distanse는 의도적으로 남긴 오타다."""
import time


def compute_stop_distance(speed, decel=1.5):
    return speed ** 2 / (2 * decel)


for i in range(1, 6):
    v = 0.2 * i
    print(f"속도 {v:.1f} m/s, 정지 거리 {compute_stop_distance(v):.3f} m")
    time.sleep(1)

distance = 0.8
print("장애물 발견! 남은 거리", distanse)
