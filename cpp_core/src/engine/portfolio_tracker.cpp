#include "../../include/engine/portfolio_tracker.h"
#include <algorithm>

namespace quant {

PortfolioTracker::PortfolioTracker(double initial_capital)
    : initial_capital_(initial_capital) {}

void PortfolioTracker::record_trade(const TradeRecord& trade) {
    trades_.push_back(trade);
}

void PortfolioTracker::update_equity(int64_t timestamp, double cash, 
                                     double positions_value) {
    double equity = cash + positions_value;
    
    // Calculate drawdown
    double peak = initial_capital_;
    for (const auto& point : equity_curve_) {
        peak = std::max(peak, point.equity);
    }
    double drawdown = (peak > 0) ? (peak - equity) / peak : 0;
    
    equity_curve_.push_back({timestamp, equity, cash, positions_value, drawdown});
}

double PortfolioTracker::final_equity() const {
    if (equity_curve_.empty()) return initial_capital_;
    return equity_curve_.back().equity;
}

void PortfolioTracker::reset() {
    equity_curve_.clear();
    trades_.clear();
}

} // namespace quant
