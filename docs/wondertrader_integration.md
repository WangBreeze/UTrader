# WonderTrader 风格架构整合

本项目整合了 WonderTrader 的优秀设计模式，包括：

## 核心设计模式

### 1. 策略上下文模式 (Strategy Context)

借鉴 WonderTrader 的 `CtaStraBaseCtx` 设计，每个策略都有独立的上下文：

```python
class StraBaseCtx:
    """策略基类上下文"""
    
    def stra_get_position(self, code, is_long=True):
        """获取持仓"""
    
    def stra_set_position(self, code, qty, user_tag=""):
        """设置目标仓位（核心接口）"""
    
    def stra_get_price(self, code):
        """获取最新价格"""
    
    def stra_get_bars(self, code, period, count):
        """获取K线数据"""
```

**三种策略上下文：**
- `CtaStraCtx` - CTA策略上下文（同步，K线驱动）
- `SelStraCtx` - 选股策略上下文（异步，时间驱动）
- `HftStraCtx` - 高频策略上下文（事件驱动，Tick触发）

### 2. 信号与执行分离 (Signal-Execution Separation)

借鉴 WonderTrader 的信号执行分离设计：

```
策略 -> 目标仓位 -> 执行管理器 -> 交易接口
```

**优势：**
- 策略只关心目标仓位，不关心执行细节
- 可以合并多个策略的仓位，避免自成交
- 支持多账户并发执行

### 3. 多级风控体系 (Risk Management)

借鉴 WonderTrader 的多级风控设计：

```python
class RiskManager:
    """风险管理器"""
    
    # 资金风控
    - 最大回撤限制
    - 日亏损限额
    - 总亏损限额
    
    # 仓位风控
    - 最大仓位比例
    - 单只股票仓位限制
    
    # 交易风控
    - 最大日交易次数
    - 下单频率限制
    - 撤单比例限制
```

### 4. 多引擎架构 (Multi-Engine Architecture)

借鉴 WonderTrader 的多引擎设计：

```python
class EngineType(Enum):
    CTA = "cta"  # 同步策略引擎
    SEL = "sel"  # 异步策略引擎
    HFT = "hft"  # 高频策略引擎
```

**引擎特点：**
- **CTA引擎**：同步，K线驱动，适合单标的择时
- **SEL引擎**：异步，时间驱动，适合多因子选股
- **HFT引擎**：事件驱动，Tick触发，适合高频交易

### 5. 数据伺服架构 (Data Service)

借鉴 WonderTrader 的数据伺服设计：

```python
class DataManager:
    """数据管理器"""
    
    # 内存缓存
    - Tick缓冲区
    - K线缓冲区
    
    # 订阅机制
    - Tick订阅
    - K线订阅
    
    # K线生成
    - 从Tick生成K线
```

## 文件结构

```
backend/app/services/
├── strategy_context.py    # 策略上下文
├── risk_manager.py        # 风险管理
├── execution_manager.py   # 执行管理
├── data_manager.py        # 数据管理
└── strategy_engine.py     # 策略引擎

plugins/strategies/
└── wondertrader_example.py  # 策略示例
```

## 使用示例

### 1. 创建引擎

```python
from backend.app.services.strategy_engine import EngineManager, EngineType

# 创建引擎管理器
manager = EngineManager()

# 创建CTA引擎
cta = manager.create_engine("cta_1", EngineType.CTA)
```

### 2. 添加策略

```python
from plugins.strategies.wondertrader_example import DualThrustStrategy

# 添加策略
ctx = cta.add_strategy("dual_thrust", DualThrustStrategy, {
    'period': 'd',
    'lookback': 4,
    'k1': 0.5,
    'k2': 0.5
})
```

### 3. 启动引擎

```python
# 启动所有引擎
manager.start_all()

# 处理数据
from backend.app.services.data_manager import TickData, BarData

# 模拟Tick数据
tick = TickData(
    code="000001",
    name="平安银行",
    price=11.50,
    # ... 其他字段
)

# 数据会自动分发到所有策略
data_manager.on_tick(tick)
```

### 4. 风险控制

```python
from backend.app.services.risk_manager import get_risk_manager

# 获取风险管理器
risk_mgr = get_risk_manager()

# 设置初始资金
risk_mgr.set_capital(1000000)

# 注册风险事件回调
def on_risk_event(event):
    print(f"风险事件: {event.message}")

risk_mgr.register_callback(on_risk_event)
```

## 策略开发指南

### CTA策略模板

```python
class MyCtaStrategy:
    def __init__(self, ctx: CtaStraCtx, **params):
        self._ctx = ctx
        # 初始化参数
    
    def on_init(self):
        """策略初始化"""
        # 加载历史数据
        pass
    
    def on_bar(self, code: str, period: str, bar: BarData):
        """K线回调"""
        # 计算指标
        # 生成信号
        self._ctx.stra_set_position(code, target_qty, "信号标签")
```

### 选股策略模板

```python
class MySelStrategy:
    def __init__(self, ctx: SelStraCtx, **params):
        self._ctx = ctx
    
    def on_schedule(self, cur_date: str, cur_time: str):
        """定时调度"""
        # 获取所有股票
        codes = self._ctx.stra_get_all_codes()
        
        # 计算因子
        # 筛选股票
        # 设置目标仓位
```

### 高频策略模板

```python
class MyHftStrategy:
    def __init__(self, ctx: HftStraCtx, **params):
        self._ctx = ctx
    
    def on_tick(self, code: str, tick: TickData):
        """Tick回调"""
        # 计算信号
        # 直接下单
        self._ctx.stra_buy(code, price, qty)
```

## 与 WonderTrader 的对比

| 特性 | WonderTrader | 本项目 |
|------|--------------|--------|
| 核心语言 | C++ | Python |
| 策略语言 | C++/Python | Python |
| 引擎类型 | CTA/SEL/HFT/UFT | CTA/SEL/HFT |
| 风控体系 | 多级风控 | 多级风控 |
| 数据服务 | 本地数据伺服 | 内存缓存 |
| 执行架构 | M+1+N | 策略-执行分离 |

## 后续优化方向

1. **性能优化**
   - 引入C++核心计算模块
   - 使用mmap文件存储数据
   - 实现零拷贝数据访问

2. **功能扩展**
   - 添加UFT引擎
   - 支持算法交易
   - 实现多账户执行

3. **监控增强**
   - 实时策略监控
   - 绩效分析报告
   - 风险预警系统

## 参考资料

- [WonderTrader GitHub](https://github.com/wondertrader/wondertrader)
- [WonderTrader 文档](https://docs.wondertrader.org/)
- [wtpy Python接口](https://github.com/wondertrader/wtpy)
