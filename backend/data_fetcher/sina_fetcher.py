"""新浪财经数据获取器 - 作为 akshare 的备用方案"""

import requests
import pandas as pd
from datetime import datetime, timedelta
from typing import Optional


class SinaDataFetcher:
    """新浪财经数据获取器"""
    
    BASE_URL = "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
    REALTIME_URL = "https://hq.sinajs.cn/list="
    
    HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Referer': 'https://finance.sina.com.cn'
    }
    
    @staticmethod
    def get_market_prefix(symbol: str) -> str:
        """获取市场前缀"""
        if symbol.startswith(('6', '9')):
            return 'sh'
        else:
            return 'sz'
    
    @classmethod
    def fetch_daily(
        cls,
        symbol: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        days: int = 252
    ) -> pd.DataFrame:
        """获取日线数据
        
        Args:
            symbol: 股票代码，如 '000001'
            start_date: 开始日期，格式 'YYYY-MM-DD' 或 'YYYYMMDD'
            end_date: 结束日期
            days: 获取天数
            
        Returns:
            DataFrame with columns: date, open, high, low, close, volume
        """
        market = cls.get_market_prefix(symbol)
        full_symbol = f"{market}{symbol}"
        
        params = {
            'symbol': full_symbol,
            'scale': '240',  # 日线
            'ma': 'no',
            'datalen': str(days)
        }
        
        try:
            response = requests.get(
                cls.BASE_URL,
                params=params,
                headers=cls.HEADERS,
                timeout=15
            )
            response.raise_for_status()
            
            data = response.json()
            if not data:
                return pd.DataFrame()
            
            df = pd.DataFrame(data)
            df = df.rename(columns={
                'day': 'date',
            })
            
            # 类型转换
            for col in ['open', 'high', 'low', 'close']:
                df[col] = pd.to_numeric(df[col], errors='coerce')
            df['volume'] = pd.to_numeric(df['volume'], errors='coerce')
            
            df['date'] = pd.to_datetime(df['date'])
            df.set_index('date', inplace=True)
            
            # 过滤日期范围
            if start_date:
                start = pd.to_datetime(start_date)
                df = df[df.index >= start]
            if end_date:
                end = pd.to_datetime(end_date)
                df = df[df.index <= end]
            
            return df
            
        except Exception as e:
            print(f"新浪财经数据获取失败: {e}")
            return pd.DataFrame()
    
    @classmethod
    def get_stock_name(cls, symbol: str) -> str:
        """获取股票名称"""
        # 常见股票名称映射
        names = {
            '000001': '平安银行',
            '000002': '万科A',
            '000063': '中兴通讯',
            '000333': '美的集团',
            '000651': '格力电器',
            '000858': '五粮液',
            '002594': '比亚迪',
            '300750': '宁德时代',
            '600000': '浦发银行',
            '600009': '上海机场',
            '600016': '民生银行',
            '600030': '中信证券',
            '600036': '招商银行',
            '600050': '中国联通',
            '600276': '恒瑞医药',
            '600519': '贵州茅台',
            '600585': '海螺水泥',
            '601318': '中国平安',
            '601398': '工商银行',
            '601899': '紫金矿业',
        }
        return names.get(symbol, symbol)
    
    @classmethod
    def fetch_realtime(cls, symbol: str) -> dict:
        """获取实时行情
        
        Args:
            symbol: 股票代码，如 '000001'
            
        Returns:
            dict: 包含实时行情数据的字典
        """
        market = cls.get_market_prefix(symbol)
        full_symbol = f"{market}{symbol}"
        
        try:
            response = requests.get(
                f"{cls.REALTIME_URL}{full_symbol}",
                headers=cls.HEADERS,
                timeout=5
            )
            response.encoding = 'gbk'
            
            # 解析数据
            # 格式: var hq_str_sh600519="贵州茅台,1849.00,1847.00,..."
            data_str = response.text
            if '""' in data_str:
                return {}
            
            # 提取引号内的数据
            start = data_str.find('"') + 1
            end = data_str.rfind('"')
            if start <= 0 or end <= 0:
                return {}
            
            values = data_str[start:end].split(',')
            if len(values) < 32:
                return {}
            
            return {
                'name': values[0],
                'open': float(values[1]),
                'pre_close': float(values[2]),
                'price': float(values[3]),
                'high': float(values[4]),
                'low': float(values[5]),
                'volume': float(values[8]),
                'amount': float(values[9]),
                'date': values[30],
                'time': values[31],
                'change': float(values[3]) - float(values[2]),
                'change_pct': (float(values[3]) - float(values[2])) / float(values[2]) * 100 if float(values[2]) > 0 else 0
            }
        except Exception as e:
            print(f"实时行情获取失败: {e}")
            return {}
    
    @classmethod
    def fetch_realtime_batch(cls, symbols: list) -> dict:
        """批量获取实时行情
        
        Args:
            symbols: 股票代码列表
            
        Returns:
            dict: {symbol: {...}, ...}
        """
        if not symbols:
            return {}
        
        # 构建请求符号
        full_symbols = []
        for symbol in symbols:
            market = cls.get_market_prefix(symbol)
            full_symbols.append(f"{market}{symbol}")
        
        try:
            response = requests.get(
                f"{cls.REALTIME_URL}{','.join(full_symbols)}",
                headers=cls.HEADERS,
                timeout=10
            )
            response.encoding = 'gbk'
            
            result = {}
            lines = response.text.strip().split('\n')
            
            for i, line in enumerate(lines):
                if i < len(symbols):
                    symbol = symbols[i]
                    if '""' not in line:
                        start = line.find('"') + 1
                        end = line.rfind('"')
                        if start > 0 and end > 0:
                            values = line[start:end].split(',')
                            if len(values) >= 32:
                                result[symbol] = {
                                    'name': values[0],
                                    'open': float(values[1]),
                                    'pre_close': float(values[2]),
                                    'price': float(values[3]),
                                    'high': float(values[4]),
                                    'low': float(values[5]),
                                    'volume': float(values[8]),
                                    'amount': float(values[9]),
                                    'date': values[30],
                                    'time': values[31],
                                    'change': float(values[3]) - float(values[2]),
                                    'change_pct': (float(values[3]) - float(values[2])) / float(values[2]) * 100 if float(values[2]) > 0 else 0
                                }
            
            return result
        except Exception as e:
            print(f"批量实时行情获取失败: {e}")
            return {}


def fetch_stock_data(symbol: str, start_date: str = None, end_date: str = None) -> pd.DataFrame:
    """获取股票数据（优先 akshare，失败则用新浪财经）"""
    
    # 尝试 akshare
    try:
        import akshare as ak
        df = ak.stock_zh_a_hist(
            symbol=symbol,
            period="daily",
            start_date=start_date.replace("-", "") if start_date else "19700101",
            end_date=end_date.replace("-", "") if end_date else "20500101",
            adjust="qfq",
            timeout=15
        )
        if not df.empty:
            df = df.rename(columns={
                "日期": "date", "开盘": "open", "收盘": "close",
                "最高": "high", "最低": "low", "成交量": "volume"
            })
            df["date"] = pd.to_datetime(df["date"])
            df.set_index("date", inplace=True)
            return df
    except Exception as e:
        print(f"akshare 获取失败: {e}")
    
    # 备用：新浪财经
    print(f"使用新浪财经备用数据源")
    return SinaDataFetcher.fetch_daily(symbol, start_date, end_date)


if __name__ == "__main__":
    # 测试
    df = fetch_stock_data("000001", "2026-01-01", "2026-05-01")
    print(f"获取 {len(df)} 条数据")
    print(df.tail())
