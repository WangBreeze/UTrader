#pragma once

#include "indicator_base.h"
#include <string>
#include <map>
#include <functional>
#include <memory>

namespace quant {

class IndicatorRegistry {
public:
    using Creator = std::function<IndicatorPtr(const std::map<std::string, double>&)>;
    
    static IndicatorRegistry& instance() {
        static IndicatorRegistry reg;
        return reg;
    }
    
    void register_indicator(const std::string& name, Creator creator) {
        creators_[name] = std::move(creator);
    }
    
    IndicatorPtr create(const std::string& name, 
                       const std::map<std::string, double>& params = {}) const {
        auto it = creators_.find(name);
        if (it == creators_.end()) return nullptr;
        return it->second(params);
    }
    
    std::vector<std::string> list() const {
        std::vector<std::string> names;
        for (const auto& [name, _] : creators_) names.push_back(name);
        return names;
    }
    
private:
    std::map<std::string, Creator> creators_;
    IndicatorRegistry();
};

// Auto-register built-in indicators
void register_builtin_indicators();

} // namespace quant
