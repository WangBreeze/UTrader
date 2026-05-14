"""
WonderTrader 风格的数据管理器
借鉴 WonderTrader 的数据伺服设计
"""

from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import deque
import logging
import threading
import time
import json
import os
from pathlib import Path


@dataclass
class TickData:
    """Tick数据"""
    code: str
    name: str
    price: float
    open: float
    high: float
    low: float
    pre_close: float
    volume: int
    amount: float
    bid1_price: float
    bid1_volume: int
    ask1_price: float
    ask1_volume: int
    timestamp: datetime = field(default_factory=datetime.now)
    
    @property
    def change(self) -> float:
        return self.price - self.pre_close
    
    @property
    def change_pct(self) -> float:
        return (self.change / self.pre_close * 100) if self.pre_close > 0 else 0


@dataclass
class BarData:
    """K线数据"""
    code: str
    period: str
    open: float
    high: float
    low: float
    close: float
    volume: int
    amount: float
    timestamp: datetime


class TickBuffer:
    """Tick数据缓冲区"""
    
    def __init__(self, max_size: int = 10000):
        self._buffer: deque = deque(maxlen=max_size)
        self._lock = threading.Lock()
    
    def add(self, tick: TickData):
        with self._lock:
            self._buffer.append(tick)
    
    def get_latest(self) -> Optional[TickData]:
        with self._lock:
            return self._buffer[-1] if self._buffer else None
    
    def get_last_n(self, n: int) -> List[TickData]:
        with self._lock:
            return list(self._buffer)[-n:]
    
    def clear(self):
        with self._lock:
            self._buffer.clear()


class BarBuffer:
    """K线数据缓冲区"""
    
    def __init__(self, max_size: int = 5000):
        self._buffers: Dict[str, deque] = {}
        self._lock = threading.Lock()
        self._max_size = max_size
    
    def add(self, bar: BarData):
        key = f"{bar.code}_{bar.period}"
        with self._lock:
            if key not in self._buffers:
                self._buffers[key] = deque(maxlen=self._max_size)
            self._buffers[key].append(bar)
    
    def get_latest(self, code: str, period: str) -> Optional[BarData]:
        key = f"{code}_{period}"
        with self._lock:
            buf = self._buffers.get(key)
            return buf[-1] if buf else None
    
    def get_last_n(self, code: str, period: str, n: int) -> List[BarData]:
        key = f"{code}_{period}"
        with self._lock:
            buf = self._buffers.get(key)
            return list(buf)[-n:] if buf else []


class DataManager:
    """
    数据管理器
    借鉴 WonderTrader 的数据伺服设计
    - 内存缓存
    - 多级数据访问
    - 订阅机制
    """
    
    def __init__(self):
        self._logger = logging.getLogger("DataManager")
        
        # Tick缓冲区
        self._tick_buffers: Dict[str, TickBuffer] = {}
        
        # K线缓冲区
        self._bar_buffer = BarBuffer()
        
        # 订阅回调
        self._tick_subscribers: Dict[str, List[Callable]] = {}
        self._bar_subscribers: Dict[str, List[Callable]] = {}
        
        # 数据源
        self._data_sources: Dict[str, Any] = {}
        
        # 线程锁
        self._lock = threading.Lock()
        
        # 统计
        self._tick_count = 0
        self._bar_count = 0
        self._last_update = None
    
    def register_data_source(self, name: str, source: Any):
        """注册数据源"""
        self._data_sources[name] = source
        self._logger.info(f"注册数据源: {name}")
    
    def subscribe_tick(self, code: str, callback: Callable):
        """订阅Tick数据"""
        with self._lock:
            if code not in self._tick_subscribers:
                self._tick_subscribers[code] = []
            self._tick_subscribers[code].append(callback)
            
            if code not in self._tick_buffers:
                self._tick_buffers[code] = TickBuffer()
    
    def subscribe_bar(self, code: str, period: str, callback: Callable):
        """订阅K线数据"""
        key = f"{code}_{period}"
        with self._lock:
            if key not in self._bar_subscribers:
                self._bar_subscribers[key] = []
            self._bar_subscribers[key].append(callback)
    
    def on_tick(self, tick: TickData):
        """处理Tick数据"""
        code = tick.code
        
        # 存入缓冲区
        if code not in self._tick_buffers:
            self._tick_buffers[code] = TickBuffer()
        self._tick_buffers[code].add(tick)
        
        # 更新统计
        self._tick_count += 1
        self._last_update = datetime.now()
        
        # 通知订阅者
        if code in self._tick_subscribers:
            for callback in self._tick_subscribers[code]:
                try:
                    callback(tick)
                except Exception as e:
                    self._logger.error(f"Tick回调执行失败: {e}")
    
    def on_bar(self, bar: BarData):
        """处理K线数据"""
        # 存入缓冲区
        self._bar_buffer.add(bar)
        
        # 更新统计
        self._bar_count += 1
        self._last_update = datetime.now()
        
        # 通知订阅者
        key = f"{bar.code}_{bar.period}"
        if key in self._bar_subscribers:
            for callback in self._bar_subscribers[key]:
                try:
                    callback(bar)
                except Exception as e:
                    self._logger.error(f"K线回调执行失败: {e}")
    
    def get_last_tick(self, code: str) -> Optional[TickData]:
        """获取最新Tick"""
        buffer = self._tick_buffers.get(code)
        return buffer.get_latest() if buffer else None
    
    def get_tick_slice(self, code: str, count: int) -> List[TickData]:
        """获取Tick切片"""
        buffer = self._tick_buffers.get(code)
        return buffer.get_last_n(count) if buffer else []
    
    def get_last_bar(self, code: str, period: str) -> Optional[BarData]:
        """获取最新K线"""
        return self._bar_buffer.get_latest(code, period)
    
    def get_bar_slice(self, code: str, period: str, count: int) -> List[BarData]:
        """获取K线切片"""
        return self._bar_buffer.get_last_n(code, period, count)
    
    def get_subscribed_codes(self) -> List[str]:
        """获取订阅的代码"""
        return list(self._tick_subscribers.keys())
    
    def get_status(self) -> Dict:
        """获取状态"""
        return {
            'tick_count': self._tick_count,
            'bar_count': self._bar_count,
            'subscribed_codes': len(self._tick_subscribers),
            'last_update': self._last_update.isoformat() if self._last_update else None
        }


class KlineGenerator:
    """
    K线生成器
    从Tick数据生成K线
    """
    
    def __init__(self, data_manager: DataManager, period: str = "1m"):
        self._data_manager = data_manager
        self._period = period
        self._logger = logging.getLogger(f"KlineGen.{period}")
        
        # 当前K线
        self._current_bars: Dict[str, BarData] = {}
        
        # 周期秒数
        self._period_seconds = self._get_period_seconds(period)
        
        # 订阅Tick
        self._bars_completed: List[BarData] = []
    
    def _get_period_seconds(self, period: str) -> int:
        """获取周期秒数"""
        period_map = {
            '1m': 60,
            '5m': 300,
            '15m': 900,
            '30m': 1800,
            '1h': 3600,
            'd': 86400
        }
        return period_map.get(period, 60)
    
    def on_tick(self, tick: TickData):
        """处理Tick数据"""
        code = tick.code
        now = tick.timestamp
        
        # 计算当前周期的时间戳
        period_start = self._get_period_start(now)
        
        if code not in self._current_bars:
            # 创建新K线
            self._current_bars[code] = BarData(
                code=code,
                period=self._period,
                open=tick.price,
                high=tick.price,
                low=tick.price,
                close=tick.price,
                volume=tick.volume,
                amount=tick.amount,
                timestamp=period_start
            )
        else:
            bar = self._current_bars[code]
            
            # 检查是否需要完成当前K线
            if period_start > bar.timestamp:
                # 完成当前K线
                self._bars_completed.append(bar)
                self._data_manager.on_bar(bar)
                
                # 创建新K线
                self._current_bars[code] = BarData(
                    code=code,
                    period=self._period,
                    open=tick.price,
                    high=tick.price,
                    low=tick.price,
                    close=tick.price,
                    volume=tick.volume,
                    amount=tick.amount,
                    timestamp=period_start
                )
            else:
                # 更新当前K线
                bar.high = max(bar.high, tick.price)
                bar.low = min(bar.low, tick.price)
                bar.close = tick.price
                bar.volume = tick.volume
                bar.amount = tick.amount
    
    def _get_period_start(self, dt: datetime) -> datetime:
        """获取周期开始时间"""
        if self._period == '1m':
            return dt.replace(second=0, microsecond=0)
        elif self._period == '5m':
            minute = (dt.minute // 5) * 5
            return dt.replace(minute=minute, second=0, microsecond=0)
        elif self._period == '15m':
            minute = (dt.minute // 15) * 15
            return dt.replace(minute=minute, second=0, microsecond=0)
        elif self._period == '30m':
            minute = (dt.minute // 30) * 30
            return dt.replace(minute=minute, second=0, microsecond=0)
        elif self._period == '1h':
            return dt.replace(minute=0, second=0, microsecond=0)
        elif self._period == 'd':
            return dt.replace(hour=0, minute=0, second=0, microsecond=0)
        return dt
    
    def get_completed_bars(self) -> List[BarData]:
        """获取已完成的K线"""
        bars = self._bars_completed.copy()
        self._bars_completed.clear()
        return bars


# 全局实例
_data_manager = None


def get_data_manager() -> DataManager:
    global _data_manager
    if _data_manager is None:
        _data_manager = DataManager()
    return _data_manager


if __name__ == "__main__":
    # 测试
    manager = DataManager()
    
    # 模拟Tick数据
    tick = TickData(
        code="000001",
        name="平安银行",
        price=11.50,
        open=11.40,
        high=11.55,
        low=11.35,
        pre_close=11.45,
        volume=1000000,
        amount=11500000,
        bid1_price=11.49,
        bid1_volume=1000,
        ask1_price=11.51,
        ask1_volume=1000
    )
    
    # 订阅
    def on_tick(t):
        print(f"收到Tick: {t.code} {t.price}")
    
    manager.subscribe_tick("000001", on_tick)
    manager.on_tick(tick)
    
    print(f"状态: {manager.get_status()}")
