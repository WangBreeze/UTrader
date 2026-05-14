#pragma once

#include <vector>
#include <string>
#include <map>
#include <memory>
#include <functional>
#include <cmath>

namespace quant {

using IndicatorResult = std::vector<double>;

class Indicator {
public:
    virtual ~Indicator() = default;
    virtual std::string name() const = 0;
    virtual IndicatorResult compute(const std::vector<double>& data) = 0;
    
    // Multi-output indicators (e.g., MACD returns macd, signal, histogram)
    virtual std::map<std::string, IndicatorResult> compute_multi(
        const std::vector<double>& data) {
        return {{name(), compute(data)}};
    }
};

using IndicatorPtr = std::unique_ptr<Indicator>;

} // namespace quant
