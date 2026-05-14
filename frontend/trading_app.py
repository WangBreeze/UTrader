"""A股量化交易系统 - 实时交易界面

功能：
- 账户概览
- 持仓管理
- 下单交易
- 订单记录
- 盈亏分析
"""

import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "cpp_core" / "build"))

import dash
from dash import dcc, html, Input, Output, State, callback_context
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
import pandas as pd
from datetime import datetime
import requests

# 创建 Dash 应用
app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.DARKLY, dbc.icons.FONT_AWESOME],
    suppress_callback_exceptions=True,
    title="A股量化交易 - 交易终端"
)

# API 配置
API_BASE = "http://localhost:8000/api"

# 模拟数据（实际应从 API 获取）
MOCK_ACCOUNT = {
    "cash": 856432.50,
    "total_value": 1234567.89,
    "positions": [
        {"symbol": "000001", "name": "平安银行", "quantity": 10000, "avg_price": 11.50,
         "current_price": 12.35, "market_value": 123500, "unrealized_pnl": 8500},
        {"symbol": "600519", "name": "贵州茅台", "quantity": 100, "avg_price": 1680.00,
         "current_price": 1725.50, "market_value": 172550, "unrealized_pnl": 4550},
        {"symbol": "000858", "name": "五粮液", "quantity": 500, "avg_price": 155.20,
         "current_price": 162.80, "market_value": 81400, "unrealized_pnl": 3800},
    ],
    "orders": [
        {"order_id": "ORD001", "symbol": "000001", "side": "BUY", "quantity": 10000,
         "price": 11.50, "filled_price": 11.52, "status": "FILLED", "time": "2026-04-28 09:35:00"},
        {"order_id": "ORD002", "symbol": "600519", "side": "BUY", "quantity": 100,
         "price": 1680.00, "filled_price": 1681.50, "status": "FILLED", "time": "2026-04-29 10:15:00"},
        {"order_id": "ORD003", "symbol": "000858", "side": "BUY", "quantity": 500,
         "price": 155.20, "filled_price": 155.35, "status": "FILLED", "time": "2026-04-30 14:20:00"},
    ],
    "pnl_history": [0, 12000, 18500, 15000, 22000, 28500, 25000, 32000, 38500]
}


# ============ 样式 ============

CARD_STYLE = {
    "backgroundColor": "#1a1a2e",
    "border": "1px solid #16213e",
    "borderRadius": "8px"
}

HEADER_STYLE = {
    "backgroundColor": "#0f3460",
    "borderRadius": "8px 8px 0 0"
}


# ============ 布局 ============

navbar = dbc.Navbar(
    dbc.Container([
        html.Div([
            html.I(className="fas fa-exchange-alt me-2"),
            dbc.NavbarBrand("A股量化交易 - 交易终端", className="fw-bold")
        ], className="d-flex align-items-center"),
        dbc.Nav([
            dbc.NavItem(dbc.NavLink("交易终端", href="/", active=True)),
            dbc.NavItem(dbc.NavLink("回测分析", href="/backtest")),
        ], className="ms-auto")
    ], fluid=True),
    color="dark",
    dark=True,
    className="mb-3"
)


def create_account_summary():
    """账户概览卡片"""
    account = MOCK_ACCOUNT
    
    cards = [
        ("总资产", f"¥{account['total_value']:,.2f}", "primary", "fa-wallet"),
        ("可用资金", f"¥{account['cash']:,.2f}", "info", "fa-money-bill"),
        ("持仓市值", f"¥{sum(p['market_value'] for p in account['positions']):,.2f}", "success", "fa-chart-pie"),
        ("浮动盈亏", f"¥{sum(p['unrealized_pnl'] for p in account['positions']):+,.2f}", 
         "success" if sum(p['unrealized_pnl'] for p in account['positions']) > 0 else "danger", "fa-balance-scale"),
    ]
    
    rows = []
    for title, value, color, icon in cards:
        rows.append(
            dbc.Col([
                dbc.Card([
                    dbc.CardBody([
                        html.Div([
                            html.I(className=f"fas {icon} me-2 text-{color}"),
                            html.Span(title, className="text-muted small")
                        ]),
                        html.H4(value, className=f"text-{color} mb-0 mt-1")
                    ])
                ], style=CARD_STYLE)
            ], width=3)
        )
    
    return dbc.Row(rows, className="mb-3")


def create_trading_panel():
    """交易面板"""
    return dbc.Card([
        dbc.CardHeader("交易下单", className="fw-bold", style=HEADER_STYLE),
        dbc.CardBody([
            # 股票代码
            dbc.Row([
                dbc.Col([
                    html.Label("股票代码", className="fw-bold mb-1"),
                    dbc.Input(id="trade-symbol", value="000001", type="text", 
                             placeholder="输入股票代码")
                ], width=6),
                dbc.Col([
                    html.Label("股票名称", className="fw-bold mb-1"),
                    html.Div(id="stock-name", className="form-control bg-dark text-white")
                ], width=6)
            ], className="mb-3"),
            
            # 价格和数量
            dbc.Row([
                dbc.Col([
                    html.Label("委托价格", className="fw-bold mb-1"),
                    dbc.Input(id="trade-price", value="12.50", type="number", step=0.01)
                ], width=6),
                dbc.Col([
                    html.Label("委托数量", className="fw-bold mb-1"),
                    dbc.Input(id="trade-quantity", value="1000", type="number", step=100)
                ], width=6)
            ], className="mb-3"),
            
            # 预估金额
            html.Div([
                html.Span("预估金额: ", className="text-muted"),
                html.Span(id="estimated-amount", className="fw-bold")
            ], className="mb-3"),
            
            # 买卖按钮
            dbc.Row([
                dbc.Col([
                    dbc.Button(
                        [html.I(className="fas fa-arrow-up me-2"), "买入"],
                        id="buy-btn",
                        color="danger",
                        className="w-100 fw-bold",
                        size="lg"
                    )
                ], width=6),
                dbc.Col([
                    dbc.Button(
                        [html.I(className="fas fa-arrow-down me-2"), "卖出"],
                        id="sell-btn",
                        color="success",
                        className="w-100 fw-bold",
                        size="lg"
                    )
                ], width=6)
            ]),
            
            # 提示信息
            html.Div(id="trade-message", className="mt-3")
        ])
    ], style=CARD_STYLE)


def create_positions_table():
    """持仓表格"""
    positions = MOCK_ACCOUNT["positions"]
    
    header = html.Thead(html.Tr([
        html.Th("股票代码"),
        html.Th("股票名称"),
        html.Th("持仓数量"),
        html.Th("成本价"),
        html.Th("现价"),
        html.Th("市值"),
        html.Th("盈亏"),
        html.Th("盈亏比例"),
        html.Th("操作"),
    ]))
    
    rows = []
    for pos in positions:
        pnl_pct = (pos["current_price"] / pos["avg_price"] - 1) * 100
        pnl_color = "success" if pos["unrealized_pnl"] > 0 else "danger"
        
        rows.append(html.Tr([
            html.Td(pos["symbol"]),
            html.Td(pos["name"]),
            html.Td(f"{pos['quantity']:,}"),
            html.Td(f"{pos['avg_price']:.2f}"),
            html.Td(f"{pos['current_price']:.2f}"),
            html.Td(f"¥{pos['market_value']:,.2f}"),
            html.Td(f"¥{pos['unrealized_pnl']:+,.2f}", className=f"text-{pnl_color}"),
            html.Td(f"{pnl_pct:+.2f}%", className=f"text-{pnl_color}"),
            html.Td([
                dbc.Button("卖出", size="sm", color="success", 
                          id=f"sell-{pos['symbol']}", className="me-1"),
            ])
        ]))
    
    body = html.Tbody(rows)
    
    return dbc.Card([
        dbc.CardHeader("当前持仓", className="fw-bold", style=HEADER_STYLE),
        dbc.CardBody([
            dbc.Table([header, body], bordered=True, hover=True, 
                      responsive=True, striped=True, size="sm", className="mb-0")
        ])
    ], style=CARD_STYLE)


def create_orders_table():
    """订单表格"""
    orders = MOCK_ACCOUNT["orders"]
    
    header = html.Thead(html.Tr([
        html.Th("订单号"),
        html.Th("股票代码"),
        html.Th("方向"),
        html.Th("数量"),
        html.Th("委托价"),
        html.Th("成交价"),
        html.Th("状态"),
        html.Th("时间"),
    ]))
    
    rows = []
    for order in orders:
        side_color = "danger" if order["side"] == "BUY" else "success"
        side_text = "买入" if order["side"] == "BUY" else "卖出"
        status_badge = dbc.Badge(
            "已成交" if order["status"] == "FILLED" else order["status"],
            color="success" if order["status"] == "FILLED" else "warning"
        )
        
        rows.append(html.Tr([
            html.Td(order["order_id"]),
            html.Td(order["symbol"]),
            html.Td(html.Span(side_text, className=f"text-{side_color} fw-bold")),
            html.Td(f"{order['quantity']:,}"),
            html.Td(f"{order['price']:.2f}"),
            html.Td(f"{order['filled_price']:.2f}"),
            html.Td(status_badge),
            html.Td(order["time"]),
        ]))
    
    body = html.Tbody(rows)
    
    return dbc.Card([
        dbc.CardHeader("委托记录", className="fw-bold", style=HEADER_STYLE),
        dbc.CardBody([
            dbc.Table([header, body], bordered=True, hover=True,
                      responsive=True, striped=True, size="sm", className="mb-0")
        ])
    ], style=CARD_STYLE)


def create_pnl_chart():
    """盈亏曲线"""
    pnl_data = MOCK_ACCOUNT["pnl_history"]
    
    fig = go.Figure()
    
    fig.add_trace(go.Scatter(
        y=pnl_data,
        mode='lines+markers',
        fill='tozeroy',
        fillcolor='rgba(33, 150, 243, 0.2)',
        line=dict(color='#2196f3', width=2),
        marker=dict(size=8),
        name='累计盈亏'
    ))
    
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#1a1a2e",
        plot_bgcolor="#1a1a2e",
        showlegend=False,
        margin=dict(l=50, r=20, t=20, b=30),
        yaxis_title="盈亏 (¥)",
        xaxis_title="交易日"
    )
    
    fig.update_xaxes(gridcolor="#16213e")
    fig.update_yaxes(gridcolor="#16213e")
    
    return dbc.Card([
        dbc.CardHeader("盈亏曲线", className="fw-bold", style=HEADER_STYLE),
        dbc.CardBody([
            dcc.Graph(figure=fig, style={"height": "250px"})
        ])
    ], style=CARD_STYLE)


# 主布局
app.layout = html.Div([
    navbar,
    dbc.Container([
        # 账户概览
        create_account_summary(),
        
        # 交易面板和盈亏图
        dbc.Row([
            dbc.Col(create_trading_panel(), width=4),
            dbc.Col(create_pnl_chart(), width=8)
        ], className="mb-3"),
        
        # 持仓表格
        dbc.Row([
            dbc.Col(create_positions_table(), width=12)
        ], className="mb-3"),
        
        # 订单表格
        dbc.Row([
            dbc.Col(create_orders_table(), width=12)
        ], className="mb-3"),
        
    ], fluid=True, className="px-4")
])


# ============ 回调 ============

@app.callback(
    Output("estimated-amount", "children"),
    Input("trade-price", "value"),
    Input("trade-quantity", "value")
)
def update_estimated_amount(price, quantity):
    """更新预估金额"""
    if price and quantity:
        amount = float(price) * float(quantity)
        return f"¥{amount:,.2f}"
    return "¥0.00"


@app.callback(
    Output("trade-message", "children"),
    Input("buy-btn", "n_clicks"),
    Input("sell-btn", "n_clicks"),
    State("trade-symbol", "value"),
    State("trade-price", "value"),
    State("trade-quantity", "value"),
    prevent_initial_call=True
)
def place_order(buy_clicks, sell_clicks, symbol, price, quantity):
    """下单"""
    ctx = callback_context
    if not ctx.triggered:
        return ""
    
    button_id = ctx.triggered[0]["prop_id"].split(".")[0]
    side = "BUY" if button_id == "buy-btn" else "SELL"
    
    if not all([symbol, price, quantity]):
        return dbc.Alert("请填写完整信息", color="warning")
    
    return dbc.Alert(
        f"{'买入' if side == 'BUY' else '卖出'}委托已提交: "
        f"{symbol} {quantity}股 @ ¥{price}",
        color="info",
        dismissable=True
    )


# ============ 启动 ============

if __name__ == "__main__":
    print("=" * 50)
    print("A股量化交易系统 - 交易终端")
    print("=" * 50)
    print("访问地址: http://localhost:8051")
    print("=" * 50)
    
    app.run(debug=True, host="0.0.0.0", port=8051)
