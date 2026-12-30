cmake_minimum_required(VERSION 3.16)
project(sensor_demo CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_executable(sensor_demo
	src/main.cpp
	src/Sensor.cpp
)

target_include_directories(sensor_demo PRIVATE include)
target_compile_options(sensor_demo PRIVATE -Wall -Wextra)
