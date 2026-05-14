#include "../../include/engine/backtest_engine.h"
#include <algorithm>
#include <cmath>

namespace quant {

BacktestEngine::BacktestEngine(const BacktestConfig& config)
    : config_(config), 
      pos_mgr_(config.commission_rate, config.slippage),
      portfolio_(config.initial_capital) {}

void BacktestEngine::load_data(const DataBundle& data) {
    data_ = data;
}

void BacktestEngine::load_data(const std::map<std::string, std::vector<double>>& data) {
    auto get = [&](const std::string& key) -> std::vector<double> {
        auto it = data.find(key);
        return (it != data.end()) ? it->second : std::vector<double>();
    };
    
    auto ts = get("timestamp");
    data_.timestamps.assign(ts.begin(), ts.end());
    data_.opens = get("open");
    data_.highs = get("high");
    data_.lows = get("low");
    data_.closes = get("close");
    data_.volumes = get("volume");
    data_.amounts = get("amount");
}

void BacktestEngine::add_indicator(const std::string& name,
                                   const std::map<std::string, double>& params) {
    auto indicator = IndicatorRegistry::instance().create(name, params);
    if (indicator) {
        indicators_.push_back(std::move(indicator));
    }
}

void BacktestEngine::add_indicator(IndicatorPtr indicator,
                                   const std::map<std::string, double>& params) {
    indicators_.push_back(std::move(indicator));
}

void BacktestEngine::compute_indicators() {
    indicator_outputs_.clear();
    
    for (const auto& indicator : indicators_) {
        IndicatorOutput output;
        output.name = indicator->name();
        
        // Try multi-output first
        auto multi = indicator->compute_multi(data_.closes);
        if (multi.size() > 1) {
            output.values = multi;
        } else {
            output.values[indicator->name()] = indicator->compute(data_.closes);
        }
        
        indicator_outputs_.push_back(std::move(output));
    }
}

BacktestResult BacktestEngine::run(const SignalFunction& signal_fn) {
    reset();
    compute_indicators();
    
    size_t n = data_.size();
    if (n == 0) return {};
    
    double cash = config_.initial_capital;
    std::string symbol = "STOCK";  // Single stock for now
    
    // Equity tracking
    std::vector<double> equity_curve(n, 0);
    std::vector<double> drawdown_curve(n, 0);
    std::vector<double> trade_returns;
    
    double peak_equity = cash;
    
    // Signal context
    SignalContext ctx;
    ctx.data = &data_;
    ctx.indicators = &indicator_outputs_;
    
    for (size_t i = 0; i < n; ++i) {
        double current_price = data_.closes[i];
        double position_qty = pos_mgr_.get_position(symbol);
        double position_value = position_qty * current_price;
        double equity = cash + position_value;
        
        // Update context
        ctx.index = static_cast<int>(i);
        ctx.position = position_qty;
        ctx.cash = cash;
        ctx.equity = equity;
        
        // Get signal
        Signal signal = signal_fn(ctx);
        
        // Execute signal
        if (signal == Signal::BUY && position_qty == 0) {
            // All-in buy
            double max_qty = cash / (current_price * (1 + config_.slippage + config_.commission_rate));
            if (max_qty > 0) {
                pos_mgr_.buy(symbol, max_qty, current_price, data_.timestamps[i]);
                cash -= max_qty * current_price * (1 + config_.slippage);
                cash -= max_qty * current_price * config_.commission_rate;
                
                TradeRecord trade;
                trade.symbol = symbol;
                trade.direction = "BUY";
                trade.quantity = max_qty;
                trade.price = current_price;
                trade.amount = max_qty * current_price;
                trade.commission = max_qty * current_price * config_.commission_rate;
                trade.timestamp = data_.timestamps[i];
                trade.pnl = 0;
                portfolio_.record_trade(trade);
            }
        } else if (signal == Signal::SELL && position_qty > 0) {
            // Sell all
            double sell_price = current_price * (1 - config_.slippage);
            double amount = position_qty * sell_price;
            double commission = amount * config_.commission_rate;
            double stamp_tax = amount * config_.stamp_tax;
            
            double avg_price = pos_mgr_.positions().at(symbol).avg_price;
            double pnl = (sell_price - avg_price) * position_qty - commission - stamp_tax;
            trade_returns.push_back(pnl / (avg_price * position_qty));
            
            pos_mgr_.sell(symbol, position_qty, current_price, data_.timestamps[i]);
            cash += amount - commission - stamp_tax;
            
            TradeRecord trade;
            trade.symbol = symbol;
            trade.direction = "SELL";
            trade.quantity = position_qty;
            trade.price = current_price;
            trade.amount = amount;
            trade.commission = commission + stamp_tax;
            trade.timestamp = data_.timestamps[i];
            trade.pnl = pnl;
            portfolio_.record_trade(trade);
        }
        
        // Update equity
        position_qty = pos_mgr_.get_position(symbol);
        position_value = position_qty * current_price;
        equity = cash + position_value;
        
        equity_curve[i] = equity;
        peak_equity = std::max(peak_equity, equity);
        drawdown_curve[i] = (peak_equity > 0) ? (peak_equity - equity) / peak_equity : 0;
        
        portfolio_.update_equity(data_.timestamps[i], cash, position_value);
    }
    
    // Calculate performance metrics
    auto metrics = calculate_performance(equity_curve, data_.timestamps, trade_returns);
    
    BacktestResult result;
    result.total_return = metrics.total_return;
    result.annual_return = metrics.annual_return;
    result.sharpe_ratio = metrics.sharpe_ratio;
    result.max_drawdown = metrics.max_drawdown;
    result.max_drawdown_duration = metrics.max_drawdown_duration;
    result.win_rate = metrics.win_rate;
    result.profit_factor = metrics.profit_factor;
    result.avg_trade_return = metrics.avg_trade_return;
    result.total_trades = metrics.total_trades;
    result.equity_curve = equity_curve;
    result.drawdown_curve = drawdown_curve;
    result.timestamps = data_.timestamps;
    result.trades = portfolio_.trades();
    result.indicator_outputs = indicator_outputs_;
    
    return result;
}

void BacktestEngine::reset() {
    pos_mgr_.reset();
    portfolio_ = PortfolioTracker(config_.initial_capital);
    indicator_outputs_.clear();
}

double BacktestEngine::apply_slippage(double price, bool is_buy) const {
    return is_buy ? price * (1 + config_.slippage) : price * (1 - config_.slippage);
}

double BacktestEngine::calculate_commission(double amount, bool is_sell) const {
    double commission = amount * config_.commission_rate;
    if (is_sell) {
        commission += amount * config_.stamp_tax;  // A股印花税
    }
    return commission;
}

} // namespace quant
