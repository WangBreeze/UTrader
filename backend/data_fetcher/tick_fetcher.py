"""Tick级别数据获取器 - 毫秒级实时行情"""

import time
import json
import threading
import requests
from datetime import datetime
from typing import Dict, List, Callable, Optional, Tuple
from dataclasses import dataclass, field
from collections import deque
import os
from pathlib import Path


@dataclass
class TickData:
    """Tick数据"""
    symbol: str
    name: str
    timestamp: float  # Unix时间戳（毫秒级）
    price: float
    volume: int
    amount: float
    bid1_price: float  # 买一价
    bid1_volume: int   # 买一量
    ask1_price: float  # 卖一价
    ask1_volume: int   # 卖一量
    open: float
    high: float
    low: float
    pre_close: float
    change: float
    change_pct: float
    
    def to_dict(self) -> dict:
        return {
            'symbol': self.symbol,
            'name': self.name,
            'timestamp': self.timestamp,
            'time': datetime.fromtimestamp(self.timestamp / 1000).strftime('%H:%M:%S.%f')[:-3],
            'price': self.price,
            'volume': self.volume,
            'amount': self.amount,
            'bid1': f"{self.bid1_price:.2f} x {self.bid1_volume}",
            'ask1': f"{self.ask1_price:.2f} x {self.ask1_volume}",
            'change': self.change,
            'change_pct': self.change_pct
        }


class SinaTickFetcher:
    """新浪财经Tick数据获取器（HTTP轮询）"""
    
    URL = "https://hq.sinajs.cn/list="
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0',
            'Referer': 'https://finance.sina.com.cn'
        })
    
    def fetch_tick(self, symbol: str) -> Optional[TickData]:
        """获取单只股票tick数据"""
        market = 'sh' if symbol.startswith(('6', '9')) else 'sz'
        
        try:
            resp = self.session.get(
                f"{self.URL}{market}{symbol}",
                timeout=2
            )
            resp.encoding = 'gbk'
            
            # 解析数据
            data_str = resp.text
            if '""' in data_str:
                return None
            
            start = data_str.find('"') + 1
            end = data_str.rfind('"')
            if start <= 0 or end <= 0:
                return None
            
            values = data_str[start:end].split(',')
            if len(values) < 32:
                return None
            
            price = float(values[3])
            pre_close = float(values[2])
            
            return TickData(
                symbol=symbol,
                name=values[0],
                timestamp=time.time() * 1000,
                price=price,
                volume=int(float(values[8])),
                amount=float(values[9]),
                bid1_price=float(values[11]),
                bid1_volume=int(float(values[10])),
                ask1_price=float(values[21]),
                ask1_volume=int(float(values[20])),
                open=float(values[1]),
                high=float(values[4]),
                low=float(values[5]),
                pre_close=pre_close,
                change=price - pre_close,
                change_pct=(price - pre_close) / pre_close * 100 if pre_close > 0 else 0
            )
        except Exception as e:
            return None
    
    def fetch_batch(self, symbols: List[str]) -> Dict[str, TickData]:
        """批量获取tick数据"""
        if not symbols:
            return {}
        
        # 构建请求
        full_symbols = []
        for s in symbols:
            market = 'sh' if s.startswith(('6', '9')) else 'sz'
            full_symbols.append(f"{market}{s}")
        
        try:
            resp = self.session.get(
                f"{self.URL}{','.join(full_symbols)}",
                timeout=5
            )
            resp.encoding = 'gbk'
            
            result = {}
            lines = resp.text.strip().split('\n')
            
            for i, line in enumerate(lines):
                if i < len(symbols):
                    symbol = symbols[i]
                    if '""' not in line:
                        start = line.find('"') + 1
                        end = line.rfind('"')
                        if start > 0 and end > 0:
                            values = line[start:end].split(',')
                            if len(values) >= 32:
                                price = float(values[3])
                                pre_close = float(values[2])
                                
                                result[symbol] = TickData(
                                    symbol=symbol,
                                    name=values[0],
                                    timestamp=time.time() * 1000,
                                    price=price,
                                    volume=int(float(values[8])),
                                    amount=float(values[9]),
                                    bid1_price=float(values[11]),
                                    bid1_volume=int(float(values[10])),
                                    ask1_price=float(values[21]),
                                    ask1_volume=int(float(values[20])),
                                    open=float(values[1]),
                                    high=float(values[4]),
                                    low=float(values[5]),
                                    pre_close=pre_close,
                                    change=price - pre_close,
                                    change_pct=(price - pre_close) / pre_close * 100 if pre_close > 0 else 0
                                )
            
            return result
        except Exception as e:
            return {}


class TickBuffer:
    """Tick数据缓冲区"""
    
    def __init__(self, max_size: int = 10000):
        self.max_size = max_size
        self.buffers: Dict[str, deque] = {}
        self.lock = threading.Lock()
    
    def add(self, tick: TickData):
        """添加tick数据"""
        with self.lock:
            if tick.symbol not in self.buffers:
                self.buffers[tick.symbol] = deque(maxlen=self.max_size)
            self.buffers[tick.symbol].append(tick)
    
    def get(self, symbol: str, n: int = 100) -> List[TickData]:
        """获取最近n条tick数据"""
        with self.lock:
            if symbol not in self.buffers:
                return []
            buf = self.buffers[symbol]
            return list(buf)[-n:]
    
    def get_latest(self, symbol: str) -> Optional[TickData]:
        """获取最新tick"""
        with self.lock:
            if symbol not in self.buffers:
                return None
            return self.buffers[symbol][-1] if self.buffers[symbol] else None
    
    def clear(self, symbol: str = None):
        """清空缓冲区"""
        with self.lock:
            if symbol:
                self.buffers.pop(symbol, None)
            else:
                self.buffers.clear()


class TickMonitor:
    """Tick级别监控器"""
    
    def __init__(self):
        self.fetcher = SinaTickFetcher()
        self.buffer = TickBuffer()
        self.running = False
        self.thread: Optional[threading.Thread] = None
        self.symbols: List[str] = []
        self.callbacks: List[Callable] = []
        self.interval: float = 0.5  # 默认500ms
        self.stats = {
            'ticks_received': 0,
            'errors': 0,
            'last_update': None,
            'updates_per_second': 0
        }
        self._update_count = 0
        self._last_stat_time = time.time()
    
    def add_symbol(self, symbol: str):
        """添加监控股票"""
        if symbol not in self.symbols:
            self.symbols.append(symbol)
    
    def remove_symbol(self, symbol: str):
        """移除监控股票"""
        if symbol in self.symbols:
            self.symbols.remove(symbol)
    
    def set_symbols(self, symbols: List[str]):
        """设置监控股票列表"""
        self.symbols = list(symbols)
    
    def register_callback(self, callback: Callable):
        """注册回调函数"""
        self.callbacks.append(callback)
    
    def set_interval(self, interval: float):
        """设置轮询间隔（秒）"""
        self.interval = max(0.1, interval)
    
    def start(self):
        """启动监控"""
        if self.running:
            return
        
        self.running = True
        self.thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.thread.start()
        print(f"Tick监控已启动: {len(self.symbols)} 只股票, 间隔 {self.interval}s")
    
    def stop(self):
        """停止监控"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        print("Tick监控已停止")
    
    def _monitor_loop(self):
        """监控循环"""
        batch_size = 20  # 每批最多20只
        
        while self.running:
            try:
                start_time = time.time()
                
                # 分批获取
                for i in range(0, len(self.symbols), batch_size):
                    batch = self.symbols[i:i + batch_size]
                    
                    ticks = self.fetcher.fetch_batch(batch)
                    
                    for symbol, tick in ticks.items():
                        self.buffer.add(tick)
                        self.stats['ticks_received'] += 1
                        self._update_count += 1
                        
                        # 调用回调
                        for callback in self.callbacks:
                            try:
                                callback(tick)
                            except Exception as e:
                                pass
                
                self.stats['last_update'] = datetime.now().strftime('%H:%M:%S')
                
                # 计算每秒更新数
                now = time.time()
                if now - self._last_stat_time >= 1:
                    self.stats['updates_per_second'] = self._update_count
                    self._update_count = 0
                    self._last_stat_time = now
                
                # 休息
                elapsed = time.time() - start_time
                sleep_time = max(0, self.interval - elapsed)
                if sleep_time > 0:
                    time.sleep(sleep_time)
                
            except Exception as e:
                self.stats['errors'] += 1
                time.sleep(1)
    
    def get_tick(self, symbol: str) -> Optional[TickData]:
        """获取最新tick"""
        return self.buffer.get_latest(symbol)
    
    def get_ticks(self, symbol: str, n: int = 100) -> List[TickData]:
        """获取最近n条tick"""
        return self.buffer.get(symbol, n)
    
    def get_status(self) -> dict:
        """获取状态"""
        return {
            'running': self.running,
            'symbols': len(self.symbols),
            'ticks_received': self.stats['ticks_received'],
            'errors': self.stats['errors'],
            'last_update': self.stats['last_update'],
            'updates_per_second': self.stats['updates_per_second'],
            'interval': self.interval
        }


# 全局实例
_tick_monitor = None


def get_tick_monitor() -> TickMonitor:
    global _tick_monitor
    if _tick_monitor is None:
        _tick_monitor = TickMonitor()
    return _tick_monitor


if __name__ == "__main__":
    # 测试
    fetcher = SinaTickFetcher()
    
    print("获取平安银行tick数据...")
    tick = fetcher.fetch_tick('000001')
    if tick:
        print(f"  价格: {tick.price}")
        print(f"  涨跌: {tick.change_pct:.2f}%")
        print(f"  成交量: {tick.volume}")
        print(f"  买一: {tick.bid1_price} x {tick.bid1_volume}")
        print(f"  卖一: {tick.ask1_price} x {tick.ask1_volume}")
