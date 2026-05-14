"""双均线策略

经典的趋势跟踪策略
"""

from backend.services.strategy_base import StrategyBase


class Strategy(StrategyBase):
    """双均线策略"""
    
    name = "双均线策略"
    description = "当短期均线上穿长期均线时买入，下穿时卖出"
    
    default_params = {
        "fast_period": 5,
        "slow_period": 20
    }
    
    def configure_indicators(self, engine, params):
        """配置技术指标"""
        params = self.get_params(params)
        engine.add_indicator("SMA", {"period": params["fast_period"]})
        engine.add_indicator("SMA", {"period": params["slow_period"]})
    
    def create_signal_fn(self, params):
        """创建信号函数"""
        def signal_fn(ctx):
            # 获取均线值 (使用指标索引)
            fast_ma = ctx.get_indicator(0)  # 第一个 SMA
            slow_ma = ctx.get_indicator(1)  # 第二个 SMA
            
            if fast_ma != fast_ma or slow_ma != slow_ma:  # NaN check
                return 0
            
            # 金叉买入
            if fast_ma > slow_ma and ctx.position == 0:
                return 1
            
            # 死叉卖出
            if fast_ma < slow_ma and ctx.position > 0:
                return -1
            
            return 0
        
        return signal_fn
