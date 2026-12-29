#include <cstddef>
#include <iostream>

template <typename T, std::size_t N>
void trace(const char* label, T (&arr)[N]) {
    const T* pa = arr;
    std::cout << label << "  sizeof(pa)=" << sizeof(pa)
              << "  sizeof(*pa)=" << sizeof(*pa) << '\n';
    for (std::size_t i = 0; i < N; ++i) {
        std::cout << "  i=" << i
                  << "  address=" << static_cast<const void*>(pa + i)
                  << "  offset=" << i * sizeof(*pa) << "B"
                  << "  value=" << *(pa + i) << '\n';
    }
}

int main() {
    int ints[] = {10, 20, 30};
    double doubles[] = {10.5, 20.5, 30.5};
    trace("int", ints);
    trace("double", doubles);
}
