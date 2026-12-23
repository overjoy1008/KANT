#include <iostream>

double computeStopDistance(double speed, double decel = 1.5) {
    return speed * speed / (2.0 * decel);
}

int main() {
    double v = 1.2;
    std::cout << "속도 " << v << " m/s 의 정지 거리 "
              << computeStopDistance(v) << " m" << std::endl;
    return 0;
}
