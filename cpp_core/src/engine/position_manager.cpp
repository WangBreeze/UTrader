#include "../../include/engine/position_manager.h"
#include <cmath>

namespace quant {

PositionManager::PositionManager(double commission_rate, double slippage)
    : commission_rate_(commission_rate), slippage_(slippage),
      total_realized_pnl_(0), total_unrealized_pnl_(0) {}

bool PositionManager::buy(const std::string& symbol, double quantity, 
                          double price, int64_t timestamp) {
    if (quantity <= 0 || price <= 0) return false;
    
    // Apply slippage (buy at higher price)
    double exec_price = price * (1 + slippage_);
    double amount = exec_price * quantity;
    double commission = amount * commission_rate_;
    
    // Update position
    auto& pos = positions_[symbol];
    if (pos.quantity == 0) {
        pos.symbol = symbol;
        pos.direction = Direction::LONG;
        pos.quantity = quantity;
        pos.avg_price = exec_price;
        pos.open_time = timestamp;
    } else {
        // Average up
        double total_cost = pos.avg_price * pos.quantity + exec_price * quantity;
        pos.quantity += quantity;
        pos.avg_price = total_cost / pos.quantity;
    }
    
    // Record order
    orders_.push_back({symbol, Direction::LONG, quantity, exec_price, timestamp, commission});
    
    return true;
}

bool PositionManager::sell(const std::string& symbol, double quantity, 
                           double price, int64_t timestamp) {
    auto it = positions_.find(symbol);
    if (it == positions_.end() || it->second.quantity < quantity) return false;
    
    // Apply slippage (sell at lower price)
    double exec_price = price * (1 - slippage_);
    double amount = exec_price * quantity;
    double commission = amount * commission_rate_;
    
    // Calculate realized PnL
    auto& pos = it->second;
    double pnl = (exec_price - pos.avg_price) * quantity - commission;
    total_realized_pnl_ += pnl;
    
    // Update position
    pos.quantity -= quantity;
    if (pos.quantity < 1e-10) {  // Close position
        positions_.erase(it);
    }
    
    // Record order
    orders_.push_back({symbol, Direction::SHORT, quantity, exec_price, timestamp, commission});
    
    return true;
}

void PositionManager::update_pnl(const std::map<std::string, double>& current_prices) {
    total_unrealized_pnl_ = 0;
    for (auto& [symbol, pos] : positions_) {
        auto it = current_prices.find(symbol);
        if (it != current_prices.end()) {
            pos.unrealized_pnl = (it->second - pos.avg_price) * pos.quantity;
            total_unrealized_pnl_ += pos.unrealized_pnl;
        }
    }
}

double PositionManager::get_position(const std::string& symbol) const {
    auto it = positions_.find(symbol);
    return (it != positions_.end()) ? it->second.quantity : 0.0;
}

void PositionManager::reset() {
    positions_.clear();
    orders_.clear();
    total_realized_pnl_ = 0;
    total_unrealized_pnl_ = 0;
}

} // namespace quant
