#include "../../include/indicators/registry.h"
#include "../../include/indicators/builtin.h"

namespace quant {

IndicatorRegistry::IndicatorRegistry() {
    // Registration happens here, but we don't call register_builtin_indicators()
    // to avoid recursion. Instead, we register directly.
    
    register_indicator("SMA", [](const std::map<std::string, double>& params) {
        int period = 20;
        auto it = params.find("period");
        if (it != params.end()) period = static_cast<int>(it->second);
        return std::make_unique<SMA>(period);
    });
    
    register_indicator("EMA", [](const std::map<std::string, double>& params) {
        int period = 20;
        auto it = params.find("period");
        if (it != params.end()) period = static_cast<int>(it->second);
        return std::make_unique<EMA>(period);
    });
    
    register_indicator("MACD", [](const std::map<std::string, double>& params) {
        int fast = 12, slow = 26, signal = 9;
        auto it = params.find("fast");
        if (it != params.end()) fast = static_cast<int>(it->second);
        it = params.find("slow");
        if (it != params.end()) slow = static_cast<int>(it->second);
        it = params.find("signal");
        if (it != params.end()) signal = static_cast<int>(it->second);
        return std::make_unique<MACD>(fast, slow, signal);
    });
    
    register_indicator("RSI", [](const std::map<std::string, double>& params) {
        int period = 14;
        auto it = params.find("period");
        if (it != params.end()) period = static_cast<int>(it->second);
        return std::make_unique<RSI>(period);
    });
    
    register_indicator("BBANDS", [](const std::map<std::string, double>& params) {
        int period = 20;
        double std_dev = 2.0;
        auto it = params.find("period");
        if (it != params.end()) period = static_cast<int>(it->second);
        it = params.find("std_dev");
        if (it != params.end()) std_dev = it->second;
        return std::make_unique<BollingerBands>(period, std_dev);
    });
    
    register_indicator("ROC", [](const std::map<std::string, double>& params) {
        int period = 12;
        auto it = params.find("period");
        if (it != params.end()) period = static_cast<int>(it->second);
        return std::make_unique<ROC>(period);
    });
}

void register_builtin_indicators() {
    // This function is now a no-op since registration happens in constructor
    // It exists for backward compatibility
}

} // namespace quant
