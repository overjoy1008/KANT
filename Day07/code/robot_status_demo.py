"""로봇 상태를 1초마다 5번 출력하는 프로그램."""

import time

from sensors import Imu, Lidar, RobotStatus, Ultrasonic


def main() -> None:
    robot = RobotStatus("turtle")
    sensors = [
        Lidar("front", "/dev/lidar"),
        Imu("body", "/dev/imu"),
        Ultrasonic("rear", "/dev/us"),
    ]
    for sensor in sensors:
        robot.add_sensor(sensor)

    voltage = 12.0
    for step in range(5):
        robot.update()
        voltage -= 0.3
        robot.set_battery(voltage)

        is_ok = robot.is_ok()
        warning = "" if is_ok else " 배터리 부족: 충전 필요"
        print(f"{step} {robot} {is_ok}{warning}", flush=True)
        time.sleep(1.0)


if __name__ == "__main__":
    main()
