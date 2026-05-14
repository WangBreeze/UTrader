#pragma once

#include "data_loader.h"
#include "position_manager.h"
#include "portfolio_tracker.h"
#include "../indicators/indicator_base.h"
#include "../indicators/registry.h"
#include "../stats/performance.h"

#include <vector>
#include <string>
#include <map>
#include <functional>
#include <memory>
#include <any>

namespace quant {

enum class Signal {
    HOLD = 0,
    BUY = 1,
    SELL = -1
};

struct IndicatorOutput {
    std::string name;
    std::map<std::string, std::vector<double>> values;
};

struct SignalContext {
    int index = 0;
    const DataBundle* data = nullptr;
    const std::vector<IndicatorOutput>* indicators = nullptr;
    double position = 0;  // Current position quantity
    double cash = 0;
    double equity = 0;
};

struct BacktestConfig {
    double initial_capital = 1000000.0;
    double commission_rate = 0.0003;  // 万三
    double slippage = 0.001;          // 0.1%
    double stamp_tax = 0.001;         // 千一 (sell only)
};

struct BacktestResult {
    // Performance metrics
    double total_return;
    double annual_return;
    double sharpe_ratio;
    double max_drawdown;
    double max_drawdown_duration;
    double win_rate;
    double profit_factor;
    double avg_trade_return;
    int total_trades;
    
    // Curves
    std::vector<double> equity_curve;
    std::vector<double> drawdown_curve;
    std::vector<int64_t> timestamps;
    
    // Trades
    std::vector<TradeRecord> trades;
    
    // Indicator values (for plotting)
    std::vector<IndicatorOutput> indicator_outputs;
};

class BacktestEngine {
public:
    using SignalFunction = std::function<Signal(const SignalContext&)>;
    
    explicit BacktestEngine(const BacktestConfig& config = {});
    
    // Load OHLCV data
    void load_data(const DataBundle& data);
    void load_data(const std::map<std::string, std::vector<double>>& data);
    
    // Add indicator by name (uses registry)
    void add_indicator(const std::string& name, 
                      const std::map<std::string, double>& params = {});
    
    // Add custom indicator
    void add_indicator(IndicatorPtr indicator,
                      const std::map<std::string, double>& params = {});
    
    // Run backtest with signal function
    BacktestResult run(const SignalFunction& signal_fn);
    
    // Reset engine state
    void reset();
    
    // Getters
    const DataBundle& data() const { return data_; }
    const std::vector<IndicatorOutput>& indicator_outputs() const { return indicator_outputs_; }

private:
    BacktestConfig config_;
    DataBundle data_;
    PositionManager pos_mgr_;
    PortfolioTracker portfolio_;
    std::vector<IndicatorPtr> indicators_;
    std::vector<IndicatorOutput> indicator_outputs_;
    
    // Pre-computed indicator values
    void compute_indicators();
    
    // Apply slippage to price
    double apply_slippage(double price, bool is_buy) const;
    
    // Calculate commission
    double calculate_commission(double amount, bool is_sell) const;
};

} // namespace quant
