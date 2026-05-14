"""EMQuant 数据获取器

东方财富量化终端 API，支持：
- 历史 tick 数据
- 实时 tick 推送
- 高频 K 线数据

注意：需要 EMQuantAPI 账号和 pip install EmQuantAPI
"""

import pandas as pd
from datetime import datetime, timedelta
from typing import Optional, Callable, Dict, List
from loguru import logger


class EMQuantFetcher:
    """EMQuant 数据获取器"""
    
    def __init__(self):
        self.c = None
        self.is_connected = False
        self.subscriptions: Dict[str, List[Callable]] = {}
    
    def connect(self) -> bool:
        """连接 EMQuant API"""
        try:
            from EmQuantAPI import c
            self.c = c
            result = c.start()
            if result.ErrorCode == 0:
                self.is_connected = True
                logger.info("EMQuant API 连接成功")
                return True
            else:
                logger.error(f"EMQuant API 连接失败: {result.ErrorMsg}")
                return False
        except ImportError:
            logger.warning("EmQuantAPI 未安装，请运行: pip install EmQuantAPI")
            return False
        except Exception as e:
            logger.error(f"EMQuant API 连接异常: {e}")
            return False
    
    def disconnect(self):
        """断开连接"""
        if self.c and self.is_connected:
            self.c.stop()
            self.is_connected = False
            logger.info("EMQuant API 已断开")
    
    @staticmethod
    def to_emquant_symbol(symbol: str) -> str:
        """转换股票代码格式
        
        '000001' -> 'SZSE.000001'
        '600519' -> 'SHSE.600519'
        """
        if symbol.startswith(('6', '9')):
            return f"SHSE.{symbol}"
        else:
            return f"SZSE.{symbol}"
    
    @staticmethod
    def from_emquant_symbol(emquant_symbol: str) -> str:
        """从 EMQuant 格式转换回来"""
        return emquant_symbol.split('.')[-1]
    
    def get_history_kline(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        frequency: str = "1d",
        adjust: int = 1
    ) -> pd.DataFrame:
        """获取历史 K 线数据
        
        Args:
            symbol: 股票代码，如 '000001'
            start_date: 开始日期，格式 'YYYY-MM-DD'
            end_date: 结束日期
            frequency: 频率，'1d', '60s', '1m', '5m' 等
            adjust: 复权类型，0不复权，1前复权，2后复权
            
        Returns:
            DataFrame with columns: date, open, high, low, close, volume
        """
        if not self.is_connected:
            logger.error("未连接 EMQuant API")
            return pd.DataFrame()
        
        emquant_symbol = self.to_emquant_symbol(symbol)
        
        try:
            data = self.c.history(
                symbol=emquant_symbol,
                frequency=frequency,
                start_time=start_date,
                end_time=end_date,
                fields="open,high,low,close,volume,amount",
                adjust=adjust,
                df=True
            )
            
            if data is None or data.empty:
                return pd.DataFrame()
            
            # 整理列名
            data = data.rename(columns={
                'Eob': 'date',
                'Open': 'open',
                'High': 'high',
                'Low': 'low',
                'Close': 'close',
                'Volume': 'volume',
                'Amount': 'amount'
            })
            
            if 'date' in data.columns:
                data['date'] = pd.to_datetime(data['date'])
                data.set_index('date', inplace=True)
            
            return data
            
        except Exception as e:
            logger.error(f"获取 K 线失败: {e}")
            return pd.DataFrame()
    
    def get_history_tick(
        self,
        symbol: str,
        start_time: str,
        end_time: str,
        fields: str = "last,vol,amt,bid1,ask1"
    ) -> pd.DataFrame:
        """获取历史 tick 数据
        
        Args:
            symbol: 股票代码
            start_time: 开始时间，格式 'YYYY-MM-DD HH:MM:SS'
            end_time: 结束时间
            fields: 返回字段
            
        Returns:
            DataFrame with tick data
        """
        if not self.is_connected:
            logger.error("未连接 EMQuant API")
            return pd.DataFrame()
        
        emquant_symbol = self.to_emquant_symbol(symbol)
        
        try:
            data = self.c.history(
                symbol=emquant_symbol,
                frequency="tick",
                start_time=start_time,
                end_time=end_time,
                fields=fields,
                df=True
            )
            
            return data if data is not None else pd.DataFrame()
            
        except Exception as e:
            logger.error(f"获取 tick 数据失败: {e}")
            return pd.DataFrame()
    
    def get_latest_n(
        self,
        symbol: str,
        frequency: str = "1d",
        count: int = 100,
        fields: str = "open,high,low,close,volume"
    ) -> pd.DataFrame:
        """获取最新 N 条数据
        
        Args:
            symbol: 股票代码
            frequency: 频率
            count: 数量
            fields: 字段
            
        Returns:
            DataFrame
        """
        if not self.is_connected:
            logger.error("未连接 EMQuant API")
            return pd.DataFrame()
        
        emquant_symbol = self.to_emquant_symbol(symbol)
        
        try:
            data = self.c.history_n(
                symbol=emquant_symbol,
                frequency=frequency,
                count=count,
                fields=fields,
                df=True
            )
            
            return data if data is not None else pd.DataFrame()
            
        except Exception as e:
            logger.error(f"获取数据失败: {e}")
            return pd.DataFrame()
    
    def get_realtime_snapshot(
        self,
        symbol: str,
        fields: str = "last,open,high,low,vol,amt"
    ) -> Dict:
        """获取实时行情快照
        
        Args:
            symbol: 股票代码
            fields: 字段
            
        Returns:
            Dict with realtime data
        """
        if not self.is_connected:
            logger.error("未连接 EMQuant API")
            return {}
        
        emquant_symbol = self.to_emquant_symbol(symbol)
        
        try:
            data = self.c.current(
                symbol=emquant_symbol,
                fields=fields
            )
            
            if data and len(data) > 0:
                return data[0] if isinstance(data, list) else data
            return {}
            
        except Exception as e:
            logger.error(f"获取实时行情失败: {e}")
            return {}
    
    def subscribe_tick(
        self,
        symbol: str,
        callback: Callable,
        fields: str = "last,vol,amt,bid1,ask1"
    ) -> bool:
        """订阅 tick 数据
        
        Args:
            symbol: 股票代码
            callback: 回调函数，签名 callback(tick_data)
            fields: 字段
            
        Returns:
            bool: 是否成功
        """
        if not self.is_connected:
            logger.error("未连接 EMQuant API")
            return False
        
        emquant_symbol = self.to_emquant_symbol(symbol)
        
        def on_tick(context, tick):
            callback(tick)
        
        try:
            result = self.c.subscribe(
                symbol=emquant_symbol,
                frequency="tick",
                count=1,
                fields=fields,
                on_tick=on_tick
            )
            
            if emquant_symbol not in self.subscriptions:
                self.subscriptions[emquant_symbol] = []
            self.subscriptions[emquant_symbol].append(callback)
            
            logger.info(f"订阅 tick 成功: {symbol}")
            return True
            
        except Exception as e:
            logger.error(f"订阅 tick 失败: {e}")
            return False
    
    def unsubscribe(self, symbol: str):
        """取消订阅"""
        if not self.is_connected:
            return
        
        emquant_symbol = self.to_emquant_symbol(symbol)
        
        try:
            self.c.unsubscribe(emquant_symbol)
            if emquant_symbol in self.subscriptions:
                del self.subscriptions[emquant_symbol]
            logger.info(f"取消订阅: {symbol}")
        except Exception as e:
            logger.error(f"取消订阅失败: {e}")
    
    def __enter__(self):
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()


# 便捷函数
def create_emquant_fetcher() -> Optional[EMQuantFetcher]:
    """创建 EMQuant 获取器（如果可用）"""
    fetcher = EMQuantFetcher()
    if fetcher.connect():
        return fetcher
    return None


if __name__ == "__main__":
    # 测试
    with EMQuantFetcher() as fetcher:
        # 获取日线数据
        df = fetcher.get_history_kline(
            symbol="600519",
            start_date="2024-01-01",
            end_date="2024-12-31"
        )
        print(f"获取 {len(df)} 条日线数据")
        print(df.head())
        
        # 获取最新 tick
        tick_df = fetcher.get_latest_n(
            symbol="600519",
            frequency="tick",
            count=10
        )
        print(f"\n获取 {len(tick_df)} 条 tick 数据")
        print(tick_df.head())
