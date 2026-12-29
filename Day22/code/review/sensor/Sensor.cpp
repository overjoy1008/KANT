#include "Sensor.hpp"

#include <numeric>
#include <utility>

Sensor::Sensor(std::string name, double offset)
    : name_(std::move(name)), offset_(offset) {}

double Sensor::read(double raw) {
    double value = raw + offset_;
    samples_.push_back(value);
    return value;
}

double Sensor::average() const {
    if (samples_.empty()) return 0.0;
    double sum = std::accumulate(samples_.begin(), samples_.end(), 0.0);
    return sum / samples_.size();
}

const std::string& Sensor::name() const {
    return name_;
}

void Sensor::clear() {
    samples_.clear();
}
