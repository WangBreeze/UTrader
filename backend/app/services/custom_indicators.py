"""自定义指标系统

支持用户定义 Python 技术指标
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Any, Callable, Optional
from dataclasses import dataclass, field
from enum import Enum


class IndicatorType(Enum):
    """指标类型"""
    SINGLE = "single"      # 单输出指标
    MULTI = "multi"        # 多输出指标


@dataclass
class IndicatorParam:
    """指标参数定义"""
    name: str
    label: str
    type: str = "int"  # int, float, bool
    default: Any = None
    min_val: Optional[float] = None
    max_val: Optional[float] = None
    description: str = ""


@dataclass
class CustomIndicator:
    """自定义指标定义"""
    name: str
    display_name: str
    description: str
    category: str  # trend, oscillator, volatility, volume
    indicator_type: IndicatorType
    params: List[IndicatorParam] = field(default_factory=list)
    compute_fn: Optional[Callable] = None
    outputs: List[str] = field(default_factory=list)  # 输出名称列表
    code: str = ""  # 源代码
    
    def compute(self, data: Dict[str, np.ndarray], **kwargs) -> Dict[str, np.ndarray]:
        """计算指标"""
        if self.compute_fn:
            return self.compute_fn(data, **kwargs)
        return {}


# ============ 内置自定义指标模板 ============

INDICATOR_TEMPLATES = {
    "VWAP": {
        "name": "VWAP",
        "display_name": "成交量加权平均价",
        "description": "Volume Weighted Average Price",
        "category": "trend",
        "indicator_type": IndicatorType.SINGLE,
        "params": [
            IndicatorParam("period", "周期", "int", 20, 1, 200)
        ],
        "outputs": ["vwap"],
        "code": '''def compute(data, period=20):
    """VWAP 计算"""
    close = data.get('close', np.array([]))
    volume = data.get('volume', np.array([]))
    
    if len(close) == 0 or len(volume) == 0:
        return {"vwap": np.array([])}
    
    # 典型价格
    high = data.get('high', close)
    low = data.get('low', close)
    typical_price = (high + low + close) / 3
    
    # 累积成交量加权价格
    cum_tpv = np.cumsum(typical_price * volume)
    cum_vol = np.cumsum(volume)
    
    # 避免除零
    cum_vol = np.where(cum_vol == 0, 1, cum_vol)
    
    vwap = cum_tpv / cum_vol
    
    return {"vwap": vwap}
'''
    },
    
    "OBV": {
        "name": "OBV",
        "display_name": "能量潮指标",
        "description": "On Balance Volume",
        "category": "volume",
        "indicator_type": IndicatorType.SINGLE,
        "params": [],
        "outputs": ["obv"],
        "code": '''def compute(data):
    """OBV 计算"""
    close = data.get('close', np.array([]))
    volume = data.get('volume', np.array([]))
    
    if len(close) < 2 or len(volume) == 0:
        return {"obv": np.array([])}
    
    obv = np.zeros(len(close))
    obv[0] = volume[0]
    
    for i in range(1, len(close)):
        if close[i] > close[i-1]:
            obv[i] = obv[i-1] + volume[i]
        elif close[i] < close[i-1]:
            obv[i] = obv[i-1] - volume[i]
        else:
            obv[i] = obv[i-1]
    
    return {"obv": obv}
'''
    },
    
    "WILLR": {
        "name": "WILLR",
        "display_name": "威廉指标",
        "description": "Williams %R",
        "category": "oscillator",
        "indicator_type": IndicatorType.SINGLE,
        "params": [
            IndicatorParam("period", "周期", "int", 14, 2, 100)
        ],
        "outputs": ["willr"],
        "code": '''def compute(data, period=14):
    """Williams %R 计算"""
    high = data.get('high', np.array([]))
    low = data.get('low', np.array([]))
    close = data.get('close', np.array([]))
    
    n = len(close)
    if n < period:
        return {"willr": np.array([])}
    
    willr = np.full(n, np.nan)
    
    for i in range(period - 1, n):
        highest = np.max(high[i-period+1:i+1])
        lowest = np.min(low[i-period+1:i+1])
        
        if highest == lowest:
            willr[i] = -50.0
        else:
            willr[i] = -100 * (highest - close[i]) / (highest - lowest)
    
    return {"willr": willr}
'''
    },
    
    "CCI": {
        "name": "CCI",
        "display_name": "商品通道指数",
        "description": "Commodity Channel Index",
        "category": "oscillator",
        "indicator_type": IndicatorType.SINGLE,
        "params": [
            IndicatorParam("period", "周期", "int", 20, 5, 100)
        ],
        "outputs": ["cci"],
        "code": '''def compute(data, period=20):
    """CCI 计算"""
    high = data.get('high', np.array([]))
    low = data.get('low', np.array([]))
    close = data.get('close', np.array([]))
    
    n = len(close)
    if n < period:
        return {"cci": np.array([])}
    
    # 典型价格
    tp = (high + low + close) / 3
    
    cci = np.full(n, np.nan)
    
    for i in range(period - 1, n):
        tp_slice = tp[i-period+1:i+1]
        tp_mean = np.mean(tp_slice)
        tp_mad = np.mean(np.abs(tp_slice - tp_mean))
        
        if tp_mad == 0:
            cci[i] = 0
        else:
            cci[i] = (tp[i] - tp_mean) / (0.015 * tp_mad)
    
    return {"cci": cci}
'''
    },
    
    "DMI": {
        "name": "DMI",
        "display_name": "动向指标",
        "description": "Directional Movement Index",
        "category": "trend",
        "indicator_type": IndicatorType.MULTI,
        "params": [
            IndicatorParam("period", "周期", "int", 14, 5, 50)
        ],
        "outputs": ["pdi", "mdi", "adx"],
        "code": '''def compute(data, period=14):
    """DMI 计算"""
    high = data.get('high', np.array([]))
    low = data.get('low', np.array([]))
    close = data.get('close', np.array([]))
    
    n = len(close)
    if n < period + 1:
        return {"pdi": np.array([]), "mdi": np.array([]), "adx": np.array([])}
    
    # 计算 TR, +DM, -DM
    tr = np.zeros(n)
    plus_dm = np.zeros(n)
    minus_dm = np.zeros(n)
    
    for i in range(1, n):
        hl = high[i] - low[i]
        hc = abs(high[i] - close[i-1])
        lc = abs(low[i] - close[i-1])
        tr[i] = max(hl, hc, lc)
        
        up = high[i] - high[i-1]
        down = low[i-1] - low[i]
        
        plus_dm[i] = up if (up > down and up > 0) else 0
        minus_dm[i] = down if (down > up and down > 0) else 0
    
    # 平滑
    atr = np.zeros(n)
    smooth_plus = np.zeros(n)
    smooth_minus = np.zeros(n)
    
    atr[period] = np.sum(tr[1:period+1])
    smooth_plus[period] = np.sum(plus_dm[1:period+1])
    smooth_minus[period] = np.sum(minus_dm[1:period+1])
    
    for i in range(period + 1, n):
        atr[i] = atr[i-1] - atr[i-1]/period + tr[i]
        smooth_plus[i] = smooth_plus[i-1] - smooth_plus[i-1]/period + plus_dm[i]
        smooth_minus[i] = smooth_minus[i-1] - smooth_minus[i-1]/period + minus_dm[i]
    
    # 计算 +DI, -DI
    atr_safe = np.where(atr == 0, 1, atr)
    pdi = 100 * smooth_plus / atr_safe
    mdi = 100 * smooth_minus / atr_safe
    
    # 计算 ADX
    di_sum = pdi + mdi
    di_sum_safe = np.where(di_sum == 0, 1, di_sum)
    dx = 100 * np.abs(pdi - mdi) / di_sum_safe
    
    adx = np.full(n, np.nan)
    adx[2*period-1] = np.mean(dx[period:2*period])
    for i in range(2*period, n):
        adx[i] = (adx[i-1] * (period-1) + dx[i]) / period
    
    return {"pdi": pdi, "mdi": mdi, "adx": adx}
'''
    },
    
    "BOLL": {
        "name": "BOLL",
        "display_name": "布林带宽度",
        "description": "Bollinger Bandwidth",
        "category": "volatility",
        "indicator_type": IndicatorType.MULTI,
        "params": [
            IndicatorParam("period", "周期", "int", 20, 5, 100),
            IndicatorParam("std_dev", "标准差倍数", "float", 2.0, 0.5, 4.0)
        ],
        "outputs": ["bandwidth", "percent_b"],
        "code": '''def compute(data, period=20, std_dev=2.0):
    """布林带宽度计算"""
    close = data.get('close', np.array([]))
    
    n = len(close)
    if n < period:
        return {"bandwidth": np.array([]), "percent_b": np.array([])}
    
    bandwidth = np.full(n, np.nan)
    percent_b = np.full(n, np.nan)
    
    for i in range(period - 1, n):
        sma = np.mean(close[i-period+1:i+1])
        std = np.std(close[i-period+1:i+1])
        
        upper = sma + std_dev * std
        lower = sma - std_dev * std
        
        if sma > 0:
            bandwidth[i] = (upper - lower) / sma
        
        if upper > lower:
            percent_b[i] = (close[i] - lower) / (upper - lower)
    
    return {"bandwidth": bandwidth, "percent_b": percent_b}
'''
    },
    
    "SAR": {
        "name": "SAR",
        "display_name": "抛物线指标",
        "description": "Parabolic SAR",
        "category": "trend",
        "indicator_type": IndicatorType.SINGLE,
        "params": [
            IndicatorParam("af_start", "初始加速因子", "float", 0.02, 0.01, 0.1),
            IndicatorParam("af_max", "最大加速因子", "float", 0.2, 0.1, 0.5),
            IndicatorParam("af_step", "加速因子步长", "float", 0.02, 0.01, 0.1)
        ],
        "outputs": ["sar"],
        "code": '''def compute(data, af_start=0.02, af_max=0.2, af_step=0.02):
    """Parabolic SAR 计算"""
    high = data.get('high', np.array([]))
    low = data.get('low', np.array([]))
    
    n = len(high)
    if n < 2:
        return {"sar": np.array([])}
    
    sar = np.zeros(n)
    trend = 1  # 1=上涨, -1=下跌
    ep = high[0]  # 极值点
    af = af_start
    
    sar[0] = low[0]
    
    for i in range(1, n):
        # 计算新 SAR
        sar[i] = sar[i-1] + af * (ep - sar[i-1])
        
        if trend == 1:  # 上涨趋势
            # SAR 不能高于前两根 K 线低点
            if i >= 2:
                sar[i] = min(sar[i], low[i-1], low[i-2])
            
            # 检查趋势反转
            if low[i] < sar[i]:
                trend = -1
                sar[i] = ep
                ep = low[i]
                af = af_start
            else:
                if high[i] > ep:
                    ep = high[i]
                    af = min(af + af_step, af_max)
        else:  # 下跌趋势
            # SAR 不能低于前两根 K 线高点
            if i >= 2:
                sar[i] = max(sar[i], high[i-1], high[i-2])
            
            # 检查趋势反转
            if high[i] > sar[i]:
                trend = 1
                sar[i] = ep
                ep = high[i]
                af = af_start
            else:
                if low[i] < ep:
                    ep = low[i]
                    af = min(af + af_step, af_max)
    
    return {"sar": sar}
'''
    },
    
    "MFI": {
        "name": "MFI",
        "display_name": "资金流量指标",
        "description": "Money Flow Index",
        "category": "oscillator",
        "indicator_type": IndicatorType.SINGLE,
        "params": [
            IndicatorParam("period", "周期", "int", 14, 5, 50)
        ],
        "outputs": ["mfi"],
        "code": '''def compute(data, period=14):
    """MFI 计算"""
    high = data.get('high', np.array([]))
    low = data.get('low', np.array([]))
    close = data.get('close', np.array([]))
    volume = data.get('volume', np.array([]))
    
    n = len(close)
    if n < period + 1:
        return {"mfi": np.array([])}
    
    # 典型价格
    tp = (high + low + close) / 3
    
    # 资金流量
    mf = tp * volume
    
    # 正负资金流量
    pos_mf = np.zeros(n)
    neg_mf = np.zeros(n)
    
    for i in range(1, n):
        if tp[i] > tp[i-1]:
            pos_mf[i] = mf[i]
        elif tp[i] < tp[i-1]:
            neg_mf[i] = mf[i]
    
    mfi = np.full(n, np.nan)
    
    for i in range(period, n):
        pos_sum = np.sum(pos_mf[i-period+1:i+1])
        neg_sum = np.sum(neg_mf[i-period+1:i+1])
        
        if neg_sum == 0:
            mfi[i] = 100
        else:
            mfr = pos_sum / neg_sum
            mfi[i] = 100 - (100 / (1 + mfr))
    
    return {"mfi": mfi}
'''
    }
}


class CustomIndicatorManager:
    """自定义指标管理器"""
    
    def __init__(self):
        self.indicators: Dict[str, CustomIndicator] = {}
        self._load_builtin_indicators()
    
    def _load_builtin_indicators(self):
        """加载内置指标模板"""
        for name, template in INDICATOR_TEMPLATES.items():
            self.register_template(template)
    
    def register_template(self, template: Dict[str, Any]):
        """注册指标模板"""
        indicator = CustomIndicator(
            name=template["name"],
            display_name=template["display_name"],
            description=template["description"],
            category=template["category"],
            indicator_type=template["indicator_type"],
            params=template.get("params", []),
            outputs=template.get("outputs", []),
            code=template.get("code", "")
        )
        
        # 编译代码
        if indicator.code:
            try:
                exec_globals = {"np": np, "pd": pd}
                exec(indicator.code, exec_globals)
                indicator.compute_fn = exec_globals.get("compute")
            except Exception as e:
                print(f"编译指标 {name} 失败: {e}")
        
        self.indicators[name] = indicator
    
    def register_custom(self, name: str, display_name: str, code: str, 
                       category: str = "custom", params: List[Dict] = None,
                       outputs: List[str] = None, description: str = "") -> bool:
        """注册自定义指标"""
        try:
            # 解析参数
            indicator_params = []
            if params:
                for p in params:
                    indicator_params.append(IndicatorParam(
                        name=p.get("name", ""),
                        label=p.get("label", ""),
                        type=p.get("type", "int"),
                        default=p.get("default", 0),
                        min_val=p.get("min"),
                        max_val=p.get("max")
                    ))
            
            # 编译代码
            exec_globals = {"np": np, "pd": pd}
            exec(code, exec_globals)
            compute_fn = exec_globals.get("compute")
            
            if not compute_fn:
                return False
            
            indicator = CustomIndicator(
                name=name,
                display_name=display_name,
                description=description,
                category=category,
                indicator_type=IndicatorType.MULTI if outputs and len(outputs) > 1 else IndicatorType.SINGLE,
                params=indicator_params,
                outputs=outputs or [name.lower()],
                code=code,
                compute_fn=compute_fn
            )
            
            self.indicators[name] = indicator
            return True
            
        except Exception as e:
            print(f"注册自定义指标失败: {e}")
            return False
    
    def get_indicator(self, name: str) -> Optional[CustomIndicator]:
        """获取指标"""
        return self.indicators.get(name)
    
    def get_all_indicators(self) -> List[Dict[str, Any]]:
        """获取所有指标列表"""
        result = []
        for name, indicator in self.indicators.items():
            result.append({
                "name": name,
                "display_name": indicator.display_name,
                "description": indicator.description,
                "category": indicator.category,
                "type": indicator.indicator_type.value,
                "params": [{"name": p.name, "label": p.label, "type": p.type, "default": p.default} 
                          for p in indicator.params],
                "outputs": indicator.outputs
            })
        return result
    
    def get_indicators_by_category(self, category: str) -> List[Dict[str, Any]]:
        """按类别获取指标"""
        return [ind for ind in self.get_all_indicators() if ind["category"] == category]
    
    def compute_indicator(self, name: str, data: Dict[str, np.ndarray], **kwargs) -> Dict[str, np.ndarray]:
        """计算指标"""
        indicator = self.indicators.get(name)
        if not indicator:
            return {}
        return indicator.compute(data, **kwargs)
    
    def delete_indicator(self, name: str) -> bool:
        """删除指标（只能删除自定义的）"""
        if name in INDICATOR_TEMPLATES:
            return False  # 不能删除内置指标
        if name in self.indicators:
            del self.indicators[name]
            return True
        return False


# 全局实例
_indicator_manager = None


def get_indicator_manager() -> CustomIndicatorManager:
    """获取全局指标管理器"""
    global _indicator_manager
    if _indicator_manager is None:
        _indicator_manager = CustomIndicatorManager()
    return _indicator_manager


if __name__ == "__main__":
    # 测试
    manager = get_indicator_manager()
    
    print("=== 所有指标 ===")
    for ind in manager.get_all_indicators():
        print(f"{ind['name']}: {ind['display_name']} ({ind['category']})")
    
    # 测试计算
    test_data = {
        'high': np.random.uniform(10, 20, 100),
        'low': np.random.uniform(5, 15, 100),
        'close': np.random.uniform(8, 18, 100),
        'volume': np.random.uniform(1000, 5000, 100)
    }
    
    print("\n=== 测试 VWAP 计算 ===")
    result = manager.compute_indicator("VWAP", test_data, period=20)
    print(f"VWAP: {result.get('vwap', np.array([]))[:5]}")
