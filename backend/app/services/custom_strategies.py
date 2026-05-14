"""自定义策略系统

支持用户定义 Python 交易策略
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Any, Callable, Optional
from dataclasses import dataclass, field
from enum import Enum
import importlib.util
import sys
import os


class SignalType(Enum):
    """信号类型"""
    HOLD = 0
    BUY = 1
    SELL = -1


@dataclass
class StrategyParam:
    """策略参数定义"""
    name: str
    label: str
    type: str = "int"  # int, float, bool, select
    default: Any = None
    min_val: Optional[float] = None
    max_val: Optional[float] = None
    options: List[Dict[str, Any]] = field(default_factory=list)  # 用于 select 类型
    description: str = ""


@dataclass
class CustomStrategy:
    """自定义策略定义"""
    name: str
    display_name: str
    description: str
    category: str  # trend, reversion, momentum, custom
    params: List[StrategyParam] = field(default_factory=list)
    indicators: List[Dict[str, Any]] = field(default_factory=list)  # 依赖的指标
    signal_fn: Optional[Callable] = None
    code: str = ""  # 源代码
    author: str = "用户"
    version: str = "1.0"
    
    def generate_signal(self, context, **kwargs) -> int:
        """生成交易信号"""
        if self.signal_fn:
            return self.signal_fn(context, **kwargs)
        return SignalType.HOLD.value


# ============ 内置策略模板 ============

STRATEGY_TEMPLATES = {
    "双均线策略": {
        "name": "双均线策略",
        "display_name": "双均线交叉策略",
        "description": "当快线上穿慢线时买入，下穿时卖出",
        "category": "trend",
        "params": [
            StrategyParam("fast_period", "快线周期", "int", 5, 2, 50),
            StrategyParam("slow_period", "慢线周期", "int", 20, 5, 200)
        ],
        "indicators": [
            {"name": "SMA", "params": {"period": 5}, "output_index": 0},
            {"name": "SMA", "params": {"period": 20}, "output_index": 0}
        ],
        "code": '''def generate_signal(context, fast_period=5, slow_period=20):
    """双均线交叉策略"""
    import quant_core
    
    # 获取均线值
    fast_ma = context.get_indicator(0)  # 快线
    slow_ma = context.get_indicator(1)  # 慢线
    
    # 金叉买入
    if fast_ma > slow_ma:
        return quant_core.Signal.BUY
    # 死叉卖出
    elif fast_ma < slow_ma:
        return quant_core.Signal.SELL
    
    return quant_core.Signal.HOLD
'''
    },
    
    "MACD策略": {
        "name": "MACD策略",
        "display_name": "MACD 金叉死叉策略",
        "description": "MACD 金叉买入，死叉卖出",
        "category": "trend",
        "params": [],
        "indicators": [
            {"name": "MACD", "params": {"fast_period": 12, "slow_period": 26, "signal_period": 9}}
        ],
        "code": '''def generate_signal(context):
    """MACD 金叉死叉策略"""
    import quant_core
    
    # 获取 MACD 值
    macd = context.get_indicator(0, 0)      # MACD 线
    signal = context.get_indicator(0, 1)    # 信号线
    histogram = context.get_indicator(0, 2) # 柱状图
    
    # 金叉买入（MACD 上穿信号线）
    if macd > signal:
        return quant_core.Signal.BUY
    # 死叉卖出（MACD 下穿信号线）
    elif macd < signal:
        return quant_core.Signal.SELL
    
    return quant_core.Signal.HOLD
'''
    },
    
    "RSI反转策略": {
        "name": "RSI反转策略",
        "display_name": "RSI 超买超卖反转策略",
        "description": "RSI 低于超卖线买入，高于超买线卖出",
        "category": "reversion",
        "params": [
            StrategyParam("rsi_period", "RSI周期", "int", 14, 5, 50),
            StrategyParam("oversold", "超卖线", "int", 30, 10, 40),
            StrategyParam("overbought", "超买线", "int", 70, 60, 90)
        ],
        "indicators": [
            {"name": "RSI", "params": {"period": 14}}
        ],
        "code": '''def generate_signal(context, rsi_period=14, oversold=30, overbought=70):
    """RSI 超买超卖反转策略"""
    import quant_core
    
    # 获取 RSI 值
    rsi = context.get_indicator(0)
    
    # 超卖买入
    if rsi < oversold:
        return quant_core.Signal.BUY
    # 超买卖出
    elif rsi > overbought:
        return quant_core.Signal.SELL
    
    return quant_core.Signal.HOLD
'''
    },
    
    "布林带策略": {
        "name": "布林带策略",
        "display_name": "布林带突破策略",
        "description": "价格突破上轨卖出，突破下轨买入",
        "category": "reversion",
        "params": [
            StrategyParam("period", "周期", "int", 20, 5, 100),
            StrategyParam("std_dev", "标准差倍数", "float", 2.0, 1.0, 3.0)
        ],
        "indicators": [
            {"name": "BBANDS", "params": {"period": 20, "std_dev": 2.0}}
        ],
        "code": '''def generate_signal(context, period=20, std_dev=2.0):
    """布林带突破策略"""
    import quant_core
    
    # 获取布林带值
    upper = context.get_indicator(0, 0)  # 上轨
    middle = context.get_indicator(0, 1) # 中轨
    lower = context.get_indicator(0, 2)  # 下轨
    
    # 获取当前价格
    price = context.close
    
    # 价格突破下轨买入（超卖反弹）
    if price < lower:
        return quant_core.Signal.BUY
    # 价格突破上轨卖出（超买回落）
    elif price > upper:
        return quant_core.Signal.SELL
    
    return quant_core.Signal.HOLD
'''
    },
    
    "KDJ策略": {
        "name": "KDJ策略",
        "display_name": "KDJ 金叉死叉策略",
        "description": "K 线上穿 D 线买入，下穿卖出",
        "category": "oscillator",
        "params": [
            StrategyParam("k_period", "K周期", "int", 9, 5, 30),
            StrategyParam("d_period", "D周期", "int", 3, 2, 10)
        ],
        "indicators": [
            {"name": "KDJ", "params": {"k_period": 9, "d_period": 3}}
        ],
        "code": '''def generate_signal(context, k_period=9, d_period=3):
    """KDJ 金叉死叉策略"""
    import quant_core
    
    # 获取 KDJ 值
    k = context.get_indicator(0, 0)  # K 值
    d = context.get_indicator(0, 1)  # D 值
    j = context.get_indicator(0, 2)  # J 值
    
    # 金叉买入（K 上穿 D）
    if k > d:
        return quant_core.Signal.BUY
    # 死叉卖出（K 下穿 D）
    elif k < d:
        return quant_core.Signal.SELL
    
    return quant_core.Signal.HOLD
'''
    },
    
    "多因子策略": {
        "name": "多因子策略",
        "display_name": "多因子综合策略",
        "description": "综合多个指标信号进行交易",
        "category": "custom",
        "params": [
            StrategyParam("ma_weight", "均线权重", "float", 0.3, 0, 1),
            StrategyParam("rsi_weight", "RSI权重", "float", 0.3, 0, 1),
            StrategyParam("macd_weight", "MACD权重", "float", 0.4, 0, 1)
        ],
        "indicators": [
            {"name": "SMA", "params": {"period": 20}},
            {"name": "RSI", "params": {"period": 14}},
            {"name": "MACD", "params": {"fast_period": 12, "slow_period": 26, "signal_period": 9}}
        ],
        "code": '''def generate_signal(context, ma_weight=0.3, rsi_weight=0.3, macd_weight=0.4):
    """多因子综合策略"""
    import quant_core
    
    score = 0.0
    
    # 均线信号
    ma = context.get_indicator(0)
    price = context.close
    if price > ma:
        score += ma_weight
    else:
        score -= ma_weight
    
    # RSI 信号
    rsi = context.get_indicator(1)
    if rsi < 40:
        score += rsi_weight
    elif rsi > 60:
        score -= rsi_weight
    
    # MACD 信号
    macd = context.get_indicator(2, 0)
    signal = context.get_indicator(2, 1)
    if macd > signal:
        score += macd_weight
    else:
        score -= macd_weight
    
    # 综合判断
    if score > 0.2:
        return quant_core.Signal.BUY
    elif score < -0.2:
        return quant_core.Signal.SELL
    
    return quant_core.Signal.HOLD
'''
    }
}


class CustomStrategyManager:
    """自定义策略管理器"""
    
    def __init__(self):
        self.strategies: Dict[str, CustomStrategy] = {}
        self._load_builtin_strategies()
    
    def _load_builtin_strategies(self):
        """加载内置策略模板"""
        for name, template in STRATEGY_TEMPLATES.items():
            self.register_template(template)
    
    def register_template(self, template: Dict[str, Any]):
        """注册策略模板"""
        strategy = CustomStrategy(
            name=template["name"],
            display_name=template["display_name"],
            description=template["description"],
            category=template["category"],
            params=template.get("params", []),
            indicators=template.get("indicators", []),
            code=template.get("code", ""),
            author="系统"
        )
        
        # 编译代码
        if strategy.code:
            try:
                exec_globals = {}
                exec(strategy.code, exec_globals)
                strategy.signal_fn = exec_globals.get("generate_signal")
            except Exception as e:
                print(f"编译策略 {strategy.name} 失败: {e}")
        
        self.strategies[strategy.name] = strategy
    
    def register_custom(self, name: str, display_name: str, code: str,
                       category: str = "custom", params: List[Dict] = None,
                       indicators: List[Dict] = None, description: str = "") -> bool:
        """注册自定义策略"""
        try:
            # 解析参数
            strategy_params = []
            if params:
                for p in params:
                    strategy_params.append(StrategyParam(
                        name=p.get("name", ""),
                        label=p.get("label", ""),
                        type=p.get("type", "int"),
                        default=p.get("default", 0),
                        min_val=p.get("min"),
                        max_val=p.get("max"),
                        options=p.get("options", [])
                    ))
            
            # 编译代码
            exec_globals = {}
            exec(code, exec_globals)
            signal_fn = exec_globals.get("generate_signal")
            
            if not signal_fn:
                return False
            
            strategy = CustomStrategy(
                name=name,
                display_name=display_name,
                description=description,
                category=category,
                params=strategy_params,
                indicators=indicators or [],
                code=code,
                signal_fn=signal_fn
            )
            
            self.strategies[name] = strategy
            return True
            
        except Exception as e:
            print(f"注册自定义策略失败: {e}")
            return False
    
    def get_strategy(self, name: str) -> Optional[CustomStrategy]:
        """获取策略"""
        return self.strategies.get(name)
    
    def get_all_strategies(self) -> List[Dict[str, Any]]:
        """获取所有策略列表"""
        result = []
        for name, strategy in self.strategies.items():
            result.append({
                "name": name,
                "display_name": strategy.display_name,
                "description": strategy.description,
                "category": strategy.category,
                "params": [{"name": p.name, "label": p.label, "type": p.type, "default": p.default,
                           "min": p.min_val, "max": p.max_val} 
                          for p in strategy.params],
                "indicators": strategy.indicators,
                "author": strategy.author,
                "version": strategy.version
            })
        return result
    
    def get_strategies_by_category(self, category: str) -> List[Dict[str, Any]]:
        """按类别获取策略"""
        return [s for s in self.get_all_strategies() if s["category"] == category]
    
    def delete_strategy(self, name: str) -> bool:
        """删除策略（只能删除自定义的）"""
        if name in STRATEGY_TEMPLATES:
            return False  # 不能删除内置策略
        if name in self.strategies:
            del self.strategies[name]
            return True
        return False
    
    def get_strategy_code(self, name: str) -> str:
        """获取策略代码"""
        strategy = self.strategies.get(name)
        if strategy:
            return strategy.code
        return ""


# 全局实例
_strategy_manager = None


def get_strategy_manager() -> CustomStrategyManager:
    """获取全局策略管理器"""
    global _strategy_manager
    if _strategy_manager is None:
        _strategy_manager = CustomStrategyManager()
    return _strategy_manager


if __name__ == "__main__":
    # 测试
    manager = get_strategy_manager()
    
    print("=== 所有策略 ===")
    for s in manager.get_all_strategies():
        print(f"{s['name']}: {s['display_name']} ({s['category']})")
    
    print("\n=== 策略详情 ===")
    strategy = manager.get_strategy("双均线策略")
    if strategy:
        print(f"名称: {strategy.display_name}")
        print(f"描述: {strategy.description}")
        print(f"参数: {[p.name for p in strategy.params]}")
