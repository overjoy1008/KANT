#pragma once

#include <string>
#include <vector>

class Sensor {
public:
    Sensor(std::string name, double offset = 0.0);

    double read(double raw);
    double average() const;
    const std::string& name() const;
    void clear();

private:
    std::string name_;
    double offset_;
    std::vector<double> samples_;
};
