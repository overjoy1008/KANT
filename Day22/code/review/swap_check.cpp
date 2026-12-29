#include <iostream>

// 실습의 세 문장을 그대로 두고, 호출 전에 같은 주소를 검사하는 경우와 비교한다.
void xor_steps(int& a, int& b) {
    a ^= b;
    b ^= a;
    a ^= b;
}

void exchange(int& a, int& b) {
    if (&a != &b) {
        xor_steps(a, b);
    }
}

void exchange(int* a, int* b) {
    if (a && b && a != b) {
        xor_steps(*a, *b);
    }
}

int main() {
    int x = 5;
    int y = 7;
    exchange(x, y);
    std::cout << "ref: " << x << ' ' << y << '\n';
    if (x != 7 || y != 5) return 1;

    exchange(&x, &y);
    std::cout << "ptr: " << x << ' ' << y << '\n';
    if (x != 5 || y != 7) return 1;

    int a = 5;
    int b = 5;
    xor_steps(a, b);
    std::cout << "equal values, two objects: " << a << ' ' << b << '\n';
    if (a != 5 || b != 5) return 1;

    xor_steps(a, a);
    std::cout << "same object, unchecked: " << a << '\n';
    if (a != 0) return 1;

    exchange(x, x);
    exchange(&x, &x);
    std::cout << "same object, checked: " << x << '\n';
    return x == 5 ? 0 : 1;
}
