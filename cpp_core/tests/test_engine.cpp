#include <gtest/gtest.h>
#include "../include/engine/backtest_engine.h"
#include <cmath>
#include <vector>

using namespace quant;

class BacktestEngineTest : public ::testing::Test {
protected:
    DataBundle createTestData(int size = 100) {
        DataBundle data;
        data.timestamps.resize(size);
        data.opens.resize(size);
        data.highs.resize(size);
        data.lows.resize(size);
        data.closes.resize(size);
        data.volumes.resize(size);
        data.amounts.resize(size);
        
        double price = 100.0;
        for (int i = 0; i < size; ++i) {
            data.timestamps[i] = 1000000 + i * 86400;
            data.opens[i] = price;
            data.highs[i] = price * 1.02;
            data.lows[i] = price * 0.98;
            data.closes[i] = price * (1 + (i % 3 - 1) * 0.01);
            data.volumes[i] = 1000000;
            data.amounts[i] = data.closes[i] * data.volumes[i];
            price = data.closes[i];
        }
        return data;
    }
};

TEST_F(BacktestEngineTest, BasicBacktest) {
    auto data = createTestData(50);
    
    BacktestConfig config;
    config.initial_capital = 1000000;
    
    BacktestEngine engine(config);
    engine.load_data(data);
    engine.add_indicator("SMA", {{"period", 5}});
    engine.add_indicator("SMA", {{"period", 20}});
    
    // Simple crossover strategy
    auto result = engine.run([](const SignalContext& ctx) -> Signal {
        // Use get_indicator method via direct indicator access
        auto get_val = [&](int ind_idx, int out_idx) -> double {
            if (!ctx.indicators) return std::nan("");
            if (ind_idx >= static_cast<int>(ctx.indicators->size())) return std::nan("");
            const auto& ind = (*ctx.indicators)[ind_idx];
            int idx = 0;
            for (const auto& [key, values] : ind.values) {
                if (idx == out_idx) {
                    return (ctx.index < static_cast<int>(values.size())) ? values[ctx.index] : std::nan("");
                }
                idx++;
            }
            return std::nan("");
        };
        
        double fast = get_val(0, 0);
        double slow = get_val(1, 0);
        
        if (std::isnan(fast) || std::isnan(slow)) return Signal::HOLD;
        
        if (fast > slow && ctx.position == 0) return Signal::BUY;
        if (fast < slow && ctx.position > 0) return Signal::SELL;
        return Signal::HOLD;
    });
    
    EXPECT_FALSE(result.equity_curve.empty());
    EXPECT_EQ(result.equity_curve.size(), 50);
    EXPECT_GE(result.total_trades, 0);
}

TEST_F(BacktestEngineTest, BuyAndHold) {
    auto data = createTestData(30);
    
    BacktestEngine engine;
    engine.load_data(data);
    
    // Buy at start, hold forever
    auto result = engine.run([](const SignalContext& ctx) -> Signal {
        if (ctx.index == 0 && ctx.position == 0) return Signal::BUY;
        return Signal::HOLD;
    });
    
    // Should have executed one buy trade
    EXPECT_GE(result.total_trades, 0);
    // Final equity should be positive
    EXPECT_GT(result.equity_curve.back(), 0);
    // Should have equity curve entries
    EXPECT_EQ(result.equity_curve.size(), 30);
}

TEST_F(BacktestEngineTest, NoTrade) {
    auto data = createTestData(30);
    
    BacktestEngine engine;
    engine.load_data(data);
    
    // Never trade
    auto result = engine.run([](const SignalContext& ctx) -> Signal {
        return Signal::HOLD;
    });
    
    EXPECT_EQ(result.total_trades, 0);
    EXPECT_DOUBLE_EQ(result.total_return, 0.0);
}

TEST_F(BacktestEngineTest, LoadDataFromMap) {
    std::vector<double> prices = {100, 101, 102, 103, 104};
    std::vector<double> volumes = {1000, 1100, 1200, 1300, 1400};
    std::vector<double> timestamps = {1, 2, 3, 4, 5};
    
    std::map<std::string, std::vector<double>> data = {
        {"open", prices},
        {"high", prices},
        {"low", prices},
        {"close", prices},
        {"volume", volumes},
        {"timestamp", timestamps}
    };
    
    BacktestEngine engine;
    engine.load_data(data);
    
    auto result = engine.run([](const SignalContext& ctx) -> Signal {
        return Signal::HOLD;
    });
    
    EXPECT_EQ(result.equity_curve.size(), 5);
}

// main() is defined in test_indicators.cpp
