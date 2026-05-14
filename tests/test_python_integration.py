"""Python-C++ 集成测试"""

import sys
from pathlib import Path

# 添加 C++ 模块路径
cpp_build_path = Path(__file__).parent.parent / "cpp_core" / "build"
if cpp_build_path.exists():
    sys.path.insert(0, str(cpp_build_path))

import pytest
import numpy as np


@pytest.fixture
def quant_core():
    """导入 C++ 模块"""
    try:
        import quant_core
        return quant_core
    except ImportError:
        pytest.skip("C++ 模块未编译")


@pytest.fixture
def sample_data(quant_core):
    """创建样本数据"""
    data = quant_core.DataBundle()
    n = 100
    data.timestamps = list(range(n))
    
    # 模拟价格数据 - 使用列表推导式
    closes = []
    price = 100.0
    for i in range(n):
        closes.append(price)
        change = 0.01 * (1 if i % 3 == 0 else -0.5)
        price *= (1 + change)
    
    data.opens = closes[:]  # 开盘价等于收盘价
    data.highs = [p * 1.02 for p in closes]
    data.lows = [p * 0.98 for p in closes]
    data.closes = closes
    data.volumes = [1000000.0] * n
    data.amounts = [p * 1000000.0 for p in closes]
    
    return data


class TestIndicators:
    """测试技术指标"""
    
    def test_sma(self, quant_core):
        sma = quant_core.SMA(20)
        data = [float(i) for i in range(100)]
        result = sma.compute(data)
        
        assert len(result) == 100
        assert result[19] == pytest.approx(9.5)  # (0+1+...+19)/20
    
    def test_ema(self, quant_core):
        ema = quant_core.EMA(20)
        data = [float(i) for i in range(100)]
        result = ema.compute(data)
        
        assert len(result) == 100
    
    def test_rsi(self, quant_core):
        rsi = quant_core.RSI(14)
        data = [100 + i * 0.5 * (1 if i % 2 == 0 else -1) for i in range(50)]
        result = rsi.compute(data)
        
        assert len(result) == 50
        # RSI should be between 0 and 100
        valid = [x for x in result[15:] if x == x]  # Filter NaN
        assert all(0 <= x <= 100 for x in valid)
    
    def test_macd(self, quant_core):
        macd = quant_core.MACD(12, 26, 9)
        data = [float(i) for i in range(100)]
        result = macd.compute_multi(data)
        
        assert "MACD" in result
        assert "MACD_signal" in result
        assert "MACD_histogram" in result
    
    def test_list_indicators(self, quant_core):
        indicators = quant_core.list_indicators()
        assert "SMA" in indicators
        assert "EMA" in indicators
        assert "MACD" in indicators
        assert "RSI" in indicators


class TestBacktestEngine:
    """测试回测引擎"""
    
    def test_basic_backtest(self, quant_core, sample_data):
        config = quant_core.BacktestConfig()
        config.initial_capital = 1000000
        
        engine = quant_core.BacktestEngine(config)
        engine.load_data(sample_data)
        engine.add_indicator("SMA", {"period": 5})
        engine.add_indicator("SMA", {"period": 20})
        
        # 双均线策略
        def signal_fn(ctx):
            # 获取指标值 (使用指标索引)
            fast = ctx.get_indicator(0)  # 第一个 SMA (period=5)
            slow = ctx.get_indicator(1)  # 第二个 SMA (period=20)
            
            if fast != fast or slow != slow:  # NaN check
                return quant_core.Signal.HOLD
            
            if fast > slow and ctx.position == 0:
                return quant_core.Signal.BUY
            if fast < slow and ctx.position > 0:
                return quant_core.Signal.SELL
            return quant_core.Signal.HOLD
        
        result = engine.run(signal_fn)
        
        # 验证结果
        assert len(result.equity_curve) == 100
        assert result.equity_curve[-1] > 0
    
    def test_backtest_with_dict_data(self, quant_core):
        """测试使用字典加载数据"""
        engine = quant_core.BacktestEngine()
        
        data = {
            "timestamp": [float(i) for i in range(50)],
            "open": [100.0 + i * 0.5 for i in range(50)],
            "high": [102.0 + i * 0.5 for i in range(50)],
            "low": [98.0 + i * 0.5 for i in range(50)],
            "close": [100.0 + i * 0.5 for i in range(50)],
            "volume": [1000000.0] * 50
        }
        
        engine.load_data(data)
        
        def signal_fn(ctx):
            return quant_core.Signal.HOLD
        
        result = engine.run(signal_fn)
        assert len(result.equity_curve) == 50
    
    def test_no_trade(self, quant_core, sample_data):
        engine = quant_core.BacktestEngine()
        engine.load_data(sample_data)
        
        def signal_fn(ctx):
            return quant_core.Signal.HOLD
        
        result = engine.run(signal_fn)
        assert result.total_trades == 0
        assert result.total_return == 0.0


class TestPerformance:
    """测试绩效统计"""
    
    def test_backtest_result_fields(self, quant_core, sample_data):
        engine = quant_core.BacktestEngine()
        engine.load_data(sample_data)
        
        # 买入持有策略
        def signal_fn(ctx):
            if ctx.index == 0:
                return quant_core.Signal.BUY
            return quant_core.Signal.HOLD
        
        result = engine.run(signal_fn)
        
        # 检查所有字段都存在
        assert hasattr(result, 'total_return')
        assert hasattr(result, 'annual_return')
        assert hasattr(result, 'sharpe_ratio')
        assert hasattr(result, 'max_drawdown')
        assert hasattr(result, 'win_rate')
        assert hasattr(result, 'profit_factor')
        assert hasattr(result, 'total_trades')


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
