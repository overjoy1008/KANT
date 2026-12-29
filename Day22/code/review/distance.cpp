#include <cmath>
#include <iomanip>
#include <iostream>
#include <stdexcept>

// 가상의 입력으로 단위 변환과 가상 함수 호출을 확인한다. 실제 장치를 제어하지 않는다.
class DistanceSensor {
public:
    virtual double meters() const = 0;
    virtual ~DistanceSensor() = default;
};

class Lidar final : public DistanceSensor {
public:
    explicit Lidar(int mm) : mm_(mm) {
        if (mm < 0) throw std::invalid_argument("negative distance");
    }
    double meters() const override { return mm_ / 1000.0; }

private:
    int mm_;
};

class Ultrasonic final : public DistanceSensor {
public:
    explicit Ultrasonic(int echoUs) : echoUs_(echoUs) {
        if (echoUs < 0) throw std::invalid_argument("negative time");
    }
    double meters() const override {
        // 예제에서 가정한 음속은 343 m/s다. 왕복 시간으로 편도 거리를 구한다.
        return 343.0 * (echoUs_ / 1'000'000.0) / 2.0;
    }

private:
    int echoUs_;
};

bool shouldStop(const DistanceSensor& s) {
    return s.meters() < 0.5;
}

void show(const char* name, const DistanceSensor& s) {
    std::cout << name << " " << s.meters() << " m -> "
              << (shouldStop(s) ? "STOP" : "GO") << '\n';
}

int main() {
    Lidar lidar(1200);
    Ultrasonic sonar(2000);
    std::cout << std::fixed << std::setprecision(3);
    show("LiDAR", lidar);
    show("Ultrasonic", sonar);

    if (std::abs(lidar.meters() - 1.2) > 1e-9 || shouldStop(lidar)) return 1;
    if (std::abs(sonar.meters() - 0.343) > 1e-9 || !shouldStop(sonar)) return 1;
    if (shouldStop(Lidar(500)) || !shouldStop(Lidar(499))) return 1;
    try {
        Lidar invalid(-1);
        return 1;
    } catch (const std::invalid_argument&) {
        return 0;
    }
}
