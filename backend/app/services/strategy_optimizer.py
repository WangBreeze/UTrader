"""策略参数优化器 - 网格搜索 + 蒙特卡洛模拟"""

import numpy as np
import pandas as pd
from typing import Dict, List, Any, Callable, Optional
from dataclasses import dataclass
from itertools import product
import sys
import os

# 添加项目路径
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root / "cpp_core" / "build"))


@dataclass
class OptimizationResult:
    """优化结果"""
    params: Dict[str, Any]
    total_return: float
    annual_return: float
    sharpe_ratio: float
    max_drawdown: float
    win_rate: float
    total_trades: int


class StrategyOptimizer:
    """策略参数优化器"""
    
    def __init__(self, df: pd.DataFrame, strategy_name: str, initial_capital: float = 1000000):
        self.df = df
        self.strategy_name = strategy_name
        self.initial_capital = initial_capital
    
    def grid_search(self, param_grid: Dict[str, List[Any]]) -> List[OptimizationResult]:
        """网格搜索
        
        Args:
            param_grid: 参数网格，例如 {'fast_period': [5, 10, 15], 'slow_period': [20, 30, 40]}
        
        Returns:
            优化结果列表（按夏普比率排序）
        """
        try:
            import quant_core
        except ImportError:
            print("C++ 核心模块未编译，无法进行优化")
            return []
        
        results = []
        keys = list(param_grid.keys())
        values = list(param_grid.values())
        
        # 生成参数组合
        combinations = list(product(*values))
        total = len(combinations)
        
        print(f"开始网格搜索: {total} 种参数组合")
        
        for i, combo in enumerate(combinations):
            params = dict(zip(keys, combo))
            
            # 跳过无效参数组合
            if 'fast_period' in params and 'slow_period' in params:
                if params['fast_period'] >= params['slow_period']:
                    continue
            
            try:
                result = self._run_backtest(params)
                if result:
                    results.append(result)
                
                if (i + 1) % 10 == 0:
                    print(f"进度: {i+1}/{total}")
            except Exception as e:
                continue
        
        # 按夏普比率排序
        results.sort(key=lambda x: x.sharpe_ratio, reverse=True)
        
        print(f"优化完成: {len(results)} 个有效结果")
        return results
    
    def _run_backtest(self, params: Dict[str, Any]) -> Optional[OptimizationResult]:
        """运行单次回测"""
        try:
            import quant_core
            
            engine = quant_core.BacktestEngine()
            config = quant_core.BacktestConfig()
            config.initial_capital = self.initial_capital
            engine.initialize(config)
            
            # 准备数据
            data = quant_core.DataBundle()
            data.timestamps = [int(d.timestamp()) for d in self.df.index]
            data.opens = self.df['open'].tolist()
            data.highs = self.df['high'].tolist()
            data.lows = self.df['low'].tolist()
            data.closes = self.df['close'].tolist()
            data.volumes = self.df['volume'].tolist()
            
            # 配置指标
            if self.strategy_name == "双均线策略":
                fast = params.get('fast_period', 5)
                slow = params.get('slow_period', 20)
                engine.add_indicator("SMA", fast)
                engine.add_indicator("SMA", slow)
                
                def signal_fn(ctx):
                    fast_ma = ctx.get_indicator(0)
                    slow_ma = ctx.get_indicator(1)
                    if fast_ma > slow_ma:
                        return quant_core.Signal.BUY
                    elif fast_ma < slow_ma:
                        return quant_core.Signal.SELL
                    return quant_core.Signal.HOLD
            
            elif self.strategy_name == "RSI反转策略":
                period = params.get('rsi_period', 14)
                engine.add_indicator("RSI", period)
                
                oversold = params.get('oversold', 30)
                overbought = params.get('overbought', 70)
                
                def signal_fn(ctx):
                    rsi = ctx.get_indicator(0)
                    if rsi < oversold:
                        return quant_core.Signal.BUY
                    elif rsi > overbought:
                        return quant_core.Signal.SELL
                    return quant_core.Signal.HOLD
            
            else:
                return None
            
            engine.set_signal_function(signal_fn)
            engine.run(data)
            
            result = engine.get_result()
            
            return OptimizationResult(
                params=params,
                total_return=result.total_return,
                annual_return=result.annual_return,
                sharpe_ratio=result.sharpe_ratio,
                max_drawdown=result.max_drawdown,
                win_rate=result.win_rate,
                total_trades=result.total_trades
            )
        except Exception as e:
            return None
    
    def monte_carlo(self, params: Dict[str, Any], n_simulations: int = 1000) -> Dict[str, Any]:
        """蒙特卡洛模拟
        
        对最优参数进行蒙特卡洛模拟，评估策略稳定性
        """
        try:
            import quant_core
        except ImportError:
            return {}
        
        returns_list = []
        
        for _ in range(n_simulations):
            # 随机扰动参数
            perturbed_params = {}
            for key, value in params.items():
                if isinstance(value, (int, float)):
                    noise = np.random.normal(0, value * 0.1)  # 10% 扰动
                    perturbed_params[key] = type(value)(max(1, value + noise))
                else:
                    perturbed_params[key] = value
            
            result = self._run_backtest(perturbed_params)
            if result:
                returns_list.append(result.total_return)
        
        if not returns_list:
            return {}
        
        return {
            'mean_return': np.mean(returns_list),
            'std_return': np.std(returns_list),
            'min_return': np.min(returns_list),
            'max_return': np.max(returns_list),
            'percentile_5': np.percentile(returns_list, 5),
            'percentile_95': np.percentile(returns_list, 95),
            'win_probability': sum(1 for r in returns_list if r > 0) / len(returns_list)
        }


from pathlib import Path


if __name__ == "__main__":
    print("策略优化器模块")
