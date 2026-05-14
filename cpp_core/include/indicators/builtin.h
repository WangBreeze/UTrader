#pragma once

#include "indicator_base.h"

namespace quant {

// Simple Moving Average
class SMA : public Indicator {
    int period_;
public:
    explicit SMA(int period) : period_(period) {}
    std::string name() const override { return "SMA"; }
    IndicatorResult compute(const std::vector<double>& data) override;
};

// Exponential Moving Average
class EMA : public Indicator {
    int period_;
public:
    explicit EMA(int period) : period_(period) {}
    std::string name() const override { return "EMA"; }
    IndicatorResult compute(const std::vector<double>& data) override;
};

// MACD (returns multiple outputs)
class MACD : public Indicator {
    int fast_period_, slow_period_, signal_period_;
public:
    MACD(int fast = 12, int slow = 26, int signal = 9)
        : fast_period_(fast), slow_period_(slow), signal_period_(signal) {}
    std::string name() const override { return "MACD"; }
    IndicatorResult compute(const std::vector<double>& data) override;
    std::map<std::string, IndicatorResult> compute_multi(
        const std::vector<double>& data) override;
};

// Relative Strength Index
class RSI : public Indicator {
    int period_;
public:
    explicit RSI(int period = 14) : period_(period) {}
    std::string name() const override { return "RSI"; }
    IndicatorResult compute(const std::vector<double>& data) override;
};

// Bollinger Bands
class BollingerBands : public Indicator {
    int period_;
    double std_dev_;
public:
    BollingerBands(int period = 20, double std_dev = 2.0)
        : period_(period), std_dev_(std_dev) {}
    std::string name() const override { return "BBANDS"; }
    IndicatorResult compute(const std::vector<double>& data) override;
    std::map<std::string, IndicatorResult> compute_multi(
        const std::vector<double>& data) override;
};

// Average True Range (needs high, low, close)
class ATR : public Indicator {
    int period_;
public:
    explicit ATR(int period = 14) : period_(period) {}
    std::string name() const override { return "ATR"; }
    IndicatorResult compute(const std::vector<double>& data) override { return {}; }
    IndicatorResult compute(const std::vector<double>& highs,
                           const std::vector<double>& lows,
                           const std::vector<double>& closes);
};

// KDJ
class KDJ : public Indicator {
    int period_;
    double k_smooth_, d_smooth_;
public:
    KDJ(int period = 9, double k_smooth = 3.0, double d_smooth = 3.0)
        : period_(period), k_smooth_(k_smooth), d_smooth_(d_smooth) {}
    std::string name() const override { return "KDJ"; }
    IndicatorResult compute(const std::vector<double>& data) override { return {}; }
    std::map<std::string, IndicatorResult> compute(
        const std::vector<double>& highs,
        const std::vector<double>& lows,
        const std::vector<double>& closes);
};

// Williams %R
class WR : public Indicator {
    int period_;
public:
    explicit WR(int period = 14) : period_(period) {}
    std::string name() const override { return "WR"; }
    IndicatorResult compute(const std::vector<double>& data) override { return {}; }
    IndicatorResult compute(const std::vector<double>& highs,
                           const std::vector<double>& lows,
                           const std::vector<double>& closes);
};

// Rate of Change
class ROC : public Indicator {
    int period_;
public:
    explicit ROC(int period = 12) : period_(period) {}
    std::string name() const override { return "ROC"; }
    IndicatorResult compute(const std::vector<double>& data) override;
};

// On Balance Volume
class OBV : public Indicator {
public:
    OBV() = default;
    std::string name() const override { return "OBV"; }
    IndicatorResult compute(const std::vector<double>& data) override { return {}; }
    IndicatorResult compute(const std::vector<double>& closes,
                           const std::vector<double>& volumes);
};

// Commodity Channel Index
class CCI : public Indicator {
    int period_;
public:
    explicit CCI(int period = 14) : period_(period) {}
    std::string name() const override { return "CCI"; }
    IndicatorResult compute(const std::vector<double>& data) override { return {}; }
    IndicatorResult compute(const std::vector<double>& highs,
                           const std::vector<double>& lows,
                           const std::vector<double>& closes);
};

// Average Directional Index
class ADX : public Indicator {
    int period_;
public:
    explicit ADX(int period = 14) : period_(period) {}
    std::string name() const override { return "ADX"; }
    IndicatorResult compute(const std::vector<double>& data) override { return {}; }
    IndicatorResult compute(const std::vector<double>& highs,
                           const std::vector<double>& lows,
                           const std::vector<double>& closes);
};

} // namespace quant
