"""Day07 로봇과 센서 실습에서 쓰는 클래스."""

# from dataclasses import dataclass
import random

# from vec import Vector2 as Vector2


SensorReading = float | list[float] | dict[str, float] | None


# class Robot:
#     def __init__(self, name: str) -> None:
#         self.name = name

#     def hello(self) -> None:
#         print(f"{self.name} 준비 완료")


class Sensor:
    """모든 센서의 공통 기반."""

    def __init__(self, name: str, port: str) -> None:
        self.name = name
        self.port = port
        self.is_connected = False

    def connect(self) -> None:
        self.is_connected = True

    def read(self) -> SensorReading:
        raise NotImplementedError


class Lidar(Sensor):
    def read(self) -> list[float]:
        return [0.80, 0.82, 0.85]


class Imu(Sensor):
    def read(self) -> dict[str, float]:
        return {"pitch": 2.1, "roll": -0.3}


# class Encoder(Sensor):
#     """누적 틱을 바퀴 회전 수로 바꾸는 센서."""

#     def __init__(self, name: str, port: str, ticks_per_rev: int = 360) -> None:
#         super().__init__(name, port)
#         self.ticks_per_rev = ticks_per_rev
#         self.ticks = 0

#     def read(self) -> float:
#         self.ticks += 90
#         return self.ticks / self.ticks_per_rev


# class Thermometer(Sensor):
#     def __init__(self, name: str, port: str, offset: float = 0.0) -> None:
#         super().__init__(name, port)
#         self.offset = offset

#     def read(self) -> float:
#         return round(24.0 + self.offset, 1)


class Ultrasonic(Sensor):
    def read(self) -> float | None:
        return round(random.uniform(0.02, 4.0), 2)


# class FlakyUltrasonic(Ultrasonic):
#     """측정의 약 10%가 실패하는 초음파 센서 예제."""

#     def read(self) -> float | None:
#         if random.random() < 0.1:
#             return None
#         return super().read()


# class Camera(Sensor):
#     def read(self) -> dict[str, float]:
#         return {
#             "width": 640,
#             "height": 480,
#             "brightness": round(random.uniform(0.0, 1.0), 2),
#         }


# class Broken(Sensor):
#     """read()가 없는 센서를 흉내 내는 오류 처리 예제."""


# class Battery:
#     def __init__(self, voltage: float = 12.0) -> None:
#         self.voltage = voltage

#     def use(self, drop: float) -> None:
#         self.voltage = max(0.0, self.voltage - drop)

#     def is_low(self) -> bool:
#         return self.voltage < 11.0

#     def __repr__(self) -> str:
#         return f"Battery({self.voltage:.1f}V)"


# class SensorBuffer:
#     """최근 측정값을 최대 size개까지 기억합니다."""

#     def __init__(self, size: int) -> None:
#         self._size = size
#         self._values: list[float] = []

#     def push(self, value: float) -> None:
#         self._values.append(value)
#         if len(self._values) > self._size:
#             self._values.pop(0)

#     @property
#     def mean(self) -> float | None:
#         if not self._values:
#             return None
#         return sum(self._values) / len(self._values)

#     def __len__(self) -> int:
#         return len(self._values)


# @dataclass
# class RobotState:
#     x: float
#     y: float
#     heading: float
#     battery: float = 100.0


# class Rover:
#     """로버마다 센서 목록을 따로 관리합니다."""

#     def __init__(self, name: str, sensors: list[str] | None = None) -> None:
#         self.name = name
#         self.sensors = [] if sensors is None else sensors.copy()


# @dataclass
# class RobotStatusSnapshot:
#     """로봇의 이름과 배터리 전압을 묶은 값."""

#     name: str
#     battery: float


class RobotStatus:
    """센서들과 배터리 전압으로 로봇 상태를 관리합니다."""

    LOW_BATTERY = 11.0

    def __init__(self, name: str) -> None:
        self.name = name
        self.sensors: list[Sensor] = []
        self.latest: dict[str, SensorReading] = {}
        self.battery = 12.0

    def add_sensor(self, sensor: Sensor) -> None:
        sensor.connect()
        self.sensors.append(sensor)

    def update(self) -> None:
        for sensor in self.sensors:
            self.latest[sensor.name] = sensor.read()

    def set_battery(self, voltage: float) -> None:
        if voltage <= 0:
            raise ValueError("배터리 전압은 0보다 커야 합니다")
        self.battery = voltage

    def is_ok(self) -> bool:
        return self.battery >= self.LOW_BATTERY and all(
            sensor.is_connected for sensor in self.sensors
        )

    def __repr__(self) -> str:
        return f"RobotStatus({self.name}, battery={self.battery:.1f}V, sensors={len(self.sensors)})"


# class RobotStatusPlus(RobotStatus):
#     """정답 노트북의 도전 문제 기능을 더한 로봇 상태."""

#     def nearest(self) -> float:
#         front = self.latest["front"]
#         if not isinstance(front, list):
#             raise TypeError("front 센서의 측정값은 거리 리스트여야 합니다")
#         return min(front)

#     def is_ok(self) -> bool:
#         return bool(self.sensors) and super().is_ok()

#     def summary(self) -> list[str]:
#         return [
#             f"{name}: {type(value).__name__}"
#             for name, value in sorted(self.latest.items())
#         ]

#     def update(self) -> None:
#         for sensor in self.sensors:
#             try:
#                 self.latest[sensor.name] = sensor.read()
#             except NotImplementedError:
#                 self.latest[sensor.name] = None
