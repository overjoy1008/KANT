#include <iostream>
#include "Sensor.hpp"

void printName(const Sensor& s) {
    std::cout << "sensor: " << s.name() << "\n";
}

void printByValue(Sensor s) {
    std::cout << "by value: " << s.name() << "\n";
}

void printByConstRef(const Sensor& s) {
    std::cout << "by const ref: " << s.name() << "\n";
}

void printPtr(const Sensor* p) {
    if (p == nullptr) {
        std::cout << "no sensor\n";
        return;
    }
    std::cout << p->name() << "\n";
}

int main() {
    Sensor front("front", 1.0);

    std::cout << front.read(10.0) << "\n";
    std::cout << front.read(12.0) << "\n";
    std::cout << "average: " << front.average() << "\n";

    printName(front);
    printByValue(front);
    printByConstRef(front);

    std::cout << "before: " << front.average() << "\n";
    front.clear();
    std::cout << "after: " << front.average() << "\n";

    printPtr(&front);
    printPtr(nullptr);

    return 0;
}
