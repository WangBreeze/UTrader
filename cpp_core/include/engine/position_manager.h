#pragma once

#include <string>
#include <vector>
#include <map>
#include <cstdint>

namespace quant {

enum class Direction {
    LONG,
    SHORT
};

struct Position {
    std::string symbol;
    Direction direction;
    double quantity;
    double avg_price;
    double unrealized_pnl;
    double realized_pnl;
    int64_t open_time;
};

struct Order {
    std::string symbol;
    Direction direction;
    double quantity;
    double price;
    int64_t timestamp;
    double commission;
};

class PositionManager {
public:
    PositionManager(double commission_rate = 0.0003, double slippage = 0.001);
    
    // Execute a buy order
    bool buy(const std::string& symbol, double quantity, double price, int64_t timestamp);
    
    // Execute a sell order
    bool sell(const std::string& symbol, double quantity, double price, int64_t timestamp);
    
    // Update unrealized PnL based on current prices
    void update_pnl(const std::map<std::string, double>& current_prices);
    
    // Get current position for a symbol
    double get_position(const std::string& symbol) const;
    
    // Get all positions
    const std::map<std::string, Position>& positions() const { return positions_; }
    
    // Get all orders
    const std::vector<Order>& orders() const { return orders_; }
    
    // Get total realized PnL
    double total_realized_pnl() const { return total_realized_pnl_; }
    
    // Get total unrealized PnL
    double total_unrealized_pnl() const { return total_unrealized_pnl_; }
    
    // Reset
    void reset();

private:
    double commission_rate_;
    double slippage_;
    double total_realized_pnl_;
    double total_unrealized_pnl_;
    std::map<std::string, Position> positions_;
    std::vector<Order> orders_;
};

} // namespace quant
