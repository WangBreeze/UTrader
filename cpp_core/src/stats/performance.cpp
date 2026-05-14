#include "../../include/stats/performance.h"
#include "../../include/stats/sharpe.h"
#include "../../include/stats/drawdown.h"
#include <cmath>
#include <numeric>
#include <algorithm>

namespace quant {

PerformanceMetrics calculate_performance(
    const std::vector<double>& equity_curve,
    const std::vector<int64_t>& timestamps,
    const std::vector<double>& trade_returns,
    double risk_free_rate) {
    
    PerformanceMetrics metrics = {};
    
    if (equity_curve.empty()) return metrics;
    
    double initial = equity_curve[0];
    double final = equity_curve.back();
    
    // Total return
    metrics.total_return = (final - initial) / initial;
    
    // Calculate daily returns
    std::vector<double> daily_returns;
    for (size_t i = 1; i < equity_curve.size(); ++i) {
        if (equity_curve[i - 1] > 0) {
            daily_returns.push_back((equity_curve[i] - equity_curve[i - 1]) / equity_curve[i - 1]);
        }
    }
    
    // Annualized return (assuming ~252 trading days per year)
    double years = 1.0;
    size_t num_days = equity_curve.size();
    
    // Try to calculate years from timestamps
    if (timestamps.size() >= 2) {
        double seconds = timestamps.back() - timestamps[0];
        // Check if timestamps are in seconds (Unix time) or just indices
        if (seconds > 86400 * 365) {  // More than a year in seconds
            years = seconds / (365.25 * 86400.0);
        } else {
            // Assume timestamps are trading day indices
            years = num_days / 252.0;
        }
    } else {
        years = num_days / 252.0;
    }
    
    if (years > 0.01) {  // Minimum threshold to avoid division by near-zero
        metrics.annual_return = std::pow(1 + metrics.total_return, 1.0 / years) - 1;
    } else {
        metrics.annual_return = metrics.total_return;
    }
    
    // Sharpe ratio
    metrics.sharpe_ratio = calculate_sharpe_ratio(daily_returns, risk_free_rate);
    
    // Sortino ratio
    metrics.sortino_ratio = calculate_sortino_ratio(daily_returns, risk_free_rate);
    
    // Drawdown
    auto dd_info = calculate_max_drawdown(equity_curve, timestamps);
    metrics.max_drawdown = dd_info.max_drawdown;
    metrics.max_drawdown_duration = dd_info.max_drawdown_duration / 86400.0;  // Convert to days
    
    // Calmar ratio
    metrics.calmar_ratio = calculate_calmar_ratio(metrics.annual_return, metrics.max_drawdown);
    
    // Volatility (annualized)
    if (!daily_returns.empty()) {
        double mean = std::accumulate(daily_returns.begin(), daily_returns.end(), 0.0) / daily_returns.size();
        double sq_sum = 0;
        for (double r : daily_returns) {
            sq_sum += (r - mean) * (r - mean);
        }
        double daily_vol = std::sqrt(sq_sum / (daily_returns.size() - 1));
        metrics.volatility = daily_vol * std::sqrt(252);
    }
    
    // Trade statistics
    metrics.total_trades = static_cast<int>(trade_returns.size());
    double total_wins = 0, total_losses = 0;
    metrics.winning_trades = 0;
    metrics.losing_trades = 0;
    
    for (double ret : trade_returns) {
        if (ret > 0) {
            metrics.winning_trades++;
            total_wins += ret;
        } else if (ret < 0) {
            metrics.losing_trades++;
            total_losses += std::abs(ret);
        }
    }
    
    metrics.win_rate = (metrics.total_trades > 0) 
        ? static_cast<double>(metrics.winning_trades) / metrics.total_trades 
        : 0;
    
    metrics.avg_win = (metrics.winning_trades > 0) ? total_wins / metrics.winning_trades : 0;
    metrics.avg_loss = (metrics.losing_trades > 0) ? total_losses / metrics.losing_trades : 0;
    metrics.avg_trade_return = (metrics.total_trades > 0) 
        ? std::accumulate(trade_returns.begin(), trade_returns.end(), 0.0) / metrics.total_trades 
        : 0;
    
    metrics.profit_factor = (total_losses > 0) ? total_wins / total_losses : 
                            (total_wins > 0) ? std::numeric_limits<double>::infinity() : 0;
    
    return metrics;
}

} // namespace quant
