"""统一数据获取器

按优先级尝试多个数据源：
1. EMQuant（如果安装且有账号）
2. akshare
3. 新浪财经
4. 样本数据
"""

import pandas as pd
from typing import Optional, Dict, Any
from loguru import logger
from .data_cache import get_cache


class UnifiedDataFetcher:
    """统一数据获取器"""
    
    def __init__(self):
        self.emquant = None
        self._init_emquant()
    
    def _init_emquant(self):
        """尝试初始化 EMQuant"""
        try:
            from .emquant_fetcher import EMQuantFetcher
            self.emquant = EMQuantFetcher()
            if self.emquant.connect():
                logger.info("EMQuant API 可用")
            else:
                self.emquant = None
        except Exception:
            self.emquant = None
    
    def fetch_daily(
        self,
        symbol: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        days: int = 252,
        use_cache: bool = True
    ) -> pd.DataFrame:
        """获取日线数据
        
        优先级：缓存 -> EMQuant -> 新浪财经 -> akshare -> 样本数据
        """
        source = "无"
        df = pd.DataFrame()
        
        # 0. 检查缓存
        if use_cache:
            cache = get_cache()
            cached = cache.get(symbol, start_date, end_date)
            if cached is not None and len(cached) > 0:
                logger.info(f"使用缓存数据: {symbol} ({len(cached)} 条)")
                return cached
        
        # 1. 尝试 EMQuant
        if self.emquant:
            try:
                df = self.emquant.get_history_kline(
                    symbol=symbol,
                    start_date=start_date or "2020-01-01",
                    end_date=end_date or "2025-12-31"
                )
                if not df.empty:
                    source = "EMQuant"
                    logger.info(f"使用 EMQuant 获取 {symbol} 数据")
                    return df
            except Exception as e:
                logger.debug(f"EMQuant 获取失败: {e}")
        
        # 2. 尝试新浪财经（速度快）
        try:
            from .sina_fetcher import SinaDataFetcher
            df = SinaDataFetcher.fetch_daily(symbol, start_date, end_date, days)
            if not df.empty and len(df) > 10:
                source = "新浪财经"
                logger.info(f"使用新浪财经获取 {symbol} 数据: {len(df)} 条")
                if use_cache:
                    get_cache().put(symbol, df)
                return df
        except Exception as e:
            logger.debug(f"新浪财经获取失败: {e}")
        
        # 3. 尝试 akshare（数据全面）
        try:
            import akshare as ak
            df = ak.stock_zh_a_hist(
                symbol=symbol,
                period="daily",
                start_date=start_date.replace("-", "") if start_date else "19700101",
                end_date=end_date.replace("-", "") if end_date else "20500101",
                adjust="qfq",
                timeout=30
            )
            if not df.empty:
                df = df.rename(columns={
                    "日期": "date", "开盘": "open", "收盘": "close",
                    "最高": "high", "最低": "low", "成交量": "volume"
                })
                df["date"] = pd.to_datetime(df["date"])
                df.set_index("date", inplace=True)
                source = "akshare"
                logger.info(f"使用 akshare 获取 {symbol} 数据: {len(df)} 条")
                if use_cache:
                    get_cache().put(symbol, df)
                return df
        except Exception as e:
            logger.debug(f"akshare 获取失败: {e}")
        
        # 4. 使用样本数据
        logger.warning(f"所有数据源失败，使用样本数据: {symbol}")
        return self._generate_sample_data(symbol, days)
    
    def fetch_tick(
        self,
        symbol: str,
        start_time: str,
        end_time: str
    ) -> pd.DataFrame:
        """获取 tick 数据（仅 EMQuant 支持）"""
        if self.emquant:
            try:
                return self.emquant.get_history_tick(
                    symbol=symbol,
                    start_time=start_time,
                    end_time=end_time
                )
            except Exception as e:
                logger.error(f"获取 tick 数据失败: {e}")
        
        logger.warning("tick 数据需要 EMQuant API 支持")
        return pd.DataFrame()
    
    def get_realtime(self, symbol: str) -> Dict[str, Any]:
        """获取实时行情"""
        # 1. 尝试 EMQuant
        if self.emquant:
            try:
                data = self.emquant.get_realtime_snapshot(symbol)
                if data:
                    return {"source": "EMQuant", "data": data}
            except Exception:
                pass
        
        # 2. 尝试 akshare 实时行情
        try:
            import akshare as ak
            df = ak.stock_zh_a_spot_em()
            row = df[df['代码'] == symbol]
            if not row.empty:
                return {
                    "source": "akshare",
                    "data": {
                        "last": float(row.iloc[0]['最新价']),
                        "change": float(row.iloc[0]['涨跌额']),
                        "change_pct": float(row.iloc[0]['涨跌幅']),
                        "volume": float(row.iloc[0]['成交量']),
                        "amount": float(row.iloc[0]['成交额'])
                    }
                }
        except Exception:
            pass
        
        return {"source": "无", "data": {}}
    
    def _generate_sample_data(self, symbol: str, n: int = 252) -> pd.DataFrame:
        """生成样本数据"""
        import numpy as np
        
        stock_data = {
            '000001': {'name': '平安银行', 'base': 12.5, 'vol': 0.018},
            '600519': {'name': '贵州茅台', 'base': 1750.0, 'vol': 0.012},
            '000858': {'name': '五粮液', 'base': 160.0, 'vol': 0.020},
        }
        
        info = stock_data.get(symbol, {'base': 100.0, 'vol': 0.015})
        np.random.seed(hash(symbol) % 10000)
        
        dates = pd.date_range(end=pd.Timestamp.now(), periods=n, freq='B')
        
        closes = [info['base']]
        for i in range(1, n):
            trend = np.random.choice([-0.0002, 0, 0.0003], p=[0.3, 0.3, 0.4])
            noise = np.random.normal(0, info['vol'])
            closes.append(closes[-1] * (1 + trend + noise))
        
        closes = np.array(closes)
        highs = closes * (1 + np.abs(np.random.normal(0, 0.006, n)))
        lows = closes * (1 - np.abs(np.random.normal(0, 0.006, n)))
        opens = np.roll(closes, 1)
        opens[0] = closes[0]
        volumes = np.random.uniform(100000, 1500000, n)
        
        df = pd.DataFrame({
            'open': opens,
            'high': highs,
            'low': lows,
            'close': closes,
            'volume': volumes
        }, index=dates)
        
        df.index.name = 'date'
        return df
    
    def __del__(self):
        if self.emquant:
            self.emquant.disconnect()


# 全局实例
_fetcher = None


def get_fetcher() -> UnifiedDataFetcher:
    """获取全局 fetcher 实例"""
    global _fetcher
    if _fetcher is None:
        _fetcher = UnifiedDataFetcher()
    return _fetcher


def fetch_stock_data(
    symbol: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
) -> pd.DataFrame:
    """便捷函数：获取股票数据"""
    return get_fetcher().fetch_daily(symbol, start_date, end_date)


if __name__ == "__main__":
    # 测试
    fetcher = UnifiedDataFetcher()
    
    # 获取日线
    df = fetcher.fetch_daily("000001", "2026-01-01", "2026-05-01")
    print(f"获取 {len(df)} 条数据")
    print(df.tail())
    
    # 获取实时行情
    realtime = fetcher.get_realtime("000001")
    print(f"\n实时行情: {realtime}")
