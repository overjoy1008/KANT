// DAY23  |  Sensor를 값으로 반환할 때의 생성과 소멸
//
// 이 파일이 있는 폴더에서 아래 명령을 각각 실행할 수 있어요.
//
// 1. 복사 생략을 끄고 복사 생성자가 호출되는 시점 보기
// g++ -std=c++17 -fno-elide-constructors day23-sensor-return.cpp -o sensor-copy && ./sensor-copy
//
// 2. 기본 설정에서 컴파일러가 복사를 생략하는지 보기
// g++ -std=c++17 day23-sensor-return.cpp -o sensor-default && ./sensor-default
//
// id는 생성된 객체를 구별하기 위한 번호예요. 복사할 때는 이름만 복사해요.
// 복사 과정을 보려고 복사 생성자를 직접 작성했고 이동 생성자는 두지 않았어요.

#include <iostream>
#include <string>

struct Sensor {
    static inline int count = 0;
    int id = ++count;
    std::string name_;

    explicit Sensor(const char* name) : name_(name) {
        std::cout << "  객체 " << id << " 생성 (" << name_ << ")\n";
    }
    Sensor(const Sensor& other) : name_(other.name_) {
        std::cout << "  복사 생성자 호출 (객체 " << other.id << " → 객체 " << id << ")\n";
    }
    const std::string& name() const { return name_; }
    ~Sensor() {
        std::cout << "  객체 " << id << " 소멸\n";
    }
};

Sensor makeSensor() {
    Sensor s("temp");
    return s;
}

int main() {
    Sensor a = makeSensor();
    std::cout << a.name() << '\n';
}
