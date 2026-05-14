#pragma once

#include <vector>
#include <string>
#include <cstdint>

namespace quant {

struct BarData {
    int64_t timestamp;
    double open;
    double high;
    double low;
    double close;
    double volume;
    double amount;
};

struct DataBundle {
    std::vector<int64_t> timestamps;
    std::vector<double> opens;
    std::vector<double> highs;
    std::vector<double> lows;
    std::vector<double> closes;
    std::vector<double> volumes;
    std::vector<double> amounts;
    
    size_t size() const { return closes.size(); }
    
    std::vector<BarData> to_bars() const {
        std::vector<BarData> bars(size());
        for (size_t i = 0; i < size(); ++i) {
            bars[i] = {timestamps[i], opens[i], highs[i], lows[i], 
                       closes[i], volumes[i], amounts[i]};
        }
        return bars;
    }
};

} // namespace quant
