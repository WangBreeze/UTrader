"""
WonderTrader 风格的策略示例
展示如何使用新的策略架构
"""

from typing import Dict, Any
import logging

from ..services.strategy_context import CtaStraCtx, HftStraCtx
from ..services.data_manager import TickData, BarData


class DualThrustStrategy:
    """
    DualThrust 策略
    借鉴 WonderTrader 的经典策略示例
    """
    
    def __init__(self, ctx: CtaStraCtx, 
                 period: str = "d",
                 lookback: int = 4,
                 k1: float = 0.5,
                 k2: float = 0.5):
        """
        初始化策略
        
        Args:
            ctx: 策略上下文
            period: K线周期
            lookback: 回看周期数
            k1: 上轨系数
            k2: 下轨系数
        """
        self._ctx = ctx
        self._period = period
        self._lookback = lookback
        self._k1 = k1
        self._k2 = k2
        
        self._logger = logging.getLogger("DualThrust")
        
        # 策略状态
        self._highs = []
        self._lows = []
        self._closes = []
        self._upper = 0.0
        self._lower = 0.0
        self._position = 0
    
    def on_init(self):
        """策略初始化"""
        self._ctx.stra_log_info("DualThrust策略初始化")
        
        # 加载历史数据
        bars = self._ctx.stra_get_bars("000001", self._period, self._lookback)
        for bar in bars:
            self._highs.append(bar.high)
            self._lows.append(bar.low)
            self._closes.append(bar.close)
    
    def on_bar(self, code: str, period: str, bar: BarData):
        """K线回调"""
        if period != self._period:
            return
        
        # 更新数据
        self._highs.append(bar.high)
        self._lows.append(bar.low)
        self._closes.append(bar.close)
        
        # 保持固定长度
        if len(self._highs) > self._lookback:
            self._highs = self._highs[-self._lookback:]
            self._lows = self._lows[-self._lookback:]
            self._closes = self._closes[-self._lookback:]
        
        # 计算通道
        if len(self._highs) < self._lookback:
            return
        
        # 计算Range
        high_max = max(self._highs)
        low_min = min(self._lows)
        close_last = self._closes[-1]
        
        range_val = high_max - low_min
        
        # 计算上下轨
        self._upper = bar.open + self._k1 * range_val
        self._lower = bar.open - self._k2 * range_val
        
        # 交易逻辑
        if bar.close > self._upper and self._position <= 0:
            # 突破上轨，买入
            self._ctx.stra_set_position(code, 100, "突破上轨")
            self._position = 100
            self._ctx.stra_log_info(f"突破上轨 {self._upper:.2f}，买入")
        
        elif bar.close < self._lower and self._position >= 0:
            # 突破下轨，卖出
            self._ctx.stra_set_position(code, 0, "突破下轨")
            self._position = 0
            self._ctx.stra_log_info(f"突破下轨 {self._lower:.2f}，卖出")


class GridStrategy:
    """
    网格策略
    借鉴 WonderTrader 的多标的策略设计
    """
    
    def __init__(self, ctx: CtaStraCtx,
                 grid_size: float = 0.02,
                 position_per_grid: int = 100,
                 max_grids: int = 5):
        """
        初始化策略
        
        Args:
            ctx: 策略上下文
            grid_size: 网格大小（百分比）
            position_per_grid: 每格仓位
            max_grids: 最大网格数
        """
        self._ctx = ctx
        self._grid_size = grid_size
        self._position_per_grid = position_per_grid
        self._max_grids = max_grids
        
        self._logger = logging.getLogger("Grid")
        
        # 网格状态
        self._grids: Dict[str, Dict] = {}
        self._base_price = 0.0
    
    def on_init(self):
        """策略初始化"""
        self._ctx.stra_log_info("网格策略初始化")
    
    def on_bar(self, code: str, period: str, bar: BarData):
        """K线回调"""
        if code not in self._grids:
            self._grids[code] = {
                'base_price': bar.close,
                'position': 0,
                'grids': 0
            }
        
        grid_info = self._grids[code]
        base_price = grid_info['base_price']
        current_pos = grid_info['position']
        
        # 计算当前价格所在的网格
        price_change = (bar.close - base_price) / base_price
        current_grid = int(price_change / self._grid_size)
        
        # 计算目标仓位
        target_grid = max(-self._max_grids, min(self._max_grids, current_grid))
        target_pos = target_grid * self._position_per_grid
        
        # 调整仓位
        if target_pos != current_pos:
            self._ctx.stra_set_position(code, target_pos, f"网格{target_grid}")
            grid_info['position'] = target_pos
            grid_info['grids'] = target_grid
            
            self._ctx.stra_log_info(
                f"网格调整: {code} 网格{target_grid} 仓位{target_pos}"
            )


class MomentumStrategy:
    """
    动量策略
    借鉴 WonderTrader 的选股策略设计
    """
    
    def __init__(self, ctx: Any,
                 period: str = "d",
                 lookback: int = 20,
                 threshold: float = 0.05):
        """
        初始化策略
        
        Args:
            ctx: 策略上下文
            period: K线周期
            lookback: 回看周期数
            threshold: 动量阈值
        """
        self._ctx = ctx
        self._period = period
        self._lookback = lookback
        self._threshold = threshold
        
        self._logger = logging.getLogger("Momentum")
        
        # 候选股票
        self._candidates: Dict[str, float] = {}
    
    def on_init(self):
        """策略初始化"""
        self._ctx.stra_log_info("动量策略初始化")
    
    def on_schedule(self, cur_date: str, cur_time: str):
        """定时调度"""
        # 获取所有股票
        codes = self._ctx.stra_get_all_codes()
        
        # 计算动量
        momentum_scores = {}
        for code in codes:
            bars = self._ctx.stra_get_bars(code, self._period, self._lookback)
            if len(bars) < self._lookback:
                continue
            
            # 计算动量
            close_now = bars[-1].close
            close_prev = bars[0].close
            momentum = (close_now - close_prev) / close_prev
            
            momentum_scores[code] = momentum
        
        # 筛选强势股
        strong_stocks = {
            code: score for code, score in momentum_scores.items()
            if score > self._threshold
        }
        
        # 设置目标仓位
        if strong_stocks:
            position_per_stock = 100000 / len(strong_stocks)
            for code in strong_stocks:
                self._ctx.stra_set_position(code, position_per_stock, "强势股")
        
        self._ctx.stra_log_info(
            f"动量选股: {len(strong_stocks)} 只股票入选"
        )


class SpreadStrategy:
    """
    价差策略
    借鉴 WonderTrader 的套利策略设计
    """
    
    def __init__(self, ctx: CtaStraCtx,
                 code1: str, code2: str,
                 lookback: int = 20,
                 entry_threshold: float = 2.0,
                 exit_threshold: float = 0.5):
        """
        初始化策略
        
        Args:
            ctx: 策略上下文
            code1: 合约1
            code2: 合约2
            lookback: 回看周期数
            entry_threshold: 入场阈值（标准差）
            exit_threshold: 出场阈值（标准差）
        """
        self._ctx = ctx
        self._code1 = code1
        self._code2 = code2
        self._lookback = lookback
        self._entry_threshold = entry_threshold
        self._exit_threshold = exit_threshold
        
        self._logger = logging.getLogger("Spread")
        
        # 价差数据
        self._spreads = []
        self._position = 0
    
    def on_init(self):
        """策略初始化"""
        self._ctx.stra_log_info("价差策略初始化")
        
        # 订阅两个合约
        self._ctx.sub_tick(self._code1)
        self._ctx.sub_tick(self._code2)
    
    def on_bar(self, code: str, period: str, bar: BarData):
        """K线回调"""
        # 只处理第一个合约的K线
        if code != self._code1:
            return
        
        # 获取两个合约的价格
        price1 = self._ctx.stra_get_price(self._code1)
        price2 = self._ctx.stra_get_price(self._code2)
        
        if price1 == 0 or price2 == 0:
            return
        
        # 计算价差
        spread = price1 - price2
        self._spreads.append(spread)
        
        # 保持固定长度
        if len(self._spreads) > self._lookback:
            self._spreads = self._spreads[-self._lookback:]
        
        if len(self._spreads) < self._lookback:
            return
        
        # 计算统计量
        import numpy as np
        spread_mean = np.mean(self._spreads)
        spread_std = np.std(self._spreads)
        
        if spread_std == 0:
            return
        
        # 计算Z-score
        z_score = (spread - spread_mean) / spread_std
        
        # 交易逻辑
        if z_score > self._entry_threshold and self._position <= 0:
            # 价差过高，做空价差
            self._ctx.stra_set_position(self._code1, -100, "做空价差")
            self._ctx.stra_set_position(self._code2, 100, "做空价差")
            self._position = -1
            self._ctx.stra_log_info(f"做空价差: Z={z_score:.2f}")
        
        elif z_score < -self._entry_threshold and self._position >= 0:
            # 价差过低，做多价差
            self._ctx.stra_set_position(self._code1, 100, "做多价差")
            self._ctx.stra_set_position(self._code2, -100, "做多价差")
            self._position = 1
            self._ctx.stra_log_info(f"做多价差: Z={z_score:.2f}")
        
        elif abs(z_score) < self._exit_threshold and self._position != 0:
            # 价差回归，平仓
            self._ctx.stra_set_position(self._code1, 0, "平仓")
            self._ctx.stra_set_position(self._code2, 0, "平仓")
            self._position = 0
            self._ctx.stra_log_info(f"平仓: Z={z_score:.2f}")


if __name__ == "__main__":
    # 测试
    from ..services.strategy_engine import EngineManager, EngineType
    
    manager = EngineManager()
    cta = manager.create_engine("test_cta", EngineType.CTA)
    
    # 添加策略
    ctx = cta.add_strategy("dual_thrust", DualThrustStrategy, {
        'period': 'd',
        'lookback': 4,
        'k1': 0.5,
        'k2': 0.5
    })
    
    print("策略已添加")
