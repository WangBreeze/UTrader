"""A股数据获取与存储

使用 akshare 获取数据，DuckDB + Parquet 存储
"""

import pandas as pd
import duckdb
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, List, Dict
from loguru import logger


class StockDataFetcher:
    """A股数据获取器"""
    
    def __init__(self, data_dir: str = None):
        if data_dir is None:
            data_dir = str(Path(__file__).parent.parent.parent / "data")
        
        self.data_dir = Path(data_dir)
        self.parquet_dir = self.data_dir / "parquet"
        self.db_path = self.data_dir / "quant.db"
        
        # 创建目录
        self.parquet_dir.mkdir(parents=True, exist_ok=True)
        
        # 初始化DuckDB
        self.conn = duckdb.connect(str(self.db_path))
        self._init_tables()
    
    def _init_tables(self):
        """初始化数据库表"""
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS stock_info (
                code VARCHAR PRIMARY KEY,
                name VARCHAR,
                market VARCHAR,
                list_date VARCHAR,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS data_meta (
                symbol VARCHAR,
                frequency VARCHAR,
                start_date VARCHAR,
                end_date VARCHAR,
                record_count INTEGER,
                file_path VARCHAR,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (symbol, frequency)
            )
        """)
    
    def download_stock_data(
        self,
        symbol: str,
        start_date: str = "20200101",
        end_date: Optional[str] = None,
        frequency: str = "daily"
    ) -> Optional[pd.DataFrame]:
        """下载单只股票数据
        
        Args:
            symbol: 股票代码，如 "000001"
            start_date: 开始日期 YYYYMMDD
            end_date: 结束日期 YYYYMMDD，默认今天
            frequency: daily/weekly/monthly
            
        Returns:
            DataFrame with OHLCV data
        """
        try:
            import akshare as ak
            
            if end_date is None:
                end_date = datetime.now().strftime("%Y%m%d")
            
            logger.info(f"下载 {symbol} 数据: {start_date} - {end_date}")
            
            # 使用东方财富数据源
            df = ak.stock_zh_a_hist(
                symbol=symbol,
                period=frequency,
                start_date=start_date,
                end_date=end_date,
                adjust="qfq"  # 前复权
            )
            
            if df.empty:
                logger.warning(f"{symbol} 无数据")
                return None
            
            # 标准化列名
            df = df.rename(columns={
                "日期": "date",
                "开盘": "open",
                "收盘": "close",
                "最高": "high",
                "最低": "low",
                "成交量": "volume",
                "成交额": "amount",
                "振幅": "amplitude",
                "涨跌幅": "pct_change",
                "涨跌额": "change",
                "换手率": "turnover"
            })
            
            # 设置日期索引
            df["date"] = pd.to_datetime(df["date"])
            df = df.set_index("date")
            df = df.sort_index()
            
            # 保存到Parquet
            self._save_to_parquet(symbol, frequency, df)
            
            # 更新元数据
            self._update_meta(symbol, frequency, df)
            
            logger.info(f"{symbol} 下载完成: {len(df)} 条记录")
            return df
            
        except Exception as e:
            logger.error(f"下载 {symbol} 失败: {e}")
            return None
    
    def _save_to_parquet(self, symbol: str, frequency: str, df: pd.DataFrame):
        """保存DataFrame到Parquet文件"""
        # 按年份分区存储
        for year, year_df in df.groupby(df.index.year):
            file_path = self.parquet_dir / f"{symbol}_{frequency}_{year}.parquet"
            year_df.to_parquet(file_path, engine="pyarrow")
    
    def _update_meta(self, symbol: str, frequency: str, df: pd.DataFrame):
        """更新数据元信息"""
        file_path = str(self.parquet_dir / f"{symbol}_{frequency}_*.parquet")
        
        self.conn.execute("""
            INSERT OR REPLACE INTO data_meta (symbol, frequency, start_date, end_date, record_count, file_path, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, [
            symbol,
            frequency,
            df.index[0].strftime("%Y%m%d"),
            df.index[-1].strftime("%Y%m%d"),
            len(df),
            file_path
        ])
    
    def load_bars(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        frequency: str = "daily"
    ) -> Optional[pd.DataFrame]:
        """加载K线数据
        
        优先从Parquet加载，如果没有则在线下载
        """
        # 尝试从Parquet加载
        df = self._load_from_parquet(symbol, start_date, end_date, frequency)
        
        if df is not None and not df.empty:
            return df
        
        # 在线下载
        logger.info(f"本地无数据，在线下载 {symbol}")
        return self.download_stock_data(symbol, start_date, end_date, frequency)
    
    def _load_from_parquet(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        frequency: str
    ) -> Optional[pd.DataFrame]:
        """从Parquet文件加载数据"""
        try:
            start_year = int(start_date[:4])
            end_year = int(end_date[:4])
            
            dfs = []
            for year in range(start_year, end_year + 1):
                file_path = self.parquet_dir / f"{symbol}_{frequency}_{year}.parquet"
                if file_path.exists():
                    df = pd.read_parquet(file_path)
                    dfs.append(df)
            
            if not dfs:
                return None
            
            df = pd.concat(dfs)
            
            # 过滤日期范围
            start = pd.Timestamp(start_date)
            end = pd.Timestamp(end_date)
            df = df[(df.index >= start) & (df.index <= end)]
            
            return df.sort_index()
            
        except Exception as e:
            logger.error(f"加载Parquet失败: {e}")
            return None
    
    def batch_download(
        self,
        symbols: List[str],
        start_date: str = "20200101",
        end_date: Optional[str] = None,
        frequency: str = "daily"
    ) -> Dict:
        """批量下载股票数据"""
        success = []
        failed = []
        total_records = 0
        
        for symbol in symbols:
            try:
                df = self.download_stock_data(symbol, start_date, end_date, frequency)
                if df is not None:
                    success.append(symbol)
                    total_records += len(df)
                else:
                    failed.append(symbol)
            except Exception as e:
                logger.error(f"下载 {symbol} 失败: {e}")
                failed.append(symbol)
        
        return {
            "success": success,
            "failed": failed,
            "total_records": total_records
        }
    
    def get_status(self) -> Dict:
        """获取数据状态"""
        try:
            # 统计Parquet文件
            parquet_files = list(self.parquet_dir.glob("*.parquet"))
            total_size = sum(f.stat().st_size for f in parquet_files) / (1024 * 1024)
            
            # 从元数据获取信息
            meta = self.conn.execute("""
                SELECT 
                    COUNT(DISTINCT symbol) as total_symbols,
                    SUM(record_count) as total_records,
                    MAX(end_date) as latest_date
                FROM data_meta
            """).fetchone()
            
            return {
                "total_symbols": meta[0] or 0,
                "total_records": meta[1] or 0,
                "latest_date": meta[2],
                "storage_size_mb": round(total_size, 2)
            }
        except Exception:
            return {
                "total_symbols": 0,
                "total_records": 0,
                "latest_date": None,
                "storage_size_mb": 0
            }
    
    def close(self):
        """关闭连接"""
        self.conn.close()
