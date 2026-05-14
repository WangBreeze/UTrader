#include "../../include/indicators/builtin.h"
#include <cmath>
#include <algorithm>
#include <numeric>
#include <limits>

namespace quant {

// ============ SMA ============
IndicatorResult SMA::compute(const std::vector<double>& data) {
    if (data.size() < static_cast<size_t>(period_)) {
        return IndicatorResult(data.size(), std::nan(""));
    }
    
    IndicatorResult result(data.size(), std::nan(""));
    double sum = 0;
    
    for (int i = 0; i < period_; ++i) {
        sum += data[i];
    }
    result[period_ - 1] = sum / period_;
    
    for (size_t i = period_; i < data.size(); ++i) {
        sum += data[i] - data[i - period_];
        result[i] = sum / period_;
    }
    
    return result;
}

// ============ EMA ============
IndicatorResult EMA::compute(const std::vector<double>& data) {
    if (data.empty()) return {};
    
    IndicatorResult result(data.size(), std::nan(""));
    double multiplier = 2.0 / (period_ + 1);
    
    // First EMA is SMA
    double sum = 0;
    for (int i = 0; i < period_ && i < static_cast<int>(data.size()); ++i) {
        sum += data[i];
    }
    result[period_ - 1] = sum / period_;
    
    for (size_t i = period_; i < data.size(); ++i) {
        result[i] = (data[i] - result[i - 1]) * multiplier + result[i - 1];
    }
    
    return result;
}

// ============ MACD ============
IndicatorResult MACD::compute(const std::vector<double>& data) {
    auto multi = compute_multi(data);
    return multi["MACD"];
}

std::map<std::string, IndicatorResult> MACD::compute_multi(
    const std::vector<double>& data) {
    
    EMA fast_ema(fast_period_);
    EMA slow_ema(slow_period_);
    
    auto fast = fast_ema.compute(data);
    auto slow = slow_ema.compute(data);
    
    IndicatorResult macd_line(data.size(), std::nan(""));
    for (size_t i = 0; i < data.size(); ++i) {
        if (!std::isnan(fast[i]) && !std::isnan(slow[i])) {
            macd_line[i] = fast[i] - slow[i];
        }
    }
    
    // Signal line (EMA of MACD)
    EMA signal_ema(signal_period_);
    auto signal_line = signal_ema.compute(macd_line);
    
    // Histogram
    IndicatorResult histogram(data.size(), std::nan(""));
    for (size_t i = 0; i < data.size(); ++i) {
        if (!std::isnan(macd_line[i]) && !std::isnan(signal_line[i])) {
            histogram[i] = macd_line[i] - signal_line[i];
        }
    }
    
    return {
        {"MACD", macd_line},
        {"MACD_signal", signal_line},
        {"MACD_histogram", histogram}
    };
}

// ============ RSI ============
IndicatorResult RSI::compute(const std::vector<double>& data) {
    if (data.size() < static_cast<size_t>(period_ + 1)) {
        return IndicatorResult(data.size(), std::nan(""));
    }
    
    IndicatorResult result(data.size(), std::nan(""));
    
    // Calculate first average gain/loss
    double avg_gain = 0, avg_loss = 0;
    for (int i = 1; i <= period_; ++i) {
        double change = data[i] - data[i - 1];
        if (change > 0) avg_gain += change;
        else avg_loss -= change;
    }
    avg_gain /= period_;
    avg_loss /= period_;
    
    // First RSI
    if (avg_loss == 0) result[period_] = 100.0;
    else {
        double rs = avg_gain / avg_loss;
        result[period_] = 100.0 - 100.0 / (1.0 + rs);
    }
    
    // Subsequent RSIs using smoothed averages
    for (size_t i = period_ + 1; i < data.size(); ++i) {
        double change = data[i] - data[i - 1];
        double gain = change > 0 ? change : 0;
        double loss = change < 0 ? -change : 0;
        
        avg_gain = (avg_gain * (period_ - 1) + gain) / period_;
        avg_loss = (avg_loss * (period_ - 1) + loss) / period_;
        
        if (avg_loss == 0) result[i] = 100.0;
        else {
            double rs = avg_gain / avg_loss;
            result[i] = 100.0 - 100.0 / (1.0 + rs);
        }
    }
    
    return result;
}

// ============ Bollinger Bands ============
IndicatorResult BollingerBands::compute(const std::vector<double>& data) {
    auto multi = compute_multi(data);
    return multi["BBANDS_middle"];
}

std::map<std::string, IndicatorResult> BollingerBands::compute_multi(
    const std::vector<double>& data) {
    
    SMA sma(period_);
    auto middle = sma.compute(data);
    
    IndicatorResult upper(data.size(), std::nan(""));
    IndicatorResult lower(data.size(), std::nan(""));
    
    for (size_t i = period_ - 1; i < data.size(); ++i) {
        double sum_sq = 0;
        for (int j = 0; j < period_; ++j) {
            double diff = data[i - j] - middle[i];
            sum_sq += diff * diff;
        }
        double std_dev = std::sqrt(sum_sq / period_);
        upper[i] = middle[i] + std_dev_ * std_dev;
        lower[i] = middle[i] - std_dev_ * std_dev;
    }
    
    return {
        {"BBANDS_upper", upper},
        {"BBANDS_middle", middle},
        {"BBANDS_lower", lower}
    };
}

// ============ ATR ============
IndicatorResult ATR::compute(const std::vector<double>& highs,
                             const std::vector<double>& lows,
                             const std::vector<double>& closes) {
    size_t n = highs.size();
    if (n < 2) return IndicatorResult(n, std::nan(""));
    
    // True Range
    IndicatorResult tr(n, std::nan(""));
    tr[0] = highs[0] - lows[0];
    
    for (size_t i = 1; i < n; ++i) {
        double hl = highs[i] - lows[i];
        double hc = std::abs(highs[i] - closes[i - 1]);
        double lc = std::abs(lows[i] - closes[i - 1]);
        tr[i] = std::max({hl, hc, lc});
    }
    
    // ATR
    IndicatorResult result(n, std::nan(""));
    double sum = 0;
    for (int i = 0; i < period_ && i < static_cast<int>(n); ++i) {
        sum += tr[i];
    }
    result[period_ - 1] = sum / period_;
    
    for (size_t i = period_; i < n; ++i) {
        result[i] = (result[i - 1] * (period_ - 1) + tr[i]) / period_;
    }
    
    return result;
}

// ============ KDJ ============
std::map<std::string, IndicatorResult> KDJ::compute(
    const std::vector<double>& highs,
    const std::vector<double>& lows,
    const std::vector<double>& closes) {
    
    size_t n = highs.size();
    IndicatorResult k(n, std::nan(""));
    IndicatorResult d(n, std::nan(""));
    IndicatorResult j(n, std::nan(""));
    
    double prev_k = 50.0, prev_d = 50.0;
    
    for (size_t i = period_ - 1; i < n; ++i) {
        // Find highest high and lowest low in period
        double hh = highs[i], ll = lows[i];
        for (int j = 1; j < period_; ++j) {
            hh = std::max(hh, highs[i - j]);
            ll = std::min(ll, lows[i - j]);
        }
        
        // RSV
        double rsv = (hh == ll) ? 50.0 : (closes[i] - ll) / (hh - ll) * 100.0;
        
        // K, D, J
        k[i] = (prev_k * (k_smooth_ - 1) + rsv) / k_smooth_;
        d[i] = (prev_d * (d_smooth_ - 1) + k[i]) / d_smooth_;
        j[i] = 3 * k[i] - 2 * d[i];
        
        prev_k = k[i];
        prev_d = d[i];
    }
    
    return {{"K", k}, {"D", d}, {"J", j}};
}

// ============ WR ============
IndicatorResult WR::compute(const std::vector<double>& highs,
                           const std::vector<double>& lows,
                           const std::vector<double>& closes) {
    size_t n = highs.size();
    IndicatorResult result(n, std::nan(""));
    
    for (size_t i = period_ - 1; i < n; ++i) {
        double hh = highs[i], ll = lows[i];
        for (int j = 1; j < period_; ++j) {
            hh = std::max(hh, highs[i - j]);
            ll = std::min(ll, lows[i - j]);
        }
        
        if (hh == ll) result[i] = -50.0;
        else result[i] = (hh - closes[i]) / (hh - ll) * -100.0;
    }
    
    return result;
}

// ============ ROC ============
IndicatorResult ROC::compute(const std::vector<double>& data) {
    size_t n = data.size();
    IndicatorResult result(n, std::nan(""));
    
    for (size_t i = period_; i < n; ++i) {
        if (data[i - period_] != 0) {
            result[i] = (data[i] - data[i - period_]) / data[i - period_] * 100.0;
        }
    }
    
    return result;
}

// ============ OBV ============
IndicatorResult OBV::compute(const std::vector<double>& closes,
                             const std::vector<double>& volumes) {
    size_t n = closes.size();
    if (n == 0) return {};
    
    IndicatorResult result(n, 0.0);
    result[0] = volumes[0];
    
    for (size_t i = 1; i < n; ++i) {
        if (closes[i] > closes[i - 1]) {
            result[i] = result[i - 1] + volumes[i];
        } else if (closes[i] < closes[i - 1]) {
            result[i] = result[i - 1] - volumes[i];
        } else {
            result[i] = result[i - 1];
        }
    }
    
    return result;
}

// ============ CCI ============
IndicatorResult CCI::compute(const std::vector<double>& highs,
                             const std::vector<double>& lows,
                             const std::vector<double>& closes) {
    size_t n = highs.size();
    IndicatorResult result(n, std::nan(""));
    
    // Typical price
    std::vector<double> tp(n);
    for (size_t i = 0; i < n; ++i) {
        tp[i] = (highs[i] + lows[i] + closes[i]) / 3.0;
    }
    
    for (size_t i = period_ - 1; i < n; ++i) {
        // Mean of typical price
        double sum = 0;
        for (int j = 0; j < period_; ++j) {
            sum += tp[i - j];
        }
        double mean = sum / period_;
        
        // Mean deviation
        double dev_sum = 0;
        for (int j = 0; j < period_; ++j) {
            dev_sum += std::abs(tp[i - j] - mean);
        }
        double mean_dev = dev_sum / period_;
        
        if (mean_dev == 0) result[i] = 0;
        else result[i] = (tp[i] - mean) / (0.015 * mean_dev);
    }
    
    return result;
}

// ============ ADX ============
IndicatorResult ADX::compute(const std::vector<double>& highs,
                             const std::vector<double>& lows,
                             const std::vector<double>& closes) {
    size_t n = highs.size();
    if (n < 2) return IndicatorResult(n, std::nan(""));
    
    // +DM, -DM
    std::vector<double> plus_dm(n, 0), minus_dm(n, 0);
    for (size_t i = 1; i < n; ++i) {
        double up = highs[i] - highs[i - 1];
        double down = lows[i - 1] - lows[i];
        
        plus_dm[i] = (up > down && up > 0) ? up : 0;
        minus_dm[i] = (down > up && down > 0) ? down : 0;
    }
    
    // True Range
    ATR atr_calc(period_);
    auto tr = atr_calc.compute(highs, lows, closes);
    
    // Smoothed +DM, -DM, TR
    IndicatorResult smoothed_plus_dm(n, std::nan(""));
    IndicatorResult smoothed_minus_dm(n, std::nan(""));
    IndicatorResult smoothed_tr(n, std::nan(""));
    
    double sum_plus = 0, sum_minus = 0, sum_tr = 0;
    for (int i = 0; i < period_ && i < static_cast<int>(n); ++i) {
        sum_plus += plus_dm[i];
        sum_minus += minus_dm[i];
        sum_tr += tr[i];
    }
    smoothed_plus_dm[period_ - 1] = sum_plus;
    smoothed_minus_dm[period_ - 1] = sum_minus;
    smoothed_tr[period_ - 1] = sum_tr;
    
    for (size_t i = period_; i < n; ++i) {
        smoothed_plus_dm[i] = smoothed_plus_dm[i - 1] - smoothed_plus_dm[i - 1] / period_ + plus_dm[i];
        smoothed_minus_dm[i] = smoothed_minus_dm[i - 1] - smoothed_minus_dm[i - 1] / period_ + minus_dm[i];
        smoothed_tr[i] = smoothed_tr[i - 1] - smoothed_tr[i - 1] / period_ + tr[i];
    }
    
    // +DI, -DI
    std::vector<double> plus_di(n, std::nan(""));
    std::vector<double> minus_di(n, std::nan(""));
    for (size_t i = period_ - 1; i < n; ++i) {
        if (smoothed_tr[i] != 0) {
            plus_di[i] = 100 * smoothed_plus_dm[i] / smoothed_tr[i];
            minus_di[i] = 100 * smoothed_minus_dm[i] / smoothed_tr[i];
        }
    }
    
    // DX
    std::vector<double> dx(n, std::nan(""));
    for (size_t i = period_ - 1; i < n; ++i) {
        double di_sum = plus_di[i] + minus_di[i];
        if (di_sum != 0) {
            dx[i] = 100 * std::abs(plus_di[i] - minus_di[i]) / di_sum;
        }
    }
    
    // ADX (smoothed DX)
    IndicatorResult adx(n, std::nan(""));
    double sum_dx = 0;
    int adx_start = 2 * period_ - 2;
    if (adx_start < static_cast<int>(n)) {
        for (int i = period_ - 1; i <= adx_start; ++i) {
            sum_dx += dx[i];
        }
        adx[adx_start] = sum_dx / period_;
        
        for (size_t i = adx_start + 1; i < n; ++i) {
            adx[i] = (adx[i - 1] * (period_ - 1) + dx[i]) / period_;
        }
    }
    
    return adx;
}

} // namespace quant
