"""A股量化交易系统 - Dash 可视化前端

功能：
- K线图 + 均线叠加 + 买卖信号
- 净值曲线
- 回撤曲线
- 绩效指标卡片
- 交易记录表格
- 策略参数交互
"""

import sys
from pathlib import Path

# 添加路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "cpp_core" / "build"))
sys.path.insert(0, str(project_root / "backend"))

from data_fetcher.stock_list import get_stock_options, get_sector_options, search_stocks, get_stock_info
from app.services.custom_strategies import get_strategy_manager
from app.services.stock_monitor import get_monitor
from data_fetcher.tick_fetcher import get_tick_monitor
from app.services.auth import get_auth_manager

# 股票列表
from data_fetcher.stock_list import STOCK_LIST
from data_fetcher.all_stocks import get_all_stocks, search_stock

# 拼音搜索支持
try:
    from pypinyin import lazy_pinyin
    HAS_PINYIN = True
except ImportError:
    HAS_PINYIN = False
    print("pypinyin未安装，拼音搜索不可用")

# 获取全量A股列表
try:
    ALL_STOCKS_DATA = get_all_stocks(use_cache=True)
    # 合并 STOCK_LIST 的真实名称
    ALL_STOCKS = []
    
    # 先添加 STOCK_LIST 中的股票（有真实名称）
    added_codes = set()
    for code, info in STOCK_LIST.items():
        name = info['name']
        sector = info.get('sector', '')
        ALL_STOCKS.append((code, f"{name} ({sector})"))
        added_codes.add(code)
    
    # 再添加其他股票
    for s in ALL_STOCKS_DATA:
        code = s['code']
        if code not in added_codes:
            ALL_STOCKS.append((code, f"{s['name']} ({s.get('market', '')})"))
    
    print(f"已加载 {len(ALL_STOCKS)} 只A股（其中 {len(STOCK_LIST)} 只有真实名称）")
except Exception as e:
    print(f"获取全量股票失败: {e}")
    ALL_STOCKS = [(code, info['name']) for code, info in STOCK_LIST.items()]


def match_stock(keyword: str, code: str, name: str) -> bool:
    """匹配股票（支持中文、拼音、代码）"""
    keyword = keyword.lower()
    
    # 代码匹配
    if keyword in code.lower():
        return True
    
    # 中文名称匹配
    # 提取纯名称（去掉市场信息）
    pure_name = name.split('(')[0].strip() if '(' in name else name
    if keyword in pure_name.lower():
        return True
    
    # 拼音匹配
    if HAS_PINYIN:
        try:
            pinyin = ''.join(lazy_pinyin(pure_name))
            if keyword in pinyin.lower():
                return True
            # 拼音首字母匹配
            pinyin_initials = ''.join([p[0] for p in lazy_pinyin(pure_name) if p])
            if keyword in pinyin_initials.lower():
                return True
        except:
            pass
    
    return False

import dash
from dash import dcc, html, Input, Output, State, callback_context, dash_table, no_update
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import json

# 导入量化核心
try:
    import quant_core
    HAS_QUANT_CORE = True
except ImportError:
    HAS_QUANT_CORE = False
    print("警告: C++ 核心模块未编译，将使用模拟数据")

# 创建 Dash 应用
app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.DARKLY],
    suppress_callback_exceptions=True,
    title="A股量化交易系统",
    assets_folder="assets"
)

# ============ 样式定义 ============

CARD_STYLE = {
    "backgroundColor": "#1a1a2e",
    "border": "1px solid #16213e",
    "borderRadius": "8px"
}

HEADER_STYLE = {
    "backgroundColor": "#0f3460",
    "borderRadius": "8px 8px 0 0"
}

# ============ 辅助函数 ============

# 模拟股票数据
STOCK_DATA = {
    '000001': {'name': '平安银行', 'base_price': 12.5, 'volatility': 0.018},
    '600519': {'name': '贵州茅台', 'base_price': 1750.0, 'volatility': 0.012},
    '000858': {'name': '五粮液', 'base_price': 160.0, 'volatility': 0.020},
    '601318': {'name': '中国平安', 'base_price': 48.0, 'volatility': 0.015},
    '000333': {'name': '美的集团', 'base_price': 62.0, 'volatility': 0.016},
}

def generate_sample_data(symbol='000001', n=252, seed=42):
    """生成样本价格数据（基于股票代码）"""
    # 使用股票代码作为种子的一部分，使不同股票有不同的数据
    stock_info = STOCK_DATA.get(symbol, {'name': '未知', 'base_price': 100.0, 'volatility': 0.015})
    np.random.seed(seed + hash(symbol) % 1000)
    
    dates = pd.date_range(end=datetime.now(), periods=n, freq='B')
    
    # 模拟价格：随机游走 + 趋势
    base_price = stock_info['base_price']
    volatility = stock_info['volatility']
    
    closes = [base_price]
    for i in range(1, n):
        trend = np.random.choice([-0.0002, 0, 0.0003], p=[0.3, 0.3, 0.4])
        noise = np.random.normal(0, volatility)
        closes.append(closes[-1] * (1 + trend + noise))
    
    closes = np.array(closes)
    n_actual = len(closes)
    highs = closes * (1 + np.abs(np.random.normal(0, 0.006, n_actual)))
    lows = closes * (1 - np.abs(np.random.normal(0, 0.006, n_actual)))
    opens = np.roll(closes, 1)
    opens[0] = closes[0]
    volumes = np.random.uniform(100000, 1500000, n_actual)
    
    # 日期长度可能与 closes 不同，取最小值
    min_len = min(len(dates), n_actual)
    dates = dates[:min_len]
    opens = opens[:min_len]
    highs = highs[:min_len]
    lows = lows[:min_len]
    closes = closes[:min_len]
    volumes = volumes[:min_len]
    
    df = pd.DataFrame({
        'date': dates,
        'open': opens,
        'high': highs,
        'low': lows,
        'close': closes,
        'volume': volumes
    })
    df.set_index('date', inplace=True)
    
    return df


def run_backtest(df, strategy_name, params):
    """运行回测"""
    if not HAS_QUANT_CORE:
        return generate_mock_result(df)
    
    # 准备数据
    data = quant_core.DataBundle()
    data.timestamps = [int(d.timestamp()) for d in df.index]
    data.opens = df['open'].tolist()
    data.highs = df['high'].tolist()
    data.lows = df['low'].tolist()
    data.closes = df['close'].tolist()
    data.volumes = df['volume'].tolist()
    data.amounts = (df['close'] * df['volume']).tolist()
    
    # 创建引擎
    config = quant_core.BacktestConfig()
    config.initial_capital = params.get('initial_capital', 1000000)
    
    engine = quant_core.BacktestEngine(config)
    engine.load_data(data)
    
    # 根据策略添加指标
    if strategy_name == "双均线策略":
        fast = params.get('fast_period', 5)
        slow = params.get('slow_period', 20)
        engine.add_indicator("SMA", {"period": fast})
        engine.add_indicator("SMA", {"period": slow})
        
        def signal_fn(ctx):
            fast_ma = ctx.get_indicator(0)
            slow_ma = ctx.get_indicator(1)
            if fast_ma != fast_ma or slow_ma != slow_ma:
                return quant_core.Signal.HOLD
            if fast_ma > slow_ma and ctx.position == 0:
                return quant_core.Signal.BUY
            if fast_ma < slow_ma and ctx.position > 0:
                return quant_core.Signal.SELL
            return quant_core.Signal.HOLD
    
    elif strategy_name == "MACD策略":
        engine.add_indicator("MACD", {"fast": 12, "slow": 26, "signal": 9})
        
        def signal_fn(ctx):
            histogram = ctx.get_indicator(0, 2)
            if histogram != histogram:
                return quant_core.Signal.HOLD
            if histogram > 0 and ctx.position == 0:
                return quant_core.Signal.BUY
            if histogram < 0 and ctx.position > 0:
                return quant_core.Signal.SELL
            return quant_core.Signal.HOLD
    
    elif strategy_name == "RSI反转策略":
        rsi_period = params.get('rsi_period', 14)
        engine.add_indicator("RSI", {"period": rsi_period})
        
        def signal_fn(ctx):
            rsi = ctx.get_indicator(0)
            if rsi != rsi:
                return quant_core.Signal.HOLD
            if rsi < 30 and ctx.position == 0:
                return quant_core.Signal.BUY
            if rsi > 70 and ctx.position > 0:
                return quant_core.Signal.SELL
            return quant_core.Signal.HOLD
    
    else:
        def signal_fn(ctx):
            return quant_core.Signal.HOLD
    
    result = engine.run(signal_fn)
    
    return {
        'total_return': result.total_return,
        'annual_return': result.annual_return,
        'sharpe_ratio': result.sharpe_ratio,
        'max_drawdown': result.max_drawdown,
        'win_rate': result.win_rate,
        'profit_factor': result.profit_factor,
        'total_trades': result.total_trades,
        'equity_curve': result.equity_curve,
        'drawdown_curve': result.drawdown_curve,
        'trades': [{
            'timestamp': t.timestamp,
            'direction': t.direction,
            'price': t.price,
            'quantity': t.quantity,
            'pnl': t.pnl
        } for t in result.trades]
    }


def generate_mock_result(df):
    """生成模拟回测结果（用于未编译C++时）"""
    n = len(df)
    equity = [1000000]
    for i in range(1, n):
        equity.append(equity[-1] * (1 + np.random.normal(0.0003, 0.01)))
    
    equity = np.array(equity)
    peak = np.maximum.accumulate(equity)
    drawdown = (peak - equity) / peak
    
    trades = []
    for i in range(0, n, 50):
        if i + 10 < n:
            trades.append({
                'timestamp': int(df.index[i].timestamp()),
                'direction': 'BUY',
                'price': df['close'].iloc[i],
                'quantity': 1000,
                'pnl': 0
            })
            trades.append({
                'timestamp': int(df.index[i+10].timestamp()),
                'direction': 'SELL',
                'price': df['close'].iloc[i+10],
                'quantity': 1000,
                'pnl': (df['close'].iloc[i+10] - df['close'].iloc[i]) * 1000
            })
    
    return {
        'total_return': (equity[-1] / equity[0]) - 1,
        'annual_return': ((equity[-1] / equity[0]) ** (252/n)) - 1,
        'sharpe_ratio': 1.2,
        'max_drawdown': drawdown.max(),
        'win_rate': 0.6,
        'profit_factor': 1.5,
        'total_trades': len(trades) // 2,
        'equity_curve': equity.tolist(),
        'drawdown_curve': drawdown.tolist(),
        'trades': trades
    }


def calculate_indicators(df, strategy_name, params):
    """计算技术指标用于图表显示"""
    indicators = {}
    
    if strategy_name == "双均线策略":
        fast = params.get('fast_period', 5)
        slow = params.get('slow_period', 20)
        indicators[f'SMA{fast}'] = df['close'].rolling(fast).mean()
        indicators[f'SMA{slow}'] = df['close'].rolling(slow).mean()
    
    elif strategy_name == "MACD策略":
        exp1 = df['close'].ewm(span=12, adjust=False).mean()
        exp2 = df['close'].ewm(span=26, adjust=False).mean()
        indicators['MACD'] = exp1 - exp2
        indicators['Signal'] = indicators['MACD'].ewm(span=9, adjust=False).mean()
        indicators['Histogram'] = indicators['MACD'] - indicators['Signal']
    
    elif strategy_name == "RSI反转策略":
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        indicators['RSI'] = 100 - (100 / (1 + rs))
    
    return indicators


# ============ 布局 ============

# 共享股票选择器（导航栏内）
def create_navbar():
    return dbc.Navbar(
        dbc.Container([
            html.Div([
                html.I(className="fas fa-chart-line me-2"),
                dbc.NavbarBrand("A股量化交易系统", className="fw-bold")
            ], className="d-flex align-items-center"),
            
            # 共享股票选择器
            html.Div([
                dcc.Dropdown(
                    id="global-sector-filter",
                    options=[{"label": "全部板块", "value": "all"}] + get_sector_options(),
                    value="all",
                    style={"width": "140px", "display": "inline-block", "verticalAlign": "middle"},
                    className="me-2",
                    placeholder="板块"
                ),
                dcc.Dropdown(
                    id="global-symbol-input",
                    options=[{"label": f"{code} {name}", "value": code} for code, name in ALL_STOCKS[:500]],  # 显示前500，可搜索
                    value="000001",
                    style={"width": "350px", "display": "inline-block", "verticalAlign": "middle"},
                    placeholder="输入代码或名称搜索...",
                    searchable=True,
                    clearable=False
                ),
            ], className="d-flex align-items-center me-4"),
            
            # 导航链接
            dbc.Nav([
                dbc.NavItem(dbc.NavLink("回测分析", href="/", id="nav-backtest")),
                dbc.NavItem(dbc.NavLink("模拟交易", href="/paper", id="nav-paper")),
                dbc.NavItem(dbc.NavLink("实盘交易", href="/broker", id="nav-broker")),
                dbc.NavItem(dbc.NavLink("信号监控", href="/monitor", id="nav-monitor")),
                dbc.NavItem(dbc.NavLink("Tick行情", href="/tick", id="nav-tick")),
                dbc.NavItem(dbc.NavLink("实盘数据", href="/realtime", id="nav-realtime")),
                dbc.NavItem(dbc.NavLink("策略管理", href="/strategy", id="nav-strategy")),
                dbc.NavItem(dbc.NavLink("数据管理", href="/data", id="nav-data")),
            ], className="ms-auto"),
            
            # 用户信息和登出
            html.Div([
                html.Span(id="user-display", className="text-light me-3"),
                dbc.Button([html.I(className="fas fa-sign-out-alt me-1"), "登出"], 
                          href="/logout", size="sm", outline=True, color="light")
            ], className="d-flex align-items-center")
        ], fluid=True),
        color="dark",
        dark=True,
        className="mb-3"
    )

navbar = create_navbar()

# 标签样式
LABEL_STYLE = {"color": "#e0e0e0", "fontWeight": "bold", "marginBottom": "5px", "display": "block"}

# ============ Tick行情页面 ============
tick_page = dbc.Container([
    # Tick状态
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-bolt me-2"), "Tick级别实时行情"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            html.P("状态", className="text-muted mb-0"),
                            html.H5(id="tick-status", children="未启动"),
                        ], width=2),
                        dbc.Col([
                            html.P("监控股票", className="text-muted mb-0"),
                            html.H5(id="tick-symbols-count", children="0 只"),
                        ], width=2),
                        dbc.Col([
                            html.P("已接收Tick", className="text-muted mb-0"),
                            html.H5(id="tick-count", children="0"),
                        ], width=2),
                        dbc.Col([
                            html.P("更新频率", className="text-muted mb-0"),
                            html.H5(id="tick-frequency", children="0/秒"),
                        ], width=2),
                        dbc.Col([
                            html.P("操作", className="text-muted mb-0"),
                            dbc.ButtonGroup([
                                dbc.Button([html.I(className="fas fa-play me-1"), "启动"], 
                                          id="start-tick-btn", color="success", size="sm"),
                                dbc.Button([html.I(className="fas fa-stop me-1"), "停止"], 
                                          id="stop-tick-btn", color="danger", size="sm"),
                            ])
                        ], width=2),
                        dbc.Col([
                            html.P("刷新间隔", className="text-muted mb-0"),
                            dcc.Dropdown(
                                id="tick-interval-select",
                                options=[
                                    {"label": "100ms", "value": 100},
                                    {"label": "500ms", "value": 500},
                                    {"label": "1秒", "value": 1000},
                                    {"label": "2秒", "value": 2000},
                                ],
                                value=500,
                                className="mb-2"
                            ),
                        ], width=2),
                    ]),
                    dcc.Interval(id='tick-display-interval', interval=500, n_intervals=0)
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ], className="mb-3"),
    
    # 监控股票配置
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-cog me-2"), "监控股票配置"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            html.Label("监控股票", style=LABEL_STYLE),
                            dcc.Dropdown(
                                id="tick-stock-select",
                                options=[{"label": f"{code} {name}", "value": code} for code, name in ALL_STOCKS[:200]],
                                value=[],
                                multi=True,
                                placeholder="输入代码或名称搜索...",
                                searchable=True,
                                className="mb-2"
                            ),
                            dbc.Button([html.I(className="fas fa-plus me-1"), "添加当前股票"], 
                                      id="add-current-stock-btn", size="sm", color="info", className="me-2"),
                            dbc.Button([html.I(className="fas fa-trash me-1"), "清空"], 
                                      id="clear-tick-stocks-btn", size="sm", outline=True, color="danger"),
                        ], width=8),
                        dbc.Col([
                            html.Label("实时价格", style=LABEL_STYLE),
                            html.Div(id="tick-current-price", children=[
                                dbc.Alert("请选择股票", color="info")
                            ])
                        ], width=4),
                    ])
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ], className="mb-3"),
    
    # Tick数据展示
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-table me-2"), "Tick数据流"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    html.Div(id="tick-data-table", children=[
                        dbc.Alert("启动Tick监控后，数据将在此显示", color="info")
                    ])
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ])
], fluid=True)

# ============ 信号监控页面 ============
monitor_page = dbc.Container([
    # 监控状态
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-satellite-dish me-2"), "监控状态"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            html.P("监控状态", className="text-muted mb-0"),
                            html.H4(id="monitor-status", children="未启动"),
                        ], width=2),
                        dbc.Col([
                            html.P("监控股票", className="text-muted mb-0"),
                            html.H4(id="monitor-symbols-count", children="0 只"),
                        ], width=2),
                        dbc.Col([
                            html.P("线程数", className="text-muted mb-0"),
                            html.H4(id="monitor-threads", children="0"),
                        ], width=2),
                        dbc.Col([
                            html.P("今日信号", className="text-muted mb-0"),
                            html.H4(id="monitor-today-alerts", children="0 个"),
                        ], width=2),
                        dbc.Col([
                            html.P("系统负载", className="text-muted mb-0"),
                            html.H5(id="monitor-system-load", children="CPU: 0% | 内存: 0%"),
                        ], width=2),
                        dbc.Col([
                            html.P("操作", className="text-muted mb-0"),
                            dbc.ButtonGroup([
                                dbc.Button([html.I(className="fas fa-play me-1"), "启动"], 
                                          id="start-monitor-btn", color="success", size="sm"),
                                dbc.Button([html.I(className="fas fa-stop me-1"), "停止"], 
                                          id="stop-monitor-btn", color="danger", size="sm"),
                                dbc.Button([html.I(className="fas fa-sync me-1"), "刷新"], 
                                          id="refresh-monitor-btn", color="info", size="sm"),
                            ])
                        ], width=2),
                    ]),
                    dcc.Interval(id='monitor-interval', interval=10000, n_intervals=0)
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ], className="mb-3"),
    
    # 监控配置
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-cog me-2"), "监控配置"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            html.Label("监控股票", style=LABEL_STYLE),
                            dcc.Dropdown(
                                id="monitor-stock-select",
                                options=[{"label": f"{code} {name}", "value": code} for code, name in ALL_STOCKS[:200]],  # 默认显示前200
                                value=[],
                                multi=True,
                                placeholder="输入代码或名称搜索...",
                                searchable=True,
                                className="mb-2"
                            ),
                            dbc.Row([
                                dbc.Col([
                                    dbc.Button([html.I(className="fas fa-plus me-1"), "添加全部"], 
                                              id="add-all-stocks-btn", size="sm", outline=True, color="info", className="me-1"),
                                    dbc.Button([html.I(className="fas fa-search me-1"), "搜索"], 
                                              id="search-stock-btn", size="sm", outline=True, color="primary", className="me-1"),
                                    dbc.Input(id="stock-search-input", placeholder="搜索代码/名称", 
                                             style={"width": "150px", "display": "inline-block"}, size="sm", className="me-1"),
                                    dbc.Button([html.I(className="fas fa-trash me-1"), "清空"], 
                                              id="clear-stocks-btn", size="sm", outline=True, color="danger"),
                                ], width=12),
                            ]),
                            html.Div(id="monitor-stock-count", className="mt-1 text-muted small"),
                        ], width=6),
                        dbc.Col([
                            html.Label("监控策略", style=LABEL_STYLE),
                            dcc.Dropdown(
                                id="monitor-strategy-select",
                                options=[],
                                value=[],
                                multi=True,
                                placeholder="选择监控策略",
                                className="mb-2"
                            ),
                        ], width=6),
                    ], className="mb-3"),
                    
                    # 通知配置
                    html.Hr(),
                    html.H6("通知配置", className="mb-3"),
                    dbc.Row([
                        dbc.Col([
                            html.Label("企业微信 Webhook", style=LABEL_STYLE),
                            dbc.Input(id="webhook-url", placeholder="https://qyapi.weixin.qq.com/...", className="mb-2"),
                        ], width=6),
                        dbc.Col([
                            html.Label("飞书 Webhook", style=LABEL_STYLE),
                            dbc.Input(id="feishu-webhook", placeholder="https://open.feishu.cn/...", className="mb-2"),
                        ], width=6),
                    ]),
                    dbc.Row([
                        dbc.Col([
                            html.Label("Bark 推送 (iOS)", style=LABEL_STYLE),
                            dbc.Input(id="bark-url", placeholder="https://api.day.app/YOUR_KEY", className="mb-2"),
                        ], width=6),
                        dbc.Col([
                            html.Label("检查间隔（秒）", style=LABEL_STYLE),
                            dbc.Input(id="check-interval", value=60, type="number", min=10, max=3600, className="mb-2"),
                        ], width=6),
                    ]),
                    
                    # 性能配置
                    html.Hr(),
                    html.H6("性能配置", className="mb-3"),
                    dbc.Row([
                        dbc.Col([
                            html.Label("线程数 (0=自动检测)", style=LABEL_STYLE),
                            dbc.Input(id="max-workers", value=0, type="number", min=0, max=64, className="mb-2"),
                            html.Small("建议：8GB内存=8-16线程, 16GB=16-32线程", className="text-muted"),
                        ], width=6),
                        dbc.Col([
                            html.Label("每批处理数量", style=LABEL_STYLE),
                            dbc.Input(id="batch-size", value=10, type="number", min=1, max=100, className="mb-2"),
                            html.Small("每批同时检查的股票数量", className="text-muted"),
                        ], width=6),
                    ]),
                    dbc.Button([html.I(className="fas fa-save me-2"), "保存配置"], 
                              id="save-monitor-config-btn", color="primary", className="mt-2"),
                    html.Div(id="monitor-config-result", className="mt-2")
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ], className="mb-3"),
    
    # 信号记录
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-bell me-2"), "信号记录"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    html.Div(id="monitor-alerts-list", children=[
                        dbc.Alert("暂无信号", color="info")
                    ])
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ])
], fluid=True)

# ============ 模拟交易页面 ============
paper_trading_page = dbc.Container([
    # 账户概览
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-wallet me-2"), "账户概览"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            html.P("总资产", className="text-muted mb-0"),
                            html.H3(id="paper-total-assets", children="¥1,000,000.00"),
                        ], width=2),
                        dbc.Col([
                            html.P("可用资金", className="text-muted mb-0"),
                            html.H4(id="paper-cash", children="¥1,000,000.00"),
                        ], width=2),
                        dbc.Col([
                            html.P("持仓市值", className="text-muted mb-0"),
                            html.H4(id="paper-market-value", children="¥0.00"),
                        ], width=2),
                        dbc.Col([
                            html.P("总盈亏", className="text-muted mb-0"),
                            html.H4(id="paper-profit", children="¥0.00"),
                        ], width=2),
                        dbc.Col([
                            html.P("收益率", className="text-muted mb-0"),
                            html.H4(id="paper-profit-pct", children="0.00%"),
                        ], width=2),
                        dbc.Col([
                            html.P("操作", className="text-muted mb-0"),
                            dbc.Button([html.I(className="fas fa-redo me-1"), "刷新"], 
                                      id="refresh-paper-btn", size="sm", color="info"),
                        ], width=2),
                    ])
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ], className="mb-3"),
    
    # 交易下单
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-exchange-alt me-2"), "交易下单"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            html.Label("股票代码（从导航栏选择）", style=LABEL_STYLE),
                            html.H5(id="trade-symbol-display", children="000001", className="text-info mt-2"),
                        ], width=2),
                        dbc.Col([
                            html.Label("价格", style=LABEL_STYLE),
                            dbc.Input(id="trade-price", value="11.00", type="number", step=0.01, className="mb-2"),
                        ], width=2),
                        dbc.Col([
                            html.Label("数量（股）", style=LABEL_STYLE),
                            dbc.Input(id="trade-quantity", value="1000", type="number", step=100, className="mb-2"),
                        ], width=2),
                        dbc.Col([
                            html.Label("预估金额", style=LABEL_STYLE),
                            html.H5(id="trade-amount", children="¥11,000.00", className="text-warning"),
                        ], width=2),
                        dbc.Col([
                            html.Label("操作", style=LABEL_STYLE),
                            dbc.ButtonGroup([
                                dbc.Button([html.I(className="fas fa-arrow-up me-1"), "买入"], 
                                          id="buy-btn", color="danger"),
                                dbc.Button([html.I(className="fas fa-arrow-down me-1"), "卖出"], 
                                          id="sell-btn", color="success"),
                            ]),
                        ], width=4),
                    ]),
                    html.Div(id="trade-result", className="mt-2")
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ], className="mb-3"),
    
    # 持仓列表
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-briefcase me-2"), "当前持仓"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    html.Div(id="paper-positions", children=[
                        dbc.Alert("暂无持仓", color="info")
                    ])
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ], className="mb-3"),
    
    # 交易记录
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-history me-2"), "交易记录"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    html.Div(id="paper-trades", children=[
                        dbc.Alert("暂无交易记录", color="info")
                    ])
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ])
], fluid=True)

# ============ 实盘数据页面 ============
realtime_page = dbc.Container([
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-bolt me-2"), "实时行情"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            html.Label("当前股票（从导航栏选择）", style=LABEL_STYLE),
                            html.H4(id="realtime-current-stock", children="000001", className="text-info"),
                        ], width=4),
                        dbc.Col([
                            html.Label("操作", style=LABEL_STYLE),
                            dbc.Button([html.I(className="fas fa-sync me-2"), "刷新"], 
                                      id="refresh-realtime-btn", color="primary", className="me-2"),
                            dcc.Interval(id='realtime-interval', interval=5000, n_intervals=0)  # 5秒刷新
                        ], width=4),
                    ], className="mb-3"),
                    
                    # 实时行情显示
                    html.Div(id="realtime-display", children=[
                        dbc.Alert([html.I(className="fas fa-info-circle me-2"), "点击'刷新'或等待自动更新"], color="info")
                    ])
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ], className="mb-3"),
    
    # 多股对比
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-chart-bar me-2"), "多股实时对比"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            html.Label("对比股票（逗号分隔）", style=LABEL_STYLE),
                            dbc.Input(id="compare-symbols", value="000001,600519,000858", placeholder="000001,600519", className="mb-2"),
                        ], width=6),
                        dbc.Col([
                            html.Label("操作", style=LABEL_STYLE),
                            dbc.Button([html.I(className="fas fa-search me-2"), "对比"], 
                                      id="compare-btn", color="success"),
                        ], width=3),
                    ], className="mb-3"),
                    html.Div(id="compare-display")
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ])
], fluid=True)

# ============ 策略管理页面 ============
strategy_manage_page = dbc.Container([
    # 策略列表
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-cogs me-2"), "策略列表"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    dbc.Tabs([
                        dbc.Tab([
                            html.Div(id="builtin-strategies-list")
                        ], label="内置策略"),
                        dbc.Tab([
                            html.Div(id="custom-strategies-list", children=[
                                dbc.Alert("暂无自定义策略，请点击'新建策略'创建", color="info")
                            ])
                        ], label="自定义策略")
                    ])
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ], className="mb-3"),
    
    # 策略编辑器
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([
                    html.Div([
                        html.I(className="fas fa-code me-2"),
                        html.Span("策略编辑器"),
                        dbc.Button([html.I(className="fas fa-play me-1"), "测试"], 
                                  id="test-strategy-btn", size="sm", color="warning", className="ms-auto"),
                        dbc.Button([html.I(className="fas fa-save me-1"), "保存"], 
                                  id="save-strategy-btn", size="sm", color="success", className="ms-2")
                    ], className="d-flex align-items-center")
                ], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            html.Label("策略名称", style=LABEL_STYLE),
                            dbc.Input(id="strategy-name-input", value="我的策略", className="mb-2"),
                        ], width=3),
                        dbc.Col([
                            html.Label("策略类型", style=LABEL_STYLE),
                            dcc.Dropdown(id="strategy-type-input",
                                options=[
                                    {"label": "趋势跟踪", "value": "trend"},
                                    {"label": "均值回归", "value": "reversion"},
                                    {"label": "动量策略", "value": "momentum"},
                                    {"label": "综合策略", "value": "custom"}
                                ],
                                value="trend",
                                className="mb-2"
                            ),
                        ], width=3),
                        dbc.Col([
                            html.Label("策略描述", style=LABEL_STYLE),
                            dbc.Input(id="strategy-desc-input", placeholder="输入策略描述", className="mb-2"),
                        ], width=6),
                    ]),
                    html.Label("策略代码", style=LABEL_STYLE),
                    dcc.Textarea(id="strategy-code-input",
                        value="""def generate_signal(context):
    \"\"\"示例策略：双均线交叉\"\"\"
    import quant_core
    
    # 获取指标值
    fast_ma = context.get_indicator(0)  # 快线
    slow_ma = context.get_indicator(1)  # 慢线
    
    # 金叉买入
    if fast_ma > slow_ma:
        return quant_core.Signal.BUY
    # 死叉卖出
    elif fast_ma < slow_ma:
        return quant_core.Signal.SELL
    
    return quant_core.Signal.HOLD""",
                        style={"width": "100%", "height": "300px", "backgroundColor": "#1e1e1e", 
                               "color": "#d4d4d4", "border": "1px solid #4a4a6a", "borderRadius": "4px",
                               "padding": "15px", "fontFamily": "'Consolas', 'Monaco', monospace",
                               "fontSize": "14px", "lineHeight": "1.5"},
                        className="mb-2"
                    ),
                    html.Div(id="strategy-test-result", className="mt-2")
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ])
], fluid=True)

# ============ 实盘交易页面 ============
broker_page = dbc.Container([
    # 券商连接状态
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-link me-2"), "券商连接状态"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            html.P("连接状态", className="text-muted mb-0"),
                            html.H5(id="broker-status", children="未连接"),
                        ], width=2),
                        dbc.Col([
                            html.P("券商类型", className="text-muted mb-0"),
                            dcc.Dropdown(
                                id="broker-type-select",
                                options=[
                                    {"label": "模拟交易", "value": "sim"},
                                    {"label": "CTP期货", "value": "ctp"},
                                    {"label": "XTP证券", "value": "xtp"},
                                    {"label": "东方财富", "value": "em"},
                                ],
                                value="sim",
                                className="mb-2"
                            ),
                        ], width=2),
                        dbc.Col([
                            html.P("资金账号", className="text-muted mb-0"),
                            dbc.Input(id="broker-account", placeholder="请输入资金账号", className="mb-2"),
                        ], width=2),
                        dbc.Col([
                            html.P("密码", className="text-muted mb-0"),
                            dbc.Input(id="broker-password", type="password", placeholder="请输入密码", className="mb-2"),
                        ], width=2),
                        dbc.Col([
                            html.P("操作", className="text-muted mb-0"),
                            dbc.ButtonGroup([
                                dbc.Button([html.I(className="fas fa-plug me-1"), "连接"], 
                                          id="broker-connect-btn", color="success", size="sm"),
                                dbc.Button([html.I(className="fas fa-sign-in-alt me-1"), "登录"], 
                                          id="broker-login-btn", color="primary", size="sm"),
                                dbc.Button([html.I(className="fas fa-power-off me-1"), "断开"], 
                                          id="broker-disconnect-btn", color="danger", size="sm"),
                            ])
                        ], width=2),
                    ]),
                    html.Div(id="broker-login-result", className="mt-2")
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ], className="mb-3"),
    
    # 账户信息
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-wallet me-2"), "账户信息"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            html.P("总资产", className="text-muted mb-0"),
                            html.H4(id="account-balance", children="¥0.00", className="text-info"),
                        ], width=2),
                        dbc.Col([
                            html.P("可用资金", className="text-muted mb-0"),
                            html.H4(id="account-available", children="¥0.00", className="text-success"),
                        ], width=2),
                        dbc.Col([
                            html.P("持仓市值", className="text-muted mb-0"),
                            html.H4(id="account-market-value", children="¥0.00"),
                        ], width=2),
                        dbc.Col([
                            html.P("持仓盈亏", className="text-muted mb-0"),
                            html.H4(id="account-profit", children="¥0.00", className="text-warning"),
                        ], width=2),
                        dbc.Col([
                            html.P("冻结资金", className="text-muted mb-0"),
                            html.H4(id="account-frozen", children="¥0.00"),
                        ], width=2),
                        dbc.Col([
                            html.P("刷新", className="text-muted mb-0"),
                            dbc.Button([html.I(className="fas fa-sync me-1"), "刷新"], 
                                      id="refresh-account-btn", size="sm", color="info"),
                        ], width=2),
                    ])
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ], className="mb-3"),
    
    # 持仓和委托
    dbc.Row([
        # 持仓列表
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-briefcase me-2"), "持仓"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    html.Div(id="position-list", children=[
                        dbc.Alert("暂无持仓", color="info")
                    ])
                ])
            ], style=CARD_STYLE)
        ], width=6),
        
        # 委托列表
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-list me-2"), "当日委托"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    html.Div(id="order-list", children=[
                        dbc.Alert("暂无委托", color="info")
                    ])
                ])
            ], style=CARD_STYLE)
        ], width=6),
    ], className="mb-3"),
    
    # 快捷下单
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-exchange-alt me-2"), "快捷下单"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            html.Label("证券代码", style=LABEL_STYLE),
                            dbc.Input(id="order-code", placeholder="输入证券代码", className="mb-2"),
                        ], width=2),
                        dbc.Col([
                            html.Label("买卖方向", style=LABEL_STYLE),
                            dcc.Dropdown(
                                id="order-direction",
                                options=[
                                    {"label": "买入", "value": "buy"},
                                    {"label": "卖出", "value": "sell"},
                                ],
                                value="buy",
                                className="mb-2"
                            ),
                        ], width=1),
                        dbc.Col([
                            html.Label("开平标志", style=LABEL_STYLE),
                            dcc.Dropdown(
                                id="order-offset",
                                options=[
                                    {"label": "开仓", "value": "open"},
                                    {"label": "平仓", "value": "close"},
                                ],
                                value="open",
                                className="mb-2"
                            ),
                        ], width=1),
                        dbc.Col([
                            html.Label("价格", style=LABEL_STYLE),
                            dbc.Input(id="order-price", type="number", placeholder="委托价格", className="mb-2"),
                        ], width=2),
                        dbc.Col([
                            html.Label("数量", style=LABEL_STYLE),
                            dbc.Input(id="order-volume", type="number", placeholder="委托数量", className="mb-2"),
                        ], width=2),
                        dbc.Col([
                            html.Label("操作", style=LABEL_STYLE),
                            dbc.Button([html.I(className="fas fa-paper-plane me-1"), "下单"], 
                                      id="place-order-btn", color="primary", className="mb-2"),
                        ], width=2),
                    ]),
                    html.Div(id="order-result", className="mt-2")
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ]),
    
    # 定时刷新
    dcc.Interval(id='broker-account-interval', interval=5000, n_intervals=0)
], fluid=True)

# ============ 数据管理页面 ============
data_manage_page = dbc.Container([
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-database me-2"), "数据源状态"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            dbc.Card([
                                dbc.CardBody([
                                    html.H5([html.I(className="fas fa-check-circle text-success me-2"), "新浪财经"], className="card-title"),
                                    html.P("免费数据源，支持日K线", className="card-text text-muted"),
                                    dbc.Badge("可用", color="success")
                                ])
                            ], className="text-center")
                        ], width=3),
                        dbc.Col([
                            dbc.Card([
                                dbc.CardBody([
                                    html.H5([html.I(className="fas fa-times-circle text-danger me-2"), "EMQuant"], className="card-title"),
                                    html.P("付费数据源，支持Tick数据", className="card-text text-muted"),
                                    dbc.Badge("未配置", color="danger")
                                ])
                            ], className="text-center")
                        ], width=3),
                        dbc.Col([
                            dbc.Card([
                                dbc.CardBody([
                                    html.H5([html.I(className="fas fa-check-circle text-success me-2"), "akshare"], className="card-title"),
                                    html.P("免费数据源，数据全面", className="card-text text-muted"),
                                    dbc.Badge("可用", color="success")
                                ])
                            ], className="text-center")
                        ], width=3),
                        dbc.Col([
                            dbc.Card([
                                dbc.CardBody([
                                    html.H5([html.I(className="fas fa-hdd text-info me-2"), "本地缓存"], className="card-title"),
                                    html.P("DuckDB + Parquet", className="card-text text-muted"),
                                    dbc.Badge("可用", color="info")
                                ])
                            ], className="text-center")
                        ], width=3),
                    ])
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ], className="mb-3"),
    
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-download me-2"), "下载数据"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            html.Label("股票代码", style=LABEL_STYLE),
                            dbc.Input(id="download-symbol", value="000001", placeholder="输入股票代码", className="mb-2"),
                        ], width=3),
                        dbc.Col([
                            html.Label("开始日期", style=LABEL_STYLE),
                            dbc.Input(id="download-start", type="date", 
                                     value=(datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d"), className="mb-2"),
                        ], width=3),
                        dbc.Col([
                            html.Label("结束日期", style=LABEL_STYLE),
                            dbc.Input(id="download-end", type="date", 
                                     value=datetime.now().strftime("%Y-%m-%d"), className="mb-2"),
                        ], width=3),
                        dbc.Col([
                            html.Label("操作", style=LABEL_STYLE),
                            dbc.Button([html.I(className="fas fa-download me-2"), "下载"], 
                                      color="primary", className="w-100"),
                        ], width=3),
                    ]),
                    html.Div(id="download-status", className="mt-2")
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ], className="mb-3"),
    
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-table me-2"), "已下载数据"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    html.Div(id="data-list", children=[
                        dbc.Alert([
                            html.I(className="fas fa-info-circle me-2"),
                            "数据存储位置: /home/wanglc/workspace/trader/data/"
                        ], color="info")
                    ])
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ], className="mb-3"),
    
    # 自定义指标管理
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([html.I(className="fas fa-chart-bar me-2"), "自定义指标管理"], className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    dbc.Tabs([
                        dbc.Tab([
                            dbc.Table([
                                html.Thead(html.Tr([
                                    html.Th("指标名称"), html.Th("显示名称"), html.Th("类别"), html.Th("输出"), html.Th("操作")
                                ])),
                                html.Tbody([
                                    html.Tr([
                                        html.Td("SMA"), html.Td("简单移动平均"), 
                                        html.Td(dbc.Badge("趋势", color="primary")),
                                        html.Td("sma"),
                                        html.Td(dbc.Button("查看", size="sm", outline=True, color="info"))
                                    ]),
                                    html.Tr([
                                        html.Td("EMA"), html.Td("指数移动平均"), 
                                        html.Td(dbc.Badge("趋势", color="primary")),
                                        html.Td("ema"),
                                        html.Td(dbc.Button("查看", size="sm", outline=True, color="info"))
                                    ]),
                                    html.Tr([
                                        html.Td("MACD"), html.Td("指数平滑异同平均"), 
                                        html.Td(dbc.Badge("趋势", color="primary")),
                                        html.Td("macd, signal, histogram"),
                                        html.Td(dbc.Button("查看", size="sm", outline=True, color="info"))
                                    ]),
                                    html.Tr([
                                        html.Td("RSI"), html.Td("相对强弱指数"), 
                                        html.Td(dbc.Badge("振荡器", color="warning")),
                                        html.Td("rsi"),
                                        html.Td(dbc.Button("查看", size="sm", outline=True, color="info"))
                                    ]),
                                    html.Tr([
                                        html.Td("BBANDS"), html.Td("布林带"), 
                                        html.Td(dbc.Badge("波动率", color="danger")),
                                        html.Td("upper, middle, lower"),
                                        html.Td(dbc.Button("查看", size="sm", outline=True, color="info"))
                                    ]),
                                    html.Tr([
                                        html.Td("ATR"), html.Td("平均真实波幅"), 
                                        html.Td(dbc.Badge("波动率", color="danger")),
                                        html.Td("atr"),
                                        html.Td(dbc.Button("查看", size="sm", outline=True, color="info"))
                                    ]),
                                    html.Tr([
                                        html.Td("KDJ"), html.Td("随机指标"), 
                                        html.Td(dbc.Badge("振荡器", color="warning")),
                                        html.Td("k, d, j"),
                                        html.Td(dbc.Button("查看", size="sm", outline=True, color="info"))
                                    ]),
                                ])
                            ], bordered=True, hover=True, responsive=True, className="mb-0")
                        ], label="内置指标"),
                        dbc.Tab([
                            html.Div(id="custom-indicators-list", children=[
                                dbc.Alert([
                                    html.I(className="fas fa-plus-circle me-2"),
                                    "支持自定义 Python 指标，点击 '新建指标' 创建"
                                ], color="info")
                            ])
                        ], label="自定义指标"),
                        dbc.Tab([
                            dbc.Row([
                                dbc.Col([
                                    html.Label("指标名称", style=LABEL_STYLE),
                                    dbc.Input(id="new-indicator-name", placeholder="例如: MY_INDICATOR", className="mb-2"),
                                ], width=4),
                                dbc.Col([
                                    html.Label("显示名称", style=LABEL_STYLE),
                                    dbc.Input(id="new-indicator-display", placeholder="例如: 我的指标", className="mb-2"),
                                ], width=4),
                                dbc.Col([
                                    html.Label("指标类别", style=LABEL_STYLE),
                                    dcc.Dropdown(id="new-indicator-category",
                                        options=[
                                            {"label": "趋势", "value": "trend"},
                                            {"label": "振荡器", "value": "oscillator"},
                                            {"label": "波动率", "value": "volatility"},
                                            {"label": "成交量", "value": "volume"},
                                            {"label": "自定义", "value": "custom"}
                                        ],
                                        value="custom",
                                        className="mb-2"
                                    ),
                                ], width=4),
                            ]),
                            html.Label("指标代码", style=LABEL_STYLE),
                            dcc.Textarea(id="new-indicator-code",
                                value="""def compute(data, period=20):
    \"\"\"自定义指标计算函数\n    
    Args:
        data: dict, 包含 'open', 'high', 'low', 'close', 'volume' 数组
        period: int, 计算周期
    
    Returns:
        dict: 包含输出数组的字典
    \"\"\"
    import numpy as np
    
    close = data.get('close', np.array([]))
    
    if len(close) < period:
        return {"my_indicator": np.array([])}
    
    # 在此编写计算逻辑
    result = np.full(len(close), np.nan)
    for i in range(period - 1, len(close)):
        result[i] = np.mean(close[i-period+1:i+1])
    
    return {"my_indicator": result}""",
                                style={"width": "100%", "height": "250px", "backgroundColor": "#1e1e1e", 
                                       "color": "#d4d4d4", "border": "1px solid #4a4a6a", "borderRadius": "4px",
                                       "padding": "15px", "fontFamily": "'Consolas', 'Monaco', monospace",
                                       "fontSize": "14px", "lineHeight": "1.5"},
                                className="mb-2"
                            ),
                            dbc.Button([html.I(className="fas fa-save me-2"), "保存指标"], 
                                      id="save-indicator-btn", color="success"),
                            html.Div(id="indicator-save-result", className="mt-2")
                        ], label="新建指标")
                    ])
                ])
            ], style=CARD_STYLE)
        ], width=12)
    ])
], fluid=True)

# 股票选项
STOCK_OPTIONS = get_stock_options()
SECTOR_OPTIONS = get_sector_options()

# 侧边栏
sidebar = dbc.Card([
    dbc.CardHeader("回测配置", className="fw-bold", style=HEADER_STYLE),
    dbc.CardBody([
        # 当前股票显示（从全局选择器同步）
        html.Label("当前股票", style=LABEL_STYLE),
        html.Div([
            html.H5(id="current-stock-display", children="000001 平安银行", className="mb-1"),
            html.Div(id="stock-info", style={"fontSize": "12px"}),
        ], className="mb-3 p-2", style={"backgroundColor": "#2a2a4a", "borderRadius": "4px"}),
        html.Hr(style={"borderColor": "#4a4a6a"}),
        
        # 日期范围
        html.Label("回测区间", style=LABEL_STYLE),
        dbc.Row([
            dbc.Col([
                dbc.Input(
                    id="start-date",
                    type="date",
                    value=(datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d"),
                    className="mb-2"
                )
            ], width=6),
            dbc.Col([
                dbc.Input(
                    id="end-date",
                    type="date",
                    value=datetime.now().strftime("%Y-%m-%d"),
                    className="mb-2"
                )
            ], width=6),
        ], className="mb-3"),
        
        # 策略选择
        html.Label("交易策略", style=LABEL_STYLE),
        dcc.Dropdown(
            id="strategy-dropdown",
            options=[],  # 动态加载
            value=None,
            className="mb-3",
            placeholder="选择策略"
        ),
        
        # 策略参数
        html.Div(id="strategy-params", className="mb-3"),
        
        # 资金设置
        html.Label("初始资金", style=LABEL_STYLE),
        dbc.Input(id="initial-capital", value="1000000", type="number", className="mb-3"),
        
        # 运行按钮
        dbc.Button(
            [html.I(className="fas fa-play me-2"), "运行回测"],
            id="run-backtest-btn",
            color="primary",
            className="w-100 fw-bold",
            size="lg"
        ),
        
        # 加载状态
        html.Div(id="loading-status", className="mt-3")
    ])
], style=CARD_STYLE, className="h-100")

# 主内容区
content = html.Div([
    # 绩效指标卡片
    dbc.Row(id="metrics-cards", className="mb-3"),
    
    # 图表区
    dbc.Card([
        dbc.CardHeader("K线图 + 交易信号", className="fw-bold", style=HEADER_STYLE),
        dbc.CardBody([
            dcc.Loading(
                id="loading-kline",
                type="circle",
                children=dcc.Graph(id="kline-chart", style={"height": "500px"})
            )
        ])
    ], style=CARD_STYLE, className="mb-3"),
    
    # 净值和回撤
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader("净值曲线", className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    dcc.Graph(id="equity-chart", style={"height": "300px"})
                ])
            ], style=CARD_STYLE)
        ], width=6),
        dbc.Col([
            dbc.Card([
                dbc.CardHeader("回撤曲线", className="fw-bold", style=HEADER_STYLE),
                dbc.CardBody([
                    dcc.Graph(id="drawdown-chart", style={"height": "300px"})
                ])
            ], style=CARD_STYLE)
        ], width=6)
    ], className="mb-3"),
    
    # 交易记录
    dbc.Card([
        dbc.CardHeader("交易记录", className="fw-bold", style=HEADER_STYLE),
        dbc.CardBody([
            html.Div(id="trades-table")
        ])
    ], style=CARD_STYLE)
])

# 登录页面
login_page = dbc.Container([
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([
                    html.H3([html.I(className="fas fa-chart-line me-2"), "A股量化交易系统"], className="text-center mb-0")
                ], style={"backgroundColor": "#1a1a2e", "color": "white", "padding": "20px"}),
                dbc.CardBody([
                    html.Div(id="login-error"),
                    dbc.Label("用户名", className="fw-bold mt-2"),
                    dbc.Input(id="login-username", placeholder="请输入用户名", className="mb-3", size="lg"),
                    dbc.Label("密码", className="fw-bold"),
                    dbc.Input(id="login-password", type="password", placeholder="请输入密码", className="mb-3", size="lg"),
                    dbc.Checkbox(id="login-remember", label="记住登录", className="mb-3"),
                    dbc.Button([html.I(className="fas fa-sign-in-alt me-2"), "登录"], 
                              id="login-btn", color="primary", className="w-100 mb-3", size="lg"),
                    html.Hr(),
                    html.P("默认账户: admin / admin123", className="text-muted text-center small")
                ], style={"padding": "30px"})
            ], className="shadow", style={"maxWidth": "450px", "margin": "0 auto"})
        ], width=6, className="mx-auto")
    ], className="justify-content-center align-items-center", style={"minHeight": "100vh"})
], fluid=True, style={"backgroundColor": "#0d1117", "minHeight": "100vh"})

# 主布局
app.layout = html.Div([
    dcc.Location(id='url', refresh=False),
    dcc.Store(id='auth-token', storage_type='local'),  # 认证token
    dcc.Store(id='auth-user', storage_type='memory'),  # 当前用户
    dcc.Store(id='global-symbol-store', storage_type='session'),  # 共享股票代码
    dcc.Store(id='backtest-result-store'),  # 存储回测结果
    navbar,  # 导航栏固定不动
    html.Div(id='page-content'),
])

# 回测分析页面
backtest_page = dbc.Container([
    dbc.Row([
        dbc.Col(sidebar, width=3),
        dbc.Col(content, width=9)
    ])
], fluid=True, className="px-4")


# URL路由回调
@app.callback(
    Output('page-content', 'children'),
    [Input('url', 'pathname'),
     Input('auth-token', 'data')],
    [State('auth-user', 'data'),
     State('url', 'pathname')],
    prevent_initial_call=False
)
def display_page(pathname, auth_token, auth_user, current_pathname):
    """显示页面"""
    # 使用当前路径
    path = pathname or current_pathname or '/'
    
    # 检查是否是登出
    if path == '/logout':
        if auth_token:
            auth = get_auth_manager()
            auth.logout(auth_token)
        return login_page
    
    # 检查是否是登录页面
    if path == '/login':
        return login_page
    
    # 检查是否已登录
    if not auth_token:
        return login_page
    
    auth = get_auth_manager()
    user = auth.get_user_by_session(auth_token)
    
    if not user:
        return login_page
    
    # 已登录，显示页面
    if path == '/strategy':
        return strategy_manage_page
    elif path == '/data':
        return data_manage_page
    elif path == '/realtime':
        return realtime_page
    elif path == '/paper':
        return paper_trading_page
    elif path == '/monitor':
        return monitor_page
    elif path == '/tick':
        return tick_page
    elif path == '/broker':
        return broker_page
    else:
        return backtest_page


# ============ 回调 ============

# 登录回调
@app.callback(
    [Output('auth-token', 'data'),
     Output('auth-user', 'data'),
     Output('login-error', 'children'),
     Output('url', 'pathname', allow_duplicate=True)],
    Input('login-btn', 'n_clicks'),
    [State('login-username', 'value'),
     State('login-password', 'value'),
     State('login-remember', 'value')],
    prevent_initial_call=True
)
def handle_login(n_clicks, username, password, remember):
    """处理登录"""
    if not username or not password:
        return None, None, dbc.Alert("请输入用户名和密码", color="danger", duration=3000), no_update
    
    auth = get_auth_manager()
    token = auth.login(username, password, remember=bool(remember))
    
    if not token:
        return None, None, dbc.Alert("用户名或密码错误", color="danger", duration=3000), no_update
    
    user = auth.get_user_by_session(token)
    user_data = {
        'username': user.username,
        'display_name': user.display_name,
        'role': user.role
    } if user else {}
    
    return token, user_data, "", '/'


# 用户显示回调
@app.callback(
    Output('user-display', 'children'),
    Input('auth-user', 'data')
)
def update_user_display(user_data):
    """更新用户显示"""
    if not user_data:
        return ""
    display_name = user_data.get('display_name', user_data.get('username', ''))
    return html.Span([html.I(className="fas fa-user me-1"), display_name])




# 全局股票选择器回调
@app.callback(
    Output("global-symbol-input", "options"),
    [Input("global-sector-filter", "value"),
     Input("global-symbol-input", "search_value")]
)
def update_global_stock_options(sector, search_value):
    """根据板块筛选股票选项（全局）"""
    ctx = callback_context
    trigger_id = ctx.triggered[0]['prop_id'].split('.')[0] if ctx.triggered else ''
    
    # 如果是搜索触发的
    if trigger_id == 'global-symbol-input' and search_value and len(search_value) > 0:
        keyword = search_value.lower().strip()
        results = []
        for code, name in ALL_STOCKS:
            if match_stock(keyword, code, name):
                results.append({"label": f"{code} {name}", "value": code})
                if len(results) >= 100:  # 最多显示100个结果
                    break
        return results if results else [{"label": "未找到匹配股票", "value": "", "disabled": True}]
    
    # 板块筛选
    if sector == "all" or not sector:
        return [{"label": f"{code} {name}", "value": code} for code, name in ALL_STOCKS[:500]]
    else:
        from data_fetcher.stock_list import get_sector_stocks, STOCK_LIST
        stocks = get_sector_stocks(sector)
        return [
            {"label": f"{code} {STOCK_LIST[code]['name']} ({STOCK_LIST[code]['sector']})", "value": code}
            for code in stocks
        ]


@app.callback(
    Output("global-symbol-store", "data"),
    Input("global-symbol-input", "value"),
    State("global-symbol-store", "data"),
    prevent_initial_call=True
)
def sync_global_symbol(symbol, stored):
    """同步全局股票代码到 Store"""
    if symbol and symbol != stored:
        return symbol
    return no_update


@app.callback(
    Output("builtin-strategies-list", "children"),
    Input("url", "pathname")
)
def load_builtin_strategies(pathname):
    """加载内置策略列表"""
    if pathname != '/strategy':
        return ""
    
    strategy_manager = get_strategy_manager()
    strategies = strategy_manager.get_all_strategies()
    
    category_names = {"trend": "趋势跟踪", "reversion": "均值回归", "oscillator": "振荡器", "custom": "自定义"}
    category_colors = {"trend": "primary", "reversion": "warning", "oscillator": "danger", "custom": "dark"}
    
    rows = []
    for s in strategies:
        params_str = ", ".join([f"{p['name']}:{p['default']}" for p in s.get('params', [])])
        category = s.get('category', 'custom')
        
        rows.append(html.Tr([
            html.Td(s['display_name']),
            html.Td(dbc.Badge(category_names.get(category, category), color=category_colors.get(category, "info"))),
            html.Td(s['description']),
            html.Td(params_str or "无参数"),
            html.Td(dbc.Badge("内置" if s.get('author') == '系统' else "用户", color="success" if s.get('author') == '系统' else "info")),
            html.Td([
                dbc.Button("查看", id={'type': 'view-strategy', 'index': s['name']}, size="sm", outline=True, color="info", className="me-1"),
                dbc.Button("使用", id={'type': 'use-strategy', 'index': s['name']}, size="sm", color="primary")
            ])
        ]))
    
    return dbc.Table([
        html.Thead(html.Tr([
            html.Th("策略名称"), html.Th("类型"), html.Th("描述"), html.Th("参数"), html.Th("状态"), html.Th("操作")
        ])),
        html.Tbody(rows)
    ], bordered=True, hover=True, responsive=True, className="mb-0")


@app.callback(
    [Output("current-stock-display", "children"),
     Output("stock-info", "children")],
    Input("global-symbol-store", "data")
)
def update_stock_display(symbol):
    """更新股票显示信息"""
    if not symbol:
        symbol = "000001"
    
    info = get_stock_info(symbol)
    display_text = f"{symbol} {info['name']}"
    
    badges = html.Div([
        dbc.Badge(f"市场: {info['market']}", color="info", className="me-1"),
        dbc.Badge(f"板块: {info['sector']}", color="warning", className="me-1"),
    ])
    
    return display_text, badges


# 动态加载策略列表
@app.callback(
    [Output("strategy-dropdown", "options"),
     Output("strategy-dropdown", "value")],
    Input("global-symbol-store", "modified_timestamp")
)
def load_strategy_options(ts):
    """从策略管理器加载策略列表"""
    strategy_manager = get_strategy_manager()
    strategies = strategy_manager.get_all_strategies()
    
    options = []
    default_value = None
    
    for s in strategies:
        category_icon = {"trend": "📈", "reversion": "🔄", "oscillator": "📊", "custom": "⚙️"}.get(s['category'], "📈")
        options.append({
            "label": f"{category_icon} {s['display_name']} ({s['name']})",
            "value": s['name']
        })
        if default_value is None:
            default_value = s['name']
    
    return options, default_value


@app.callback(
    Output("strategy-params", "children"),
    Input("strategy-dropdown", "value")
)
def update_strategy_params(strategy):
    """根据策略更新参数面板"""
    label_style = {"color": "#e0e0e0", "fontWeight": "bold", "marginBottom": "5px", "display": "block"}
    
    if not strategy:
        return []
    
    strategy_manager = get_strategy_manager()
    strategy_info = strategy_manager.get_strategy(strategy)
    
    if not strategy_info:
        return []
    
    params = strategy_info.params if hasattr(strategy_info, 'params') else []
    if not params:
        return html.P("该策略无可配置参数", className="text-muted")
    
    components = []
    for p in params:
        param_name = p.name if hasattr(p, 'name') else p.get('name', '')
        param_label = p.label if hasattr(p, 'label') else p.get('label', param_name)
        param_type = p.type if hasattr(p, 'type') else p.get('type', 'int')
        default_val = p.default if hasattr(p, 'default') else p.get('default', 0)
        min_val = p.min_val if hasattr(p, 'min_val') else p.get('min', 0)
        max_val = p.max_val if hasattr(p, 'max_val') else p.get('max', 100)
        
        components.append(html.Label(param_label, style=label_style))
        
        if param_type == 'select':
            options = p.get('options', [])
            components.append(
                dcc.Dropdown(
                    id=f"param-{param_name}",
                    options=[{"label": str(o), "value": o} for o in options],
                    value=default_val,
                    className="mb-2"
                )
            )
        else:
            components.append(
                dbc.Input(
                    id=f"param-{param_name}",
                    value=default_val,
                    type="number",
                    min=min_val,
                    max=max_val,
                    className="mb-2"
                )
            )
    
    return components


@app.callback(
    Output('backtest-result-store', 'data'),
    Output('loading-status', 'children'),
    Input('run-backtest-btn', 'n_clicks'),
    State('global-symbol-store', 'data'),
    State('start-date', 'value'),
    State('end-date', 'value'),
    State('strategy-dropdown', 'value'),
    State('initial-capital', 'value'),
    prevent_initial_call=True
)
def run_backtest_callback(n_clicks, symbol, start_date, end_date, strategy, initial_capital):
    """运行回测"""
    if not n_clicks or not strategy:
        return None, ""
    
    # 获取策略信息
    strategy_manager = get_strategy_manager()
    strategy_info = strategy_manager.get_strategy(strategy)
    
    if not strategy_info:
        return None, dbc.Alert(f"策略 {strategy} 不存在", color="danger")
    
    # 获取动态参数
    params = {
        'initial_capital': float(initial_capital) if initial_capital else 1000000
    }
    
    # 从 callback_context 获取动态参数值
    strategy_params = strategy_info.params if hasattr(strategy_info, 'params') else []
    for p in strategy_params:
        param_name = p.name if hasattr(p, 'name') else p['name']
        param_default = p.default if hasattr(p, 'default') else p.get('default', 0)
        try:
            state_key = f"param-{param_name}.value"
            if callback_context.states.get(state_key) is not None:
                params[param_name] = callback_context.states[state_key]
            else:
                params[param_name] = param_default
        except:
            params[param_name] = param_default
    
    # 获取数据
    data_source = "样本"
    try:
        sys.path.insert(0, str(project_root / "backend"))
        from data_fetcher.unified_fetcher import fetch_stock_data
        
        df = fetch_stock_data(symbol, start_date, end_date)
        if not df.empty:
            data_source = "real"
        else:
            df = generate_sample_data(symbol)
    except Exception as e:
        print(f"获取数据失败: {e}，使用样本数据")
        df = generate_sample_data(symbol)
    
    # 运行回测
    result = run_backtest(df, strategy, params)
    result['df'] = df.to_dict(orient='list')
    result['df']['date'] = [d.strftime("%Y-%m-%d") for d in df.index]
    result['strategy'] = strategy
    result['params'] = params
    
    return result, html.Div([
        dbc.Alert(f"回测完成！数据来源: {data_source}", color="success" if data_source == "real" else "warning", className="mb-0 py-2"),
    ])


@app.callback(
    Output('metrics-cards', 'children'),
    Input('backtest-result-store', 'data')
)
def update_metrics_cards(result):
    """更新绩效指标卡片"""
    if not result:
        # 默认显示
        return create_default_metrics()
    
    metrics = [
        ("总收益率", f"{result['total_return']*100:.2f}%", 
         "success" if result['total_return'] > 0 else "danger", "fa-chart-line"),
        ("年化收益", f"{result['annual_return']*100:.2f}%", 
         "success" if result['annual_return'] > 0 else "danger", "fa-calendar"),
        ("夏普比率", f"{result['sharpe_ratio']:.2f}", 
         "info" if result['sharpe_ratio'] > 1 else "warning", "fa-balance-scale"),
        ("最大回撤", f"{result['max_drawdown']*100:.2f}%", 
         "danger", "fa-arrow-down"),
        ("胜率", f"{result['win_rate']*100:.1f}%", 
         "success" if result['win_rate'] > 0.5 else "warning", "fa-trophy"),
        ("交易次数", str(result['total_trades']), 
         "secondary", "fa-exchange-alt"),
    ]
    
    cards = []
    for title, value, color, icon in metrics:
        cards.append(
            dbc.Col([
                dbc.Card([
                    dbc.CardBody([
                        html.Div([
                            html.I(className=f"fas {icon} me-2 text-{color}"),
                            html.Span(title, className="text-muted small")
                        ]),
                        html.H3(value, className=f"text-{'secondary'} mb-0 mt-1")
                    ])
                ], style=CARD_STYLE)
            ], width=2)
        )
    
    return cards


def create_default_metrics():
    """创建默认绩效卡片"""
    defaults = [
        ("总收益率", "--", "secondary", "fa-chart-line"),
        ("年化收益", "--", "secondary", "fa-calendar"),
        ("夏普比率", "--", "secondary", "fa-balance-scale"),
        ("最大回撤", "--", "secondary", "fa-arrow-down"),
        ("胜率", "--", "secondary", "fa-trophy"),
        ("交易次数", "--", "secondary", "fa-exchange-alt"),
    ]
    
    cards = []
    for title, value, color, icon in defaults:
        cards.append(
            dbc.Col([
                dbc.Card([
                    dbc.CardBody([
                        html.Div([
                            html.I(className=f"fas {icon} me-2 text-{color}"),
                            html.Span(title, className="text-muted small")
                        ]),
                        html.H3(value, className=f"text-{color} mb-0 mt-1")
                    ])
                ], style=CARD_STYLE)
            ], width=2)
        )
    
    return cards


@app.callback(
    Output('kline-chart', 'figure'),
    Input('backtest-result-store', 'data')
)
def update_kline_chart(result):
    """更新K线图"""
    if not result:
        return go.Figure().update_layout(
            template="plotly_dark",
            paper_bgcolor="#1a1a2e",
            plot_bgcolor="#1a1a2e",
            annotations=[{"text": "点击「运行回测」开始", "showarrow": False, 
                         "font": {"size": 20, "color": "#666"}}]
        )
    
    df = pd.DataFrame(result['df'])
    df['date'] = pd.to_datetime(df['date'])
    
    # 创建子图
    fig = make_subplots(
        rows=3, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=[0.6, 0.2, 0.2],
        subplot_titles=("", "成交量", "指标")
    )
    
    # K线
    fig.add_trace(go.Candlestick(
        x=df['date'],
        open=df['open'],
        high=df['high'],
        low=df['low'],
        close=df['close'],
        name="K线",
        increasing_line_color='#ef5350',
        decreasing_line_color='#26a69a',
        increasing_fillcolor='#ef5350',
        decreasing_fillcolor='#26a69a'
    ), row=1, col=1)
    
    # 添加均线
    strategy = result.get('strategy', '')
    params = result.get('params', {})
    
    if strategy == "双均线策略":
        fast = params.get('fast_period', 5)
        slow = params.get('slow_period', 20)
        df['SMA_fast'] = df['close'].rolling(fast).mean()
        df['SMA_slow'] = df['close'].rolling(slow).mean()
        
        fig.add_trace(go.Scatter(
            x=df['date'], y=df['SMA_fast'],
            name=f'SMA{fast}',
            line=dict(color='#ff9800', width=1.5)
        ), row=1, col=1)
        
        fig.add_trace(go.Scatter(
            x=df['date'], y=df['SMA_slow'],
            name=f'SMA{slow}',
            line=dict(color='#2196f3', width=1.5)
        ), row=1, col=1)
    
    elif strategy == "MACD策略":
        # 在副图显示MACD
        exp1 = df['close'].ewm(span=12, adjust=False).mean()
        exp2 = df['close'].ewm(span=26, adjust=False).mean()
        macd = exp1 - exp2
        signal = macd.ewm(span=9, adjust=False).mean()
        histogram = macd - signal
        
        colors = ['#ef5350' if h >= 0 else '#26a69a' for h in histogram]
        fig.add_trace(go.Bar(
            x=df['date'], y=histogram,
            name='MACD柱',
            marker_color=colors
        ), row=3, col=1)
        
        fig.add_trace(go.Scatter(
            x=df['date'], y=macd,
            name='MACD',
            line=dict(color='#ff9800', width=1.5)
        ), row=3, col=1)
        
        fig.add_trace(go.Scatter(
            x=df['date'], y=signal,
            name='Signal',
            line=dict(color='#2196f3', width=1.5)
        ), row=3, col=1)
    
    elif strategy == "RSI反转策略":
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        
        fig.add_trace(go.Scatter(
            x=df['date'], y=rsi,
            name='RSI',
            line=dict(color='#ff9800', width=1.5)
        ), row=3, col=1)
        
        # 超买超卖线
        fig.add_hline(y=70, line_dash="dash", line_color="red", row=3, col=1)
        fig.add_hline(y=30, line_dash="dash", line_color="green", row=3, col=1)
    
    # 成交量
    colors = ['#ef5350' if c >= o else '#26a69a' for c, o in zip(df['close'], df['open'])]
    fig.add_trace(go.Bar(
        x=df['date'],
        y=df['volume'],
        name='成交量',
        marker_color=colors,
        opacity=0.7
    ), row=2, col=1)
    
    # 买卖信号
    for trade in result.get('trades', []):
        trade_date = pd.Timestamp(trade['timestamp'], unit='s')
        
        if trade['direction'] == 'BUY':
            fig.add_trace(go.Scatter(
                x=[trade_date],
                y=[trade['price']],
                mode='markers',
                marker=dict(
                    symbol='triangle-up',
                    size=15,
                    color='#ef5350',
                    line=dict(width=2, color='white')
                ),
                name='买入',
                showlegend=False
            ), row=1, col=1)
        else:
            fig.add_trace(go.Scatter(
                x=[trade_date],
                y=[trade['price']],
                mode='markers',
                marker=dict(
                    symbol='triangle-down',
                    size=15,
                    color='#26a69a',
                    line=dict(width=2, color='white')
                ),
                name='卖出',
                showlegend=False
            ), row=1, col=1)
    
    # 布局
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#1a1a2e",
        plot_bgcolor="#1a1a2e",
        xaxis_rangeslider_visible=False,
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=50, r=20, t=30, b=30)
    )
    
    fig.update_xaxes(gridcolor="#16213e")
    fig.update_yaxes(gridcolor="#16213e")
    
    return fig


@app.callback(
    Output('equity-chart', 'figure'),
    Input('backtest-result-store', 'data')
)
def update_equity_chart(result):
    """更新净值曲线"""
    if not result or not result.get('equity_curve'):
        return go.Figure().update_layout(
            template="plotly_dark",
            paper_bgcolor="#1a1a2e",
            plot_bgcolor="#1a1a2e"
        )
    
    equity = result['equity_curve']
    dates = pd.to_datetime(result['df']['date'])
    
    fig = go.Figure()
    
    # 净值曲线
    fig.add_trace(go.Scatter(
        x=dates[:len(equity)],
        y=equity,
        fill='tozeroy',
        fillcolor='rgba(33, 150, 243, 0.1)',
        line=dict(color='#2196f3', width=2),
        name='净值'
    ))
    
    # 初始资金线
    fig.add_hline(
        y=equity[0], 
        line_dash="dash", 
        line_color="#666",
        annotation_text="初始资金"
    )
    
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#1a1a2e",
        plot_bgcolor="#1a1a2e",
        showlegend=False,
        margin=dict(l=50, r=20, t=10, b=30),
        yaxis_title="资金"
    )
    
    fig.update_xaxes(gridcolor="#16213e")
    fig.update_yaxes(gridcolor="#16213e")
    
    return fig


@app.callback(
    Output('drawdown-chart', 'figure'),
    Input('backtest-result-store', 'data')
)
def update_drawdown_chart(result):
    """更新回撤曲线"""
    if not result or not result.get('drawdown_curve'):
        return go.Figure().update_layout(
            template="plotly_dark",
            paper_bgcolor="#1a1a2e",
            plot_bgcolor="#1a1a2e"
        )
    
    drawdown = result['drawdown_curve']
    dates = pd.to_datetime(result['df']['date'])
    
    fig = go.Figure()
    
    fig.add_trace(go.Scatter(
        x=dates[:len(drawdown)],
        y=[-d * 100 for d in drawdown],
        fill='tozeroy',
        fillcolor='rgba(239, 83, 80, 0.2)',
        line=dict(color='#ef5350', width=2),
        name='回撤'
    ))
    
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#1a1a2e",
        plot_bgcolor="#1a1a2e",
        showlegend=False,
        margin=dict(l=50, r=20, t=10, b=30),
        yaxis_title="回撤 %"
    )
    
    fig.update_xaxes(gridcolor="#16213e")
    fig.update_yaxes(gridcolor="#16213e")
    
    return fig


@app.callback(
    Output('trades-table', 'children'),
    Input('backtest-result-store', 'data')
)
def update_trades_table(result):
    """更新交易记录表格"""
    if not result or not result.get('trades'):
        return html.P("暂无交易记录", className="text-muted text-center py-3")
    
    trades = result['trades']
    
    header = html.Thead(html.Tr([
        html.Th("时间", className="text-center"),
        html.Th("方向", className="text-center"),
        html.Th("价格", className="text-center"),
        html.Th("数量", className="text-center"),
        html.Th("盈亏", className="text-center"),
    ]))
    
    rows = []
    for trade in trades[-20:]:  # 显示最近20笔
        trade_date = pd.Timestamp(trade['timestamp'], unit='s').strftime("%Y-%m-%d")
        is_buy = trade['direction'] == 'BUY'
        direction_badge = dbc.Badge(
            "买入" if is_buy else "卖出",
            color="danger" if is_buy else "success",
            className="px-2"
        )
        pnl = trade.get('pnl', 0)
        pnl_str = f"{pnl:+,.2f}" if not is_buy else "-"
        pnl_color = "success" if pnl > 0 else "danger" if pnl < 0 else ""
        
        rows.append(html.Tr([
            html.Td(trade_date, className="text-center"),
            html.Td(direction_badge, className="text-center"),
            html.Td(f"{trade['price']:.2f}", className="text-center"),
            html.Td(f"{trade['quantity']:.0f}", className="text-center"),
            html.Td(pnl_str, className=f"text-center text-{pnl_color}" if pnl_color else "text-center"),
        ]))
    
    body = html.Tbody(rows)
    
    return dbc.Table(
        [header, body],
        bordered=True,
        hover=True,
        responsive=True,
        striped=True,
        size="sm",
        className="mb-0"
    )


# ============ 实盘数据回调 ============

@app.callback(
    [Output('realtime-display', 'children'),
     Output('realtime-current-stock', 'children')],
    [Input('refresh-realtime-btn', 'n_clicks'),
     Input('realtime-interval', 'n_intervals')],
    State('global-symbol-store', 'data')
)
def update_realtime_display(n_clicks, n_intervals, symbol):
    """更新实时行情显示"""
    if not symbol:
        symbol = "000001"
    
    try:
        sys.path.insert(0, str(project_root / "backend"))
        from data_fetcher.sina_fetcher import SinaDataFetcher
        
        data = SinaDataFetcher.fetch_realtime(symbol)
        if not data:
            return dbc.Alert(f"获取 {symbol} 实时行情失败", color="danger"), symbol
        
        # 计算涨跌颜色
        change = data.get('change', 0)
        change_pct = data.get('change_pct', 0)
        price_color = "success" if change > 0 else "danger" if change < 0 else "white"
        arrow = "▲" if change > 0 else "▼" if change < 0 else ""
        
        display = dbc.Card([
            dbc.CardBody([
                dbc.Row([
                    dbc.Col([
                        html.H3(f"{data['name']}", className="mb-0"),
                        html.Small(f"代码: {symbol}", className="text-muted")
                    ], width=4),
                    dbc.Col([
                        html.H2(f"{data['price']:.2f}", className=f"text-{price_color} mb-0"),
                        html.Small(f"{arrow} {change:+.2f} ({change_pct:+.2f}%)", className=f"text-{price_color}")
                    ], width=4, className="text-center"),
                    dbc.Col([
                        html.P([html.Strong("开盘: "), f"{data['open']:.2f}"], className="mb-1"),
                        html.P([html.Strong("昨收: "), f"{data['pre_close']:.2f}"], className="mb-1"),
                    ], width=4),
                ]),
                html.Hr(),
                dbc.Row([
                    dbc.Col([
                        html.P([html.Strong("最高: "), f"{data['high']:.2f}"], className="mb-1"),
                        html.P([html.Strong("最低: "), f"{data['low']:.2f}"], className="mb-1"),
                    ], width=3),
                    dbc.Col([
                        html.P([html.Strong("成交量: "), f"{data['volume']/10000:.0f}万"], className="mb-1"),
                        html.P([html.Strong("成交额: "), f"{data['amount']/100000000:.2f}亿"], className="mb-1"),
                    ], width=3),
                    dbc.Col([
                        html.P([html.Strong("日期: "), data['date']], className="mb-1"),
                        html.P([html.Strong("时间: "), data['time']], className="mb-1"),
                    ], width=3),
                    dbc.Col([
                        html.P([html.Strong("状态: "), 
                               dbc.Badge("交易中" if "09:30" <= data['time'][:5] <= "15:00" else "已收盘", 
                                        color="success" if "09:30" <= data['time'][:5] <= "15:00" else "secondary")], className="mb-1"),
                    ], width=3),
                ]),
            ])
        ], className="border-start border-4", style={"borderColor": f"var(--bs-{price_color})!important"})
        return display, f"{symbol} {data['name']}"
    except Exception as e:
        return dbc.Alert(f"获取数据失败: {e}", color="danger"), symbol


@app.callback(
    Output('compare-display', 'children'),
    Input('compare-btn', 'n_clicks'),
    State('compare-symbols', 'value')
)
def update_compare_display(n_clicks, symbols_str):
    """更新多股对比显示"""
    if not n_clicks or not symbols_str:
        return ""
    
    try:
        symbols = [s.strip() for s in symbols_str.split(',') if s.strip()]
        
        sys.path.insert(0, str(project_root / "backend"))
        from data_fetcher.sina_fetcher import SinaDataFetcher
        
        result = SinaDataFetcher.fetch_realtime_batch(symbols)
        if not result:
            return dbc.Alert("获取对比数据失败", color="danger")
        
        # 构建表格
        rows = []
        for symbol in symbols:
            if symbol in result:
                data = result[symbol]
                change = data.get('change', 0)
                change_pct = data.get('change_pct', 0)
                price_color = "success" if change > 0 else "danger" if change < 0 else ""
                
                rows.append(html.Tr([
                    html.Td(symbol, className="text-center"),
                    html.Td(data['name'], className="text-center"),
                    html.Td(f"{data['price']:.2f}", className=f"text-center text-{price_color}"),
                    html.Td(f"{change:+.2f}", className=f"text-center text-{price_color}"),
                    html.Td(f"{change_pct:+.2f}%", className=f"text-center text-{price_color}"),
                    html.Td(f"{data['volume']/10000:.0f}万", className="text-center"),
                    html.Td(f"{data['amount']/100000000:.2f}亿", className="text-center"),
                ]))
        
        return dbc.Table([
            html.Thead(html.Tr([
                html.Th("代码", className="text-center"),
                html.Th("名称", className="text-center"),
                html.Th("现价", className="text-center"),
                html.Th("涨跌", className="text-center"),
                html.Th("涨跌幅", className="text-center"),
                html.Th("成交量", className="text-center"),
                html.Th("成交额", className="text-center"),
            ])),
            html.Tbody(rows)
        ], bordered=True, hover=True, responsive=True, size="sm")
    except Exception as e:
        return dbc.Alert(f"对比失败: {e}", color="danger")


# ============ 模拟交易回调 ============

@app.callback(
    [Output('paper-total-assets', 'children'),
     Output('paper-cash', 'children'),
     Output('paper-market-value', 'children'),
     Output('paper-profit', 'children'),
     Output('paper-profit-pct', 'children'),
     Output('paper-positions', 'children'),
     Output('paper-trades', 'children'),
     Output('trade-symbol-display', 'children')],
    [Input('refresh-paper-btn', 'n_clicks'),
     Input('buy-btn', 'n_clicks'),
     Input('sell-btn', 'n_clicks')],
    [State('global-symbol-store', 'data'),
     State('trade-price', 'value'),
     State('trade-quantity', 'value')]
)
def update_paper_trading(refresh, buy_clicks, sell_clicks, symbol, price, quantity):
    """更新模拟交易"""
    sys.path.insert(0, str(project_root / "backend"))
    from app.services.paper_trading import get_account
    from data_fetcher.stock_list import get_stock_name
    
    account = get_account()
    
    # 处理买入
    ctx = callback_context
    if ctx.triggered and ctx.triggered[0]['prop_id'] == 'buy-btn.n_clicks' and symbol and price and quantity:
        account.buy(symbol, get_stock_name(symbol), float(price), int(quantity))
    
    # 处理卖出
    if ctx.triggered and ctx.triggered[0]['prop_id'] == 'sell-btn.n_clicks' and symbol and price and quantity:
        account.sell(symbol, float(price), int(quantity))
    
    # 获取账户信息
    summary = account.get_account_summary()
    positions = account.get_positions()
    trades = account.get_trades(20)
    
    # 构建持仓表格
    if positions:
        pos_rows = []
        for p in positions:
            profit_color = "success" if p['profit'] >= 0 else "danger"
            pos_rows.append(html.Tr([
                html.Td(p['symbol'], className="text-center"),
                html.Td(p['name'], className="text-center"),
                html.Td(f"{p['quantity']}", className="text-center"),
                html.Td(f"{p['avg_price']:.2f}", className="text-center"),
                html.Td(f"{p['current_price']:.2f}", className="text-center"),
                html.Td(f"¥{p['market_value']:,.2f}", className="text-center"),
                html.Td(f"¥{p['profit']:+,.2f}", className=f"text-center text-{profit_color}"),
                html.Td(f"{p['profit_pct']:+.2f}%", className=f"text-center text-{profit_color}"),
            ]))
        positions_table = dbc.Table([
            html.Thead(html.Tr([
                html.Th("代码", className="text-center"),
                html.Th("名称", className="text-center"),
                html.Th("数量", className="text-center"),
                html.Th("成本价", className="text-center"),
                html.Th("现价", className="text-center"),
                html.Th("市值", className="text-center"),
                html.Th("盈亏", className="text-center"),
                html.Th("收益率", className="text-center"),
            ])),
            html.Tbody(pos_rows)
        ], bordered=True, hover=True, size="sm")
    else:
        positions_table = dbc.Alert("暂无持仓", color="info")
    
    # 构建交易记录表格
    if trades:
        trade_rows = []
        for t in trades:
            is_buy = t['direction'] == 'BUY'
            trade_rows.append(html.Tr([
                html.Td(t['timestamp'], className="text-center"),
                html.Td(t['symbol'], className="text-center"),
                html.Td(t['name'], className="text-center"),
                html.Td(dbc.Badge("买入" if is_buy else "卖出", color="danger" if is_buy else "success"), className="text-center"),
                html.Td(f"{t['price']:.2f}", className="text-center"),
                html.Td(f"{t['quantity']}", className="text-center"),
                html.Td(f"¥{t['amount']:,.2f}", className="text-center"),
                html.Td(f"¥{t['profit']:+,.2f}" if not is_buy else "-", className="text-center"),
            ]))
        trades_table = dbc.Table([
            html.Thead(html.Tr([
                html.Th("时间", className="text-center"),
                html.Th("代码", className="text-center"),
                html.Th("名称", className="text-center"),
                html.Th("方向", className="text-center"),
                html.Th("价格", className="text-center"),
                html.Th("数量", className="text-center"),
                html.Th("金额", className="text-center"),
                html.Th("盈亏", className="text-center"),
            ])),
            html.Tbody(trade_rows)
        ], bordered=True, hover=True, size="sm")
    else:
        trades_table = dbc.Alert("暂无交易记录", color="info")
    
    # 返回值
    profit = summary['total_profit']
    profit_color = "success" if profit >= 0 else "danger"
    
    return (
        f"¥{summary['total_assets']:,.2f}",
        f"¥{summary['cash']:,.2f}",
        f"¥{summary['market_value']:,.2f}",
        html.Span(f"¥{profit:+,.2f}", className=f"text-{profit_color}"),
        html.Span(f"{summary['total_profit_pct']:+.2f}%", className=f"text-{profit_color}"),
        positions_table,
        trades_table,
        symbol or "000001"
    )


@app.callback(
    Output('trade-amount', 'children'),
    [Input('trade-price', 'value'), Input('trade-quantity', 'value')]
)

def update_trade_amount(price, quantity):
    """更新预估金额"""
    if price and quantity:
        amount = float(price) * int(quantity)
        return f"¥{amount:,.2f}"
    return "¥0.00"


# ============ 信号监控回调 ============

@app.callback(
    [Output('monitor-stock-select', 'options'),
     Output('monitor-stock-count', 'children')],
    [Input('search-stock-btn', 'n_clicks'),
     Input('add-all-stocks-btn', 'n_clicks')],
    State('stock-search-input', 'value'),
    prevent_initial_call=True
)
def update_stock_options_for_monitor(search_clicks, add_all_clicks, search_keyword):
    """更新监控股票选项"""
    ctx = callback_context
    if not ctx.triggered:
        return [{"label": f"{code} {name}", "value": code} for code, name in ALL_STOCKS[:200]], f"显示前200只，共{len(ALL_STOCKS)}只"
    
    trigger_id = ctx.triggered[0]['prop_id'].split('.')[0]
    
    if trigger_id == 'search-stock-btn' and search_keyword:
        # 搜索股票
        results = search_stock(search_keyword)
        options = [{"label": f"{s['code']} {s['name']} ({s.get('market', '')})", "value": s['code']} for s in results]
        return options, f"搜索到 {len(results)} 只股票"
    
    elif trigger_id == 'add-all-stocks-btn':
        # 显示全部股票
        return [{"label": f"{code} {name}", "value": code} for code, name in ALL_STOCKS], f"共 {len(ALL_STOCKS)} 只股票"
    
    return [{"label": f"{code} {name}", "value": code} for code, name in ALL_STOCKS[:200]], f"显示前200只，共{len(ALL_STOCKS)}只"


@app.callback(
    [Output('monitor-status', 'children'),
     Output('monitor-status', 'style'),
     Output('monitor-symbols-count', 'children'),
     Output('monitor-threads', 'children'),
     Output('monitor-today-alerts', 'children'),
     Output('monitor-system-load', 'children')],
    [Input('monitor-interval', 'n_intervals'),
     Input('refresh-monitor-btn', 'n_clicks')]
)
def update_monitor_status(n_intervals, n_clicks):
    """更新监控状态"""
    monitor = get_monitor()
    status = monitor.get_status()
    
    is_running = status['running']
    status_text = "运行中" if is_running else "已停止"
    status_style = {"color": "#4caf50" if is_running else "#f44336", "fontWeight": "bold"}
    
    return (
        status_text,
        status_style,
        f"{status['symbols']} 只",
        f"{status['max_workers']} 线程",
        f"{status['alerts_today']} 个",
        f"CPU: {status['cpu_percent']}% | 内存: {status['memory_percent']}%"
    )


@app.callback(
    Output('monitor-strategy-select', 'options'),
    Input('url', 'pathname')
)
def load_monitor_strategies(pathname):
    """加载监控策略选项"""
    if pathname != '/monitor':
        return []
    
    strategy_manager = get_strategy_manager()
    strategies = strategy_manager.get_all_strategies()
    return [{"label": s['display_name'], "value": s['name']} for s in strategies]


@app.callback(
    Output('monitor-config-result', 'children'),
    Input('start-monitor-btn', 'n_clicks'),
    prevent_initial_call=True
)
def start_monitor(n_clicks):
    """启动监控"""
    if not n_clicks:
        return ""
    
    monitor = get_monitor()
    monitor.start()
    return dbc.Alert("监控已启动", color="success", duration=3000)


@app.callback(
    Output('monitor-config-result', 'children', allow_duplicate=True),
    Input('stop-monitor-btn', 'n_clicks'),
    prevent_initial_call=True
)
def stop_monitor(n_clicks):
    """停止监控"""
    if not n_clicks:
        return ""
    
    monitor = get_monitor()
    monitor.stop()
    return dbc.Alert("监控已停止", color="warning", duration=3000)


@app.callback(
    [Output('monitor-stock-select', 'value'),
     Output('monitor-config-result', 'children', allow_duplicate=True)],
    [Input('add-all-stocks-btn', 'n_clicks'),
     Input('clear-stocks-btn', 'n_clicks'),
     Input('save-monitor-config-btn', 'n_clicks')],
    [State('monitor-stock-select', 'value'),
     State('monitor-strategy-select', 'value'),
     State('webhook-url', 'value'),
     State('feishu-webhook', 'value'),
     State('bark-url', 'value'),
     State('check-interval', 'value'),
     State('max-workers', 'value'),
     State('batch-size', 'value')],
    prevent_initial_call=True
)
def update_monitor_config(add_all, clear, save, stocks, strategies, webhook, feishu, bark, interval, max_workers, batch_size):
    """更新监控配置"""
    ctx = callback_context
    if not ctx.triggered:
        return stocks or [], ""
    
    trigger_id = ctx.triggered[0]['prop_id'].split('.')[0]
    monitor = get_monitor()
    
    if trigger_id == 'add-all-stocks-btn':
        all_codes = [code for code, _ in ALL_STOCKS]
        return all_codes, dbc.Alert(f"已添加 {len(all_codes)} 只股票", color="info", duration=2000)
    
    elif trigger_id == 'clear-stocks-btn':
        return [], dbc.Alert("已清空监控股票", color="warning", duration=2000)
    
    elif trigger_id == 'save-monitor-config-btn':
        # 保存配置
        if stocks:
            monitor.config.symbols = stocks
        if strategies:
            monitor.config.strategies = strategies
        if webhook:
            monitor.config.webhook_url = webhook
        if feishu:
            monitor.config.feishu_webhook = feishu
        if bark:
            monitor.config.bark_url = bark
        if interval:
            monitor.config.check_interval = int(interval)
        if max_workers is not None:
            monitor.config.max_workers = int(max_workers)
        if batch_size:
            monitor.config.batch_size = int(batch_size)
        monitor._save_config()
        
        return stocks, dbc.Alert("配置已保存", color="success", duration=3000)
    
    return stocks, ""


@app.callback(
    Output('monitor-alerts-list', 'children'),
    [Input('monitor-interval', 'n_intervals'),
     Input('refresh-monitor-btn', 'n_clicks')]
)
def update_monitor_alerts(n_intervals, n_clicks):
    """更新信号记录"""
    monitor = get_monitor()
    alerts = monitor.get_recent_alerts(20)
    
    if not alerts:
        return dbc.Alert("暂无信号", color="info")
    
    rows = []
    for alert in reversed(alerts):
        signal_color = "success" if alert['signal'] == 'BUY' else "danger"
        signal_text = "买入" if alert['signal'] == 'BUY' else "卖出"
        
        rows.append(html.Tr([
            html.Td(alert['timestamp'], className="text-center"),
            html.Td(alert['symbol'], className="text-center"),
            html.Td(alert['name'], className="text-center"),
            html.Td(alert['strategy'], className="text-center"),
            html.Td(dbc.Badge(signal_text, color=signal_color), className="text-center"),
            html.Td(f"{alert['price']:.2f}", className="text-center"),
            html.Td(alert['reason'], className="text-center"),
        ]))
    
    return dbc.Table([
        html.Thead(html.Tr([
            html.Th("时间", className="text-center"),
            html.Th("代码", className="text-center"),
            html.Th("名称", className="text-center"),
            html.Th("策略", className="text-center"),
            html.Th("信号", className="text-center"),
            html.Th("价格", className="text-center"),
            html.Th("原因", className="text-center"),
        ])),
        html.Tbody(rows)
    ], bordered=True, hover=True, responsive=True, size="sm")


# ============ Tick行情回调 ============

@app.callback(
    [Output('tick-status', 'children'),
     Output('tick-status', 'style'),
     Output('tick-symbols-count', 'children'),
     Output('tick-count', 'children'),
     Output('tick-frequency', 'children')],
    [Input('tick-display-interval', 'n_intervals'),
     Input('start-tick-btn', 'n_clicks'),
     Input('stop-tick-btn', 'n_clicks')]
)
def update_tick_status(n_intervals, start_clicks, stop_clicks):
    """更新Tick监控状态"""
    tick_monitor = get_tick_monitor()
    status = tick_monitor.get_status()
    
    is_running = status['running']
    status_text = "运行中" if is_running else "已停止"
    status_style = {"color": "#4caf50" if is_running else "#f44336", "fontWeight": "bold"}
    
    return (
        status_text,
        status_style,
        f"{status['symbols']} 只",
        f"{status['ticks_received']}",
        f"{status['updates_per_second']}/秒"
    )


@app.callback(
    Output('tick-stock-select', 'value'),
    [Input('add-current-stock-btn', 'n_clicks'),
     Input('clear-tick-stocks-btn', 'n_clicks')],
    [State('global-symbol-store', 'data'),
     State('tick-stock-select', 'value')],
    prevent_initial_call=True
)
def update_tick_stocks(add_clicks, clear_clicks, current_symbol, current_stocks):
    """更新Tick监控股票"""
    ctx = callback_context
    if not ctx.triggered:
        return current_stocks or []
    
    trigger_id = ctx.triggered[0]['prop_id'].split('.')[0]
    tick_monitor = get_tick_monitor()
    
    if trigger_id == 'add-current-stock-btn' and current_symbol:
        new_stocks = list(set((current_stocks or []) + [current_symbol]))
        tick_monitor.set_symbols(new_stocks)
        return new_stocks
    
    elif trigger_id == 'clear-tick-stocks-btn':
        tick_monitor.set_symbols([])
        return []
    
    return current_stocks or []


@app.callback(
    [Output('start-tick-btn', 'disabled'),
     Output('stop-tick-btn', 'disabled')],
    [Input('start-tick-btn', 'n_clicks'),
     Input('stop-tick-btn', 'n_clicks'),
     Input('tick-interval-select', 'value')],
    State('tick-stock-select', 'value'),
    prevent_initial_call=True
)
def control_tick_monitor(start_clicks, stop_clicks, interval, symbols):
    """控制Tick监控"""
    ctx = callback_context
    if not ctx.triggered:
        return False, True
    
    trigger_id = ctx.triggered[0]['prop_id'].split('.')[0]
    tick_monitor = get_tick_monitor()
    
    if trigger_id == 'start-tick-btn':
        if symbols:
            tick_monitor.set_symbols(symbols)
            tick_monitor.set_interval((interval or 500) / 1000)
            tick_monitor.start()
            return True, False
    
    elif trigger_id == 'stop-tick-btn':
        tick_monitor.stop()
        return False, True
    
    return False, True


@app.callback(
    Output('tick-data-table', 'children'),
    Input('tick-display-interval', 'n_intervals'),
    State('tick-stock-select', 'value')
)
def update_tick_display(n_intervals, symbols):
    """更新Tick数据显示"""
    if not symbols:
        return dbc.Alert("请先选择监控股票", color="info")
    
    tick_monitor = get_tick_monitor()
    
    rows = []
    for symbol in symbols[:20]:  # 最多显示20只
        tick = tick_monitor.get_tick(symbol)
        if tick:
            change_color = "success" if tick.change >= 0 else "danger"
            arrow = "▲" if tick.change >= 0 else "▼"
            
            rows.append(html.Tr([
                html.Td(symbol, className="text-center"),
                html.Td(tick.name, className="text-center"),
                html.Td(f"{tick.price:.2f}", className=f"text-center text-{change_color}"),
                html.Td(f"{arrow} {tick.change:+.2f}", className=f"text-center text-{change_color}"),
                html.Td(f"{tick.change_pct:+.2f}%", className=f"text-center text-{change_color}"),
                html.Td(f"{tick.volume:,}", className="text-center"),
                html.Td(f"{tick.bid1_price:.2f} x {tick.bid1_volume}", className="text-center"),
                html.Td(f"{tick.ask1_price:.2f} x {tick.ask1_volume}", className="text-center"),
                html.Td(tick.to_dict()['time'], className="text-center"),
            ]))
    
    if not rows:
        return dbc.Alert("等待数据...", color="info")
    
    return dbc.Table([
        html.Thead(html.Tr([
            html.Th("代码", className="text-center"),
            html.Th("名称", className="text-center"),
            html.Th("价格", className="text-center"),
            html.Th("涨跌", className="text-center"),
            html.Th("涨跌幅", className="text-center"),
            html.Th("成交量", className="text-center"),
            html.Th("买一", className="text-center"),
            html.Th("卖一", className="text-center"),
            html.Th("时间", className="text-center"),
        ])),
        html.Tbody(rows)
    ], bordered=True, hover=True, responsive=True, size="sm", className="mb-0")


# ============ 实盘交易回调 ============

@app.callback(
    [Output('broker-status', 'children'),
     Output('broker-status', 'style'),
     Output('broker-login-result', 'children')],
    [Input('broker-connect-btn', 'n_clicks'),
     Input('broker-login-btn', 'n_clicks'),
     Input('broker-disconnect-btn', 'n_clicks')],
    [State('broker-type-select', 'value'),
     State('broker-account', 'value'),
     State('broker-password', 'value')],
    prevent_initial_call=True
)
def handle_broker_connection(connect_clicks, login_clicks, disconnect_clicks, 
                            broker_type, account, password):
    """处理券商连接"""
    ctx = callback_context
    if not ctx.triggered:
        return "未连接", {"color": "#f44336"}, ""
    
    trigger_id = ctx.triggered[0]['prop_id'].split('.')[0]
    
    from backend.app.services.broker import get_broker_manager, BrokerType, BrokerConfig
    
    broker_mgr = get_broker_manager()
    
    if trigger_id == 'broker-connect-btn':
        if not account or not password:
            return "未连接", {"color": "#f44336"}, dbc.Alert("请输入账号和密码", color="danger")
        
        # 创建券商配置
        type_map = {
            'sim': BrokerType.SIM,
            'ctp': BrokerType.CTP,
            'xtp': BrokerType.XTP,
            'em': BrokerType.EASTMONEY
        }
        
        config = BrokerConfig(
            broker_type=type_map.get(broker_type, BrokerType.SIM),
            account_id=account,
            password=password
        )
        
        # 添加并连接
        broker = broker_mgr.add_broker("main", config)
        if broker.connect():
            broker_mgr.set_active("main")
            return "已连接", {"color": "#4caf50"}, dbc.Alert("连接成功", color="success", duration=3000)
        else:
            return "连接失败", {"color": "#f44336"}, dbc.Alert("连接失败", color="danger")
    
    elif trigger_id == 'broker-login-btn':
        broker = broker_mgr.get_active()
        if broker and broker.connected:
            if broker.login():
                return "已登录", {"color": "#4caf50"}, dbc.Alert("登录成功", color="success", duration=3000)
            else:
                return "登录失败", {"color": "#f44336"}, dbc.Alert("登录失败", color="danger")
        else:
            return "未连接", {"color": "#f44336"}, dbc.Alert("请先连接券商", color="warning")
    
    elif trigger_id == 'broker-disconnect-btn':
        broker_mgr.disconnect_all()
        return "已断开", {"color": "#ff9800"}, dbc.Alert("已断开连接", color="warning", duration=3000)
    
    return "未连接", {"color": "#f44336"}, ""


@app.callback(
    [Output('account-balance', 'children'),
     Output('account-available', 'children'),
     Output('account-market-value', 'children'),
     Output('account-profit', 'children'),
     Output('account-frozen', 'children')],
    [Input('broker-account-interval', 'n_intervals'),
     Input('refresh-account-btn', 'n_clicks')]
)
def update_account_info(n_intervals, refresh_clicks):
    """更新账户信息"""
    from backend.app.services.broker import get_broker_manager
    
    broker_mgr = get_broker_manager()
    broker = broker_mgr.get_active()
    
    if not broker or not broker.logged_in:
        return "¥0.00", "¥0.00", "¥0.00", "¥0.00", "¥0.00"
    
    account = broker.query_account()
    if not account:
        return "¥0.00", "¥0.00", "¥0.00", "¥0.00", "¥0.00"
    
    return (
        f"¥{account.balance:,.2f}",
        f"¥{account.available:,.2f}",
        "¥0.00",  # 市值需要另外计算
        f"¥{account.profit:,.2f}",
        f"¥{account.frozen:,.2f}"
    )


@app.callback(
    Output('position-list', 'children'),
    [Input('broker-account-interval', 'n_intervals'),
     Input('refresh-account-btn', 'n_clicks')]
)
def update_position_list(n_intervals, refresh_clicks):
    """更新持仓列表"""
    from backend.app.services.broker import get_broker_manager
    
    broker_mgr = get_broker_manager()
    broker = broker_mgr.get_active()
    
    if not broker or not broker.logged_in:
        return dbc.Alert("请先登录券商", color="info")
    
    positions = broker.query_positions()
    if not positions:
        return dbc.Alert("暂无持仓", color="info")
    
    rows = []
    for pos in positions:
        profit_color = "success" if pos.profit >= 0 else "danger"
        rows.append(html.Tr([
            html.Td(pos.code),
            html.Td(pos.name),
            html.Td(f"{pos.volume}", className="text-center"),
            html.Td(f"{pos.avg_price:.2f}"),
            html.Td(f"{pos.current_price:.2f}"),
            html.Td(f"¥{pos.profit:,.2f}", className=f"text-{profit_color}"),
            html.Td(f"{pos.available}", className="text-center"),
        ]))
    
    return dbc.Table([
        html.Thead(html.Tr([
            html.Th("代码"),
            html.Th("名称"),
            html.Th("数量", className="text-center"),
            html.Th("成本价"),
            html.Th("现价"),
            html.Th("盈亏"),
            html.Th("可平", className="text-center"),
        ])),
        html.Tbody(rows)
    ], bordered=True, hover=True, responsive=True, size="sm")


@app.callback(
    Output('order-list', 'children'),
    [Input('broker-account-interval', 'n_intervals'),
     Input('refresh-account-btn', 'n_clicks')]
)
def update_order_list(n_intervals, refresh_clicks):
    """更新委托列表"""
    from backend.app.services.broker import get_broker_manager
    
    broker_mgr = get_broker_manager()
    broker = broker_mgr.get_active()
    
    if not broker or not broker.logged_in:
        return dbc.Alert("请先登录券商", color="info")
    
    orders = broker.query_orders()
    if not orders:
        return dbc.Alert("暂无委托", color="info")
    
    rows = []
    for order in orders[-20:]:  # 显示最近20条
        status_color = {
            "filled": "success",
            "partial": "warning",
            "cancelled": "secondary",
            "rejected": "danger"
        }.get(order.status, "info")
        
        rows.append(html.Tr([
            html.Td(order.order_id),
            html.Td(order.code),
            html.Td("买入" if order.direction == "buy" else "卖出"),
            html.Td(f"{order.price:.2f}"),
            html.Td(f"{order.volume}"),
            html.Td(f"{order.filled_volume}"),
            html.Td(dbc.Badge(order.status, color=status_color)),
        ]))
    
    return dbc.Table([
        html.Thead(html.Tr([
            html.Th("委托编号"),
            html.Th("代码"),
            html.Th("方向"),
            html.Th("价格"),
            html.Th("数量"),
            html.Th("成交"),
            html.Th("状态"),
        ])),
        html.Tbody(rows)
    ], bordered=True, hover=True, responsive=True, size="sm")


@app.callback(
    Output('order-result', 'children'),
    Input('place-order-btn', 'n_clicks'),
    [State('order-code', 'value'),
     State('order-direction', 'value'),
     State('order-offset', 'value'),
     State('order-price', 'value'),
     State('order-volume', 'value')],
    prevent_initial_call=True
)
def handle_place_order(n_clicks, code, direction, offset, price, volume):
    """处理下单"""
    if not all([code, direction, offset, price, volume]):
        return dbc.Alert("请填写完整信息", color="warning")
    
    from backend.app.services.broker import get_broker_manager
    
    broker_mgr = get_broker_manager()
    broker = broker_mgr.get_active()
    
    if not broker or not broker.logged_in:
        return dbc.Alert("请先登录券商", color="danger")
    
    order_id = broker.place_order(code, direction, offset, float(price), int(volume))
    
    if order_id:
        return dbc.Alert(f"下单成功: {order_id}", color="success", duration=3000)
    else:
        return dbc.Alert("下单失败", color="danger")


# ============ 启动 ============

if __name__ == "__main__":
    print("=" * 50)
    print("A股量化交易系统 - 可视化界面")
    print("=" * 50)
    print("访问地址: http://localhost:8050")
    print("=" * 50)
    
    app.run(debug=True, host="0.0.0.0", port=8050)
