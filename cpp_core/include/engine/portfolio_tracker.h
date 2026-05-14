#pragma once

#include <vector>
#include <map>
#include <string>
#include <cstdint>

namespace quant {

struct EquityPoint {
    int64_t timestamp;
    double equity;
    double cash;
    double positions_value;
    double drawdown;
};

struct TradeRecord {
    std::string symbol;
    std::string direction;  // "BUY" or "SELL"
    double quantity;
    double price;
    double amount;
    double commission;
    int64_t timestamp;
    double pnl;  // Realized PnL for this trade (only for sells)
};

class PortfolioTracker {
public:
    PortfolioTracker(double initial_capital = 1000000.0);
    
    // Record a trade
    void record_trade(const TradeRecord& trade);
    
    // Update equity curve point
    void update_equity(int64_t timestamp, double cash, double positions_value);
    
    // Get equity curve
    const std::vector<EquityPoint>& equity_curve() const { return equity_curve_; }
    
    // Get trade records
    const std::vector<TradeRecord>& trades() const { return trades_; }
    
    // Get initial capital
    double initial_capital() const { return initial_capital_; }
    
    // Get final equity
    double final_equity() const;
    
    // Reset
    void reset();

private:
    double initial_capital_;
    std::vector<EquityPoint> equity_curve_;
    std::vector<TradeRecord> trades_;
};

} // namespace quant
