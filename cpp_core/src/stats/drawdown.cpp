#include "../../include/stats/drawdown.h"
#include <algorithm>
#include <cmath>

namespace quant {

std::vector<double> calculate_drawdown_curve(const std::vector<double>& equity_curve) {
    if (equity_curve.empty()) return {};
    
    std::vector<double> drawdowns(equity_curve.size());
    double peak = equity_curve[0];
    
    for (size_t i = 0; i < equity_curve.size(); ++i) {
        peak = std::max(peak, equity_curve[i]);
        drawdowns[i] = (peak > 0) ? (peak - equity_curve[i]) / peak : 0;
    }
    
    return drawdowns;
}

DrawdownInfo calculate_max_drawdown(const std::vector<double>& equity_curve,
                                   const std::vector<int64_t>& timestamps) {
    DrawdownInfo info = {0, 0, 0, 0, {}};
    
    if (equity_curve.empty()) return info;
    
    info.drawdown_curve = calculate_drawdown_curve(equity_curve);
    
    double peak = equity_curve[0];
    int peak_idx = 0;
    int max_dd_start = 0;
    int max_dd_end = 0;
    
    for (size_t i = 0; i < equity_curve.size(); ++i) {
        if (equity_curve[i] > peak) {
            peak = equity_curve[i];
            peak_idx = static_cast<int>(i);
        }
        
        double dd = (peak > 0) ? (peak - equity_curve[i]) / peak : 0;
        if (dd > info.max_drawdown) {
            info.max_drawdown = dd;
            info.peak_index = peak_idx;
            info.trough_index = static_cast<int>(i);
            max_dd_start = peak_idx;
            max_dd_end = static_cast<int>(i);
        }
    }
    
    // Calculate duration in seconds
    if (max_dd_start < static_cast<int>(timestamps.size()) && 
        max_dd_end < static_cast<int>(timestamps.size())) {
        info.max_drawdown_duration = timestamps[max_dd_end] - timestamps[max_dd_start];
    }
    
    return info;
}

double drawdown_duration_days(const std::vector<double>& equity_curve,
                             const std::vector<int64_t>& timestamps) {
    auto info = calculate_max_drawdown(equity_curve, timestamps);
    // Convert seconds to days (86400 seconds per day)
    return info.max_drawdown_duration / 86400.0;
}

} // namespace quant
