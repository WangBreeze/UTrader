#pragma once

#include <vector>
#include <cstdint>

namespace quant {

struct DrawdownInfo {
    double max_drawdown;          // Maximum drawdown (positive value)
    double max_drawdown_duration; // Duration in seconds
    int peak_index;               // Index of the peak before max drawdown
    int trough_index;             // Index of the trough at max drawdown
    std::vector<double> drawdown_curve;  // Drawdown at each point
};

// Calculate drawdown series from equity curve
std::vector<double> calculate_drawdown_curve(const std::vector<double>& equity_curve);

// Calculate maximum drawdown and related info
DrawdownInfo calculate_max_drawdown(const std::vector<double>& equity_curve,
                                   const std::vector<int64_t>& timestamps);

// Calculate drawdown duration in days
double drawdown_duration_days(const std::vector<double>& equity_curve,
                             const std::vector<int64_t>& timestamps);

} // namespace quant
