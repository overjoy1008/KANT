#include <iostream>
#include "Sensor.hpp"

void printName(const Sensor& s) {
    std::cout << "sensor: " << s.name() << "\n";
}

void printByValue(Sensor s) {
    std::cout << "함수 안 s의 이름 = " << s.name() << ", 주소 = " << &s << "\n";
    std::cout << "s.clear() 전 s의 평균 = " << s.average() << "\n";
    s.clear();
    std::cout << "s.clear() 후 s의 평균 = " << s.average() << "\n";
}

int main() {
    Sensor front("front", 1.0);
    std::cout << front.read(10.0) << "\n";
    std::cout << front.read(12.0) << "\n";
    std::cout << "average: " << front.average() << "\n";
    printName(front);

    std::cout << "\n[값 전달] printByValue(front)\n";
    std::cout << "원본 front의 주소 = " << &front << "\n";
    std::cout << "호출 전 front의 평균 = " << front.average() << "\n";
    printByValue(front);
    std::cout << "호출 후 front의 평균 = " << front.average() << "\n";
    return 0;
}
