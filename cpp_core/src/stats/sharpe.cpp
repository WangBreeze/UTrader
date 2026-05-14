#include "../../include/stats/sharpe.h"
#include <cmath>
#include <numeric>
#include <algorithm>

namespace quant {

double calculate_sharpe_ratio(const std::vector<double>& returns, 
                             double risk_free_rate,
                             int periods_per_year) {
    if (returns.empty()) return 0;
    
    // Period risk-free rate
    double period_rf = risk_free_rate / periods_per_year;
    
    // Excess returns
    std::vector<double> excess(returns.size());
    for (size_t i = 0; i < returns.size(); ++i) {
        excess[i] = returns[i] - period_rf;
    }
    
    // Mean
    double mean = std::accumulate(excess.begin(), excess.end(), 0.0) / excess.size();
    
    // Standard deviation
    double sq_sum = 0;
    for (double r : excess) {
        sq_sum += (r - mean) * (r - mean);
    }
    double std_dev = std::sqrt(sq_sum / (excess.size() - 1));
    
    if (std_dev == 0) return 0;
    
    // Annualize
    return (mean / std_dev) * std::sqrt(periods_per_year);
}

double calculate_sortino_ratio(const std::vector<double>& returns,
                              double risk_free_rate,
                              int periods_per_year) {
    if (returns.empty()) return 0;
    
    double period_rf = risk_free_rate / periods_per_year;
    
    // Mean excess return
    double sum_excess = 0;
    for (double r : returns) {
        sum_excess += (r - period_rf);
    }
    double mean_excess = sum_excess / returns.size();
    
    // Downside deviation (only negative excess returns)
    double downside_sq_sum = 0;
    int downside_count = 0;
    for (double r : returns) {
        double excess = r - period_rf;
        if (excess < 0) {
            downside_sq_sum += excess * excess;
            downside_count++;
        }
    }
    
    if (downside_count == 0) return (mean_excess > 0) ? std::numeric_limits<double>::infinity() : 0;
    
    double downside_dev = std::sqrt(downside_sq_sum / downside_count);
    if (downside_dev == 0) return 0;
    
    return (mean_excess / downside_dev) * std::sqrt(periods_per_year);
}

double calculate_calmar_ratio(double annual_return, double max_drawdown) {
    if (max_drawdown == 0) return (annual_return > 0) ? std::numeric_limits<double>::infinity() : 0;
    return annual_return / max_drawdown;
}

} // namespace quant
