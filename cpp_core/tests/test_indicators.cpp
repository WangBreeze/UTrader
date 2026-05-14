#include <gtest/gtest.h>
#include "../include/indicators/builtin.h"
#include <cmath>
#include <vector>

using namespace quant;

TEST(SMA, BasicComputation) {
    std::vector<double> data = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10};
    SMA sma(3);
    
    auto result = sma.compute(data);
    
    EXPECT_EQ(result.size(), data.size());
    EXPECT_TRUE(std::isnan(result[0]));
    EXPECT_TRUE(std::isnan(result[1]));
    EXPECT_DOUBLE_EQ(result[2], 2.0);  // (1+2+3)/3
    EXPECT_DOUBLE_EQ(result[3], 3.0);  // (2+3+4)/3
    EXPECT_DOUBLE_EQ(result[9], 9.0);  // (8+9+10)/3
}

TEST(EMA, BasicComputation) {
    std::vector<double> data = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10};
    EMA ema(3);
    
    auto result = ema.compute(data);
    
    EXPECT_EQ(result.size(), data.size());
    EXPECT_DOUBLE_EQ(result[2], 2.0);  // First EMA is SMA
    // EMA[3] = (4 - 2) * 0.5 + 2 = 3
    EXPECT_DOUBLE_EQ(result[3], 3.0);
}

TEST(RSI, BasicComputation) {
    std::vector<double> data = {44, 44.34, 44.09, 43.61, 44.33, 44.83, 
                                 45.10, 45.42, 45.84, 46.08, 45.89, 46.03,
                                 45.61, 46.28, 46.28, 46.00, 46.03, 46.41,
                                 46.22, 45.64};
    RSI rsi(14);
    
    auto result = rsi.compute(data);
    
    EXPECT_EQ(result.size(), data.size());
    EXPECT_TRUE(std::isnan(result[0]));
    EXPECT_TRUE(std::isnan(result[13]));
    // RSI should be between 0 and 100
    EXPECT_GE(result[14], 0);
    EXPECT_LE(result[14], 100);
}

TEST(MACD, MultiOutput) {
    // Create trending data
    std::vector<double> data(50);
    for (int i = 0; i < 50; ++i) {
        data[i] = 100 + i * 0.5 + (i % 5) * 0.2;
    }
    
    MACD macd(12, 26, 9);
    auto result = macd.compute_multi(data);
    
    EXPECT_EQ(result.size(), 3);
    EXPECT_TRUE(result.count("MACD"));
    EXPECT_TRUE(result.count("MACD_signal"));
    EXPECT_TRUE(result.count("MACD_histogram"));
}

TEST(BollingerBands, MultiOutput) {
    std::vector<double> data(30);
    for (int i = 0; i < 30; ++i) {
        data[i] = 100 + (i % 5) * 2;
    }
    
    BollingerBands bb(20, 2.0);
    auto result = bb.compute_multi(data);
    
    EXPECT_EQ(result.size(), 3);
    EXPECT_TRUE(result.count("BBANDS_upper"));
    EXPECT_TRUE(result.count("BBANDS_middle"));
    EXPECT_TRUE(result.count("BBANDS_lower"));
    
    // Upper should be > middle > lower
    for (size_t i = 19; i < 30; ++i) {
        EXPECT_GT(result["BBANDS_upper"][i], result["BBANDS_middle"][i]);
        EXPECT_GT(result["BBANDS_middle"][i], result["BBANDS_lower"][i]);
    }
}

int main(int argc, char** argv) {
    testing::InitGoogleTest(&argc, argv);
    return RUN_ALL_TESTS();
}
