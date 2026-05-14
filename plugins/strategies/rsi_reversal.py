"""RSI超买超卖策略

基于RSI的反转策略
"""

from backend.services.strategy_base import StrategyBase


class Strategy(StrategyBase):
    """RSI反转策略"""
    
    name = "RSI反转策略"
    description = "RSI低于30买入，高于70卖出"
    
    default_params = {
        "rsi_period": 14,
        "oversold": 30,
        "overbought": 70
    }
    
    def configure_indicators(self, engine, params):
        """配置技术指标"""
        params = self.get_params(params)
        engine.add_indicator("RSI", {"period": params["rsi_period"]})
    
    def create_signal_fn(self, params):
        """创建信号函数"""
        params = self.get_params(params)
        oversold = params["oversold"]
        overbought = params["overbought"]
        
        def signal_fn(ctx):
            rsi = ctx.get_indicator(0)
            
            if rsi != rsi:  # NaN
                return 0
            
            # 超卖买入
            if rsi < oversold and ctx.position == 0:
                return 1
            
            # 超买卖出
            if rsi > overbought and ctx.position > 0:
                return -1
            
            return 0
        
        return signal_fn
