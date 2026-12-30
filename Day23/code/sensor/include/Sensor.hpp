#pragma once

#include <string>
#include <iostream>
#include <vector>

class Sensor {
public:
    Sensor(std::string name, double offset = 0.0);

    Sensor(const Sensor& other)
        : name_(other.name_), offset_(other.offset_), samples_(other.samples_) {
        std::cout << "copy Sensor\n";
    }

    double read(double raw);
    double average() const;
    const std::string& name() const;
    void clear();

private:
    std::string name_;
    double offset_;
    std::vector<double> samples_;
};
