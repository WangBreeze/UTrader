#pragma once

#include <vector>
#include <cstdint>

namespace quant {

struct PerformanceMetrics {
    double total_return;
    double annual_return;
    double sharpe_ratio;
    double sortino_ratio;
    double max_drawdown;
    double max_drawdown_duration;  // in days
    double win_rate;
    double profit_factor;
    double avg_trade_return;
    double avg_win;
    double avg_loss;
    int total_trades;
    int winning_trades;
    int losing_trades;
    double volatility;
    double calmar_ratio;
};

PerformanceMetrics calculate_performance(
    const std::vector<double>& equity_curve,
    const std::vector<int64_t>& timestamps,
    const std::vector<double>& trade_returns,
    double risk_free_rate = 0.03  // 3% annual
);

} // namespace quant
