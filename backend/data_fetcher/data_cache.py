"""数据缓存系统 - 使用 DuckDB + Parquet 存储历史数据"""

import os
import pandas as pd
from datetime import datetime, timedelta
from typing import Optional
from pathlib import Path


class DataCache:
    """数据缓存管理器"""
    
    def __init__(self, cache_dir: str = None):
        self.cache_dir = cache_dir or os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data", "cache"
        )
        os.makedirs(self.cache_dir, exist_ok=True)
    
    def _get_cache_path(self, symbol: str, data_type: str = "daily") -> str:
        """获取缓存文件路径"""
        return os.path.join(self.cache_dir, f"{symbol}_{data_type}.parquet")
    
    def get(self, symbol: str, start_date: str = None, end_date: str = None, 
            data_type: str = "daily") -> Optional[pd.DataFrame]:
        """获取缓存数据"""
        cache_path = self._get_cache_path(symbol, data_type)
        
        if not os.path.exists(cache_path):
            return None
        
        try:
            df = pd.read_parquet(cache_path)
            
            # 过滤日期范围
            if start_date:
                start = pd.to_datetime(start_date)
                df = df[df.index >= start]
            if end_date:
                end = pd.to_datetime(end_date)
                df = df[df.index <= end]
            
            return df if not df.empty else None
        except Exception as e:
            print(f"读取缓存失败: {e}")
            return None
    
    def put(self, symbol: str, df: pd.DataFrame, data_type: str = "daily"):
        """保存数据到缓存"""
        if df.empty:
            return
        
        cache_path = self._get_cache_path(symbol, data_type)
        
        try:
            # 如果已有缓存，合并数据
            if os.path.exists(cache_path):
                existing = pd.read_parquet(cache_path)
                df = pd.concat([existing, df])
                df = df[~df.index.duplicated(keep='last')]
                df.sort_index(inplace=True)
            
            df.to_parquet(cache_path, engine='pyarrow')
            print(f"缓存已更新: {symbol} ({len(df)} 条)")
        except Exception as e:
            print(f"保存缓存失败: {e}")
    
    def get_cached_symbols(self) -> list:
        """获取已缓存的股票列表"""
        symbols = []
        for f in os.listdir(self.cache_dir):
            if f.endswith('_daily.parquet'):
                symbols.append(f.replace('_daily.parquet', ''))
        return symbols
    
    def get_cache_info(self) -> list:
        """获取缓存信息"""
        info = []
        for f in os.listdir(self.cache_dir):
            if f.endswith('.parquet'):
                filepath = os.path.join(self.cache_dir, f)
                try:
                    df = pd.read_parquet(filepath)
                    info.append({
                        'symbol': f.replace('_daily.parquet', ''),
                        'rows': len(df),
                        'start': str(df.index.min()),
                        'end': str(df.index.max()),
                        'size_mb': os.path.getsize(filepath) / 1024 / 1024
                    })
                except:
                    pass
        return info
    
    def clear(self, symbol: str = None):
        """清除缓存"""
        if symbol:
            cache_path = self._get_cache_path(symbol)
            if os.path.exists(cache_path):
                os.remove(cache_path)
        else:
            for f in os.listdir(self.cache_dir):
                if f.endswith('.parquet'):
                    os.remove(os.path.join(self.cache_dir, f))


# 全局实例
_cache = None


def get_cache() -> DataCache:
    global _cache
    if _cache is None:
        _cache = DataCache()
    return _cache


if __name__ == "__main__":
    cache = get_cache()
    print("=== 缓存信息 ===")
    for info in cache.get_cache_info():
        print(f"{info['symbol']}: {info['rows']}条 ({info['start']} ~ {info['end']})")
