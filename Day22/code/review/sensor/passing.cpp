#include "Sensor.hpp"

#include <iostream>
#include <string>

// 같은 이름을 출력해도 본체를 복사했는지는 다르다.
void printByValue(Sensor s) {
    std::cout << "value:     " << s.name() << " @ " << &s << '\n';
}

void printByConstRef(const Sensor& s) {
    std::cout << "const ref: " << s.name() << " @ " << &s << '\n';
}

void clearCopy(Sensor s) {
    s.clear();
    std::cout << "copy after clear: " << s.average() << '\n';
}

void clearSensor(Sensor& s) {
    s.clear();
}

std::string label(const Sensor* p) {
    if (p == nullptr) return "no sensor";
    return p->name();  // 화면에 남길 이름은 문자열 값으로 돌려준다.
}

int main() {
    Sensor front("front", 1.0);
    for (int i = 0; i < 50000; ++i) {
        front.read(10.0);
        front.read(12.0);
    }
    std::cout << "samples: 100000, average: " << front.average() << '\n';
    std::cout << "original:  " << front.name() << " @ " << &front << '\n';
    printByValue(front);
    printByConstRef(front);

    clearCopy(front);
    std::cout << "front after clearCopy: " << front.average() << '\n';
    if (front.average() != 12.0) return 1;

    std::cout << "optional: " << label(&front) << " / " << label(nullptr) << '\n';
    if (label(&front) != "front" || label(nullptr) != "no sensor") return 1;

    const std::string& borrowed = front.name();
    clearSensor(front);  // samples_만 비운다. name_은 여전히 살아 있다.
    std::cout << "front after clearSensor: " << front.average() << '\n';
    if (front.average() != 0.0 || borrowed != "front") return 1;

    // 임시 Sensor가 사라지기 전에 이름을 복사하면 다음 문장에서도 유효하다.
    std::string saved = Sensor("rear").name();
    std::cout << "saved name: " << saved << '\n';
    if (saved != "rear") return 1;

    int a = 10, b = 20;
    int& r = a;
    int* p = &a;
    r = b;    // a에 20을 대입한다.
    p = &b;   // p의 대상을 b로 바꾼다.
    b = 30;
    std::cout << "r = " << r << ", *p = " << *p << '\n';
    return (&r == &a && r == 20 && p == &b && *p == 30) ? 0 : 1;
}
