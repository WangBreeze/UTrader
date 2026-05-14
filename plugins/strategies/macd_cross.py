"""MACD金叉死叉策略

基于MACD指标的趋势策略
"""

from backend.services.strategy_base import StrategyBase


class Strategy(StrategyBase):
    """MACD策略"""
    
    name = "MACD策略"
    description = "MACD金叉买入，死叉卖出"
    
    default_params = {
        "fast_period": 12,
        "slow_period": 26,
        "signal_period": 9
    }
    
    def configure_indicators(self, engine, params):
        """配置技术指标"""
        params = self.get_params(params)
        engine.add_indicator("MACD", {
            "fast": params["fast_period"],
            "slow": params["slow_period"],
            "signal": params["signal_period"]
        })
    
    def create_signal_fn(self, params):
        """创建信号函数"""
        def signal_fn(ctx):
            # MACD指标 (MACD有多个输出)
            macd = ctx.get_indicator(0, 0)       # MACD线
            signal = ctx.get_indicator(0, 1)     # 信号线
            histogram = ctx.get_indicator(0, 2)  # 柱状图
            
            if macd != macd or signal != signal:
                return 0
            
            # 金叉（柱状图由负转正）
            if histogram > 0 and ctx.position == 0:
                return 1
            
            # 死叉（柱状图由正转负）
            if histogram < 0 and ctx.position > 0:
                return -1
            
            return 0
        
        return signal_fn
