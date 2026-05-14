#pragma once

#include <vector>

namespace quant {

// Calculate Sharpe Ratio
// returns: annualized returns, risk_free_rate: annual risk-free rate
double calculate_sharpe_ratio(const std::vector<double>& returns, 
                             double risk_free_rate = 0.03,
                             int periods_per_year = 252);

// Calculate Sortino Ratio (only penalizes downside volatility)
double calculate_sortino_ratio(const std::vector<double>& returns,
                              double risk_free_rate = 0.03,
                              int periods_per_year = 252);

// Calculate Calmar Ratio (return / max drawdown)
double calculate_calmar_ratio(double annual_return, double max_drawdown);

} // namespace quant
