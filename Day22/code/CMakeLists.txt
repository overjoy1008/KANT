cmake_minimum_required(VERSION 3.16)
project(kant_day22 LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)

add_executable(sum5 class.cpp)
add_executable(student struct.cpp)
add_executable(swap_demo function.cpp)
add_executable(add_demo module/main.cpp module/math_utils.cpp)

# TIL을 쓰면서 추가한 비교 실험
add_executable(pointer_steps review/pointer_steps.cpp)
add_executable(swap_check review/swap_check.cpp)
add_executable(read_word review/input.c)

# 12월 28일 수업에서 사용한 Sensor 예제
add_executable(sensor_review review/sensor/main.cpp review/sensor/Sensor.cpp)

# 같은 Sensor 구현에 전달 방식을 바꿔 보고, 거리 센서의 다형성을 실험한다.
add_executable(sensor_passing review/sensor/passing.cpp review/sensor/Sensor.cpp)
add_executable(distance_demo review/distance.cpp)

enable_testing()
add_test(NAME sensor_passing COMMAND sensor_passing)
add_test(NAME distance_dispatch COMMAND distance_demo)
add_test(NAME swap_aliasing COMMAND swap_check)
add_test(NAME module_add COMMAND add_demo)
set_tests_properties(module_add PROPERTIES PASS_REGULAR_EXPRESSION "3 [+] 4 = 7")
