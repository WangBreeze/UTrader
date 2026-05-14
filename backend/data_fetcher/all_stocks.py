"""全量A股股票列表 - 支持5000+只股票"""

import requests
import json
import os
import time
from typing import List, Dict, Optional
from pathlib import Path

# 缓存目录
CACHE_DIR = os.path.join(Path(__file__).parent.parent.parent, "data", "cache")
os.makedirs(CACHE_DIR, exist_ok=True)
CACHE_FILE = os.path.join(CACHE_DIR, "all_stocks.json")


def fetch_all_stocks_from_eastmoney() -> List[Dict]:
    """从东方财富获取全量A股列表"""
    stocks = []
    
    try:
        # 东方财富API - 使用不同的端点
        url = "https://push2.eastmoney.com/api/qt/clist/get"
        
        # 分页获取
        for page in range(1, 20):  # 最多20页
            params = {
                "pn": page,
                "pz": 500,
                "po": 1,
                "np": 1,
                "ut": "bd1d9ddb04089700cf9c27f6f7426281",
                "fltt": 2,
                "invt": 2,
                "fid": "f12",
                "fs": "m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23,m:0+t:81+s:2048",
                "fields": "f12,f14",
                "_": str(int(time.time() * 1000))
            }
            
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Referer': 'https://quote.eastmoney.com'
            }
            
            response = requests.get(url, params=params, headers=headers, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('data') and data['data'].get('diff'):
                    items = data['data']['diff']
                    if not items:
                        break
                    
                    for item in items:
                        code = str(item.get('f12', ''))
                        name = item.get('f14', '')
                        
                        if code and name:
                            # 判断市场
                            if code.startswith('6'):
                                market = '上海'
                            elif code.startswith('0') or code.startswith('3'):
                                market = '深圳'
                            elif code.startswith('8') or code.startswith('4'):
                                market = '北交所'
                            else:
                                market = '其他'
                            
                            stocks.append({
                                'code': code,
                                'name': name,
                                'market': market
                            })
                    
                    if len(items) < 500:
                        break
                else:
                    break
            else:
                break
            
            time.sleep(0.5)
    except Exception as e:
        print(f"从东方财富获取股票列表失败: {e}")
    
    return stocks


def fetch_all_stocks_local() -> List[Dict]:
    """从本地生成A股列表（基于规则）"""
    stocks = []
    
    # 上海主板
    for i in range(600000, 606000):
        code = str(i)
        stocks.append({'code': code, 'name': f'SH{code}', 'market': '上海'})
    
    # 科创板
    for i in range(688000, 689000):
        code = str(i)
        stocks.append({'code': code, 'name': f'SH{code}', 'market': '科创板'})
    
    # 深圳主板
    for i in range(0, 4000):
        code = str(i).zfill(6)
        stocks.append({'code': code, 'name': f'SZ{code}', 'market': '深圳'})
    
    # 中小板
    for i in range(2000, 3000):
        code = str(i).zfill(6)
        stocks.append({'code': code, 'name': f'SZ{code}', 'market': '中小板'})
    
    # 创业板
    for i in range(300000, 302000):
        code = str(i)
        stocks.append({'code': code, 'name': f'SZ{code}', 'market': '创业板'})
    
    return stocks


def get_all_stocks(use_cache: bool = True) -> List[Dict]:
    """获取全量A股列表
    
    Args:
        use_cache: 是否使用缓存
        
    Returns:
        股票列表 [{'code': '000001', 'name': '平安银行', 'market': '深圳'}, ...]
    """
    # 尝试使用缓存
    if use_cache and os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, 'r', encoding='utf-8') as f:
                cache_data = json.load(f)
                # 检查缓存是否过期（7天）
                if time.time() - cache_data.get('timestamp', 0) < 604800:
                    print(f"使用缓存: {cache_data['count']} 只股票")
                    return cache_data['stocks']
        except Exception as e:
            print(f"读取缓存失败: {e}")
    
    # 尝试从东方财富获取
    print("正在从东方财富获取全量A股列表...")
    stocks = fetch_all_stocks_from_eastmoney()
    
    if len(stocks) < 1000:
        # 使用本地生成
        print("API获取不足，使用本地生成...")
        stocks = fetch_all_stocks_local()
    
    if stocks:
        # 保存缓存
        try:
            cache_data = {
                'timestamp': time.time(),
                'count': len(stocks),
                'stocks': stocks
            }
            with open(CACHE_FILE, 'w', encoding='utf-8') as f:
                json.dump(cache_data, f, ensure_ascii=False, indent=2)
            print(f"已缓存 {len(stocks)} 只股票")
        except Exception as e:
            print(f"保存缓存失败: {e}")
    
    return stocks


def search_stock(keyword: str) -> List[Dict]:
    """搜索股票
    
    Args:
        keyword: 关键字（代码或名称）
        
    Returns:
        匹配的股票列表
    """
    all_stocks = get_all_stocks()
    keyword = keyword.lower()
    
    results = []
    for stock in all_stocks:
        if keyword in stock['code'] or keyword in stock['name'].lower():
            results.append(stock)
    
    return results[:50]  # 最多返回50个结果


def get_stock_count() -> int:
    """获取股票总数"""
    stocks = get_all_stocks()
    return len(stocks)


if __name__ == "__main__":
    print("正在获取全量A股列表...")
    stocks = get_all_stocks(use_cache=False)
    print(f"共获取 {len(stocks)} 只股票")
    
    # 按市场统计
    markets = {}
    for s in stocks:
        market = s.get('market', '未知')
        markets[market] = markets.get(market, 0) + 1
    
    print("\n按市场统计:")
    for market, count in sorted(markets.items()):
        print(f"  {market}: {count} 只")
    
    # 显示前10只
    print("\n前10只股票:")
    for s in stocks[:10]:
        print(f"  {s['code']} {s['name']} ({s.get('market', '')})")
