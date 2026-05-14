# EMQuant API 分析

## 概述

EMQuant（东方财富量化终端）提供 Python API，支持：
- **历史 tick 数据**：查询历史逐笔成交
- **实时 tick 数据**：订阅实时逐笔推送
- **历史 K 线数据**：日线、分钟线等

## 安装

```bash
# 需要东方财富量化终端账号
pip install EmQuantAPI
```

## 核心 API

### 1. history() - 查询历史行情

```python
from EmQuantAPI import c

# 登录
c.start()

# 查询历史 K 线
data = c.history(
    symbol="SHSE.600519",      # 股票代码（市场.代码格式）
    frequency="1d",             # 频率：'tick', '1d', '60s' 等
    start_time="2024-01-01",    # 开始时间
    end_time="2024-12-31",      # 结束时间
    fields="open,high,low,close,volume",  # 返回字段
    adjust=1,                   # 复权：0不复权，1前复权，2后复权
    df=True                     # 返回 DataFrame
)

# 查询历史 tick 数据
tick_data = c.history(
    symbol="SHSE.600519",
    frequency="tick",           # tick 频率
    start_time="2024-01-02 09:30:00",
    end_time="2024-01-02 15:00:00",
    fields="last,vol,amt,bid1,ask1",
    df=True
)
```

### 2. history_n() - 查询最新 N 条

```python
# 获取最新 100 条日线
data = c.history_n(
    symbol="SHSE.600519",
    frequency="1d",
    count=100,
    end_time="2024-12-31",
    fields="open,high,low,close,volume",
    df=True
)

# 获取最新 50 条 tick
tick_data = c.history_n(
    symbol="SHSE.600519",
    frequency="tick",
    count=50,
    fields="last,vol,amt",
    df=True
)
```

### 3. subscribe() - 实时订阅

```python
from EmQuantAPI import c

def on_tick(context, tick):
    """tick 数据回调"""
    print(f"价格: {tick['last']}, 成交量: {tick['vol']}")

def on_bar(context, bar):
    """bar 数据回调"""
    print(f"开盘: {bar['open']}, 收盘: {bar['close']}")

# 初始化
c.start()

# 订阅 tick 数据
c.subscribe(
    symbols="SHSE.600519",
    frequency="tick",
    count=1,                    # 每次推送 1 条
    fields="last,vol,amt,bid1,ask1",
    on_tick=on_tick
)

# 订阅分钟线
c.subscribe(
    symbols="SHSE.600519",
    frequency="60s",            # 60 秒 K 线
    on_bar=on_bar
)

# 取消订阅
c.unsubscribe("SHSE.600519")
```

### 4. current() - 查询当前快照

```python
# 获取实时行情快照
snapshot = c.current(
    symbol="SHSE.600519",
    fields="last,open,high,low,vol,amt"
)
```

## 股票代码格式

| 市场 | 格式 | 示例 |
|------|------|------|
| 上海 | SHSE.{代码} | SHSE.600519 |
| 深圳 | SZSE.{代码} | SZSE.000001 |
| 北京 | BJSE.{代码} | BJSE.430047 |

## Tick 数据字段

| 字段 | 说明 |
|------|------|
| last | 最新价 |
| vol | 成交量 |
| amt | 成交额 |
| bid1-bid5 | 买一到买五价 |
| ask1-ask5 | 卖一到卖五价 |
| bidvol1-bidvol5 | 买一到买五量 |
| askvol1-askvol5 | 卖一到卖五量 |
| created_at | 时间戳 |

## 频率参数

| 频率 | 说明 |
|------|------|
| tick | 逐笔成交 |
| 1s, 5s, 10s, 15s, 30s | 秒级 K 线 |
| 1m, 5m, 15m, 30m, 60m | 分钟 K 线 |
| 1d | 日线 |
| 1w | 周线 |
| 1M | 月线 |

## 注意事项

1. **需要登录**：使用前必须调用 `c.start()` 登录
2. **需要账号**：需要东方财富量化终端账号（付费）
3. **行情权限**：tick 数据需要相应行情权限
4. **频率限制**：API 有调用频率限制

## 与现有系统集成

EMQuant API 可作为高级数据源，提供：
- 高频 tick 数据（用于高频策略）
- 实时行情推送（用于实盘交易）
- 历史 tick 回放（用于精确回测）

但需要付费账号，建议作为可选数据源。
