#pragma once

// 등감속 예제. speed는 속력(m/s), decel은 양수인 감속도의 크기(m/s²).
inline double computeStopDistance(double speed, double decel = 1.5) {
    return speed * speed / (2.0 * decel);
}
