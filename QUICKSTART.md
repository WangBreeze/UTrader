# A股量化交易系统 - 快速入门

## 一键启动

```bash
# 1. 首次使用：编译 C++ 核心
bash build_cpp.sh

# 2. 启动系统
bash start.sh

# 3. 选择模式
```

## 启动模式

| 模式 | 端口 | 说明 |
|------|------|------|
| 1 | 8050 | 回测分析界面 |
| 2 | 8051 | 实时交易终端 |
| 3 | 8000 | 后端 API |
| 4 | 全部 | 启动所有服务 |
| 5 | - | 运行回测示例 |
| 6 | - | 运行测试 |

## 功能界面

### 回测分析界面 (http://localhost:8050)

- K线图 + 买卖信号
- 均线/MACD/RSI 叠加
- 净值曲线
- 回撤曲线
- 绩效指标卡片
- 交易记录表格
- 策略参数配置

### 实时交易终端 (http://localhost:8051)

- 账户概览
- 持仓管理
- 下单交易
- 订单记录
- 盈亏分析

### 后端 API (http://localhost:8000)

- RESTful API
- 自动生成文档
- JWT 认证

## 内置策略

| 策略 | 参数 | 说明 |
|------|------|------|
| 双均线策略 | 快线 5, 慢线 20 | 金叉买入，死叉卖出 |
| MACD策略 | 12, 26, 9 | MACD 柱状图信号 |
| RSI反转策略 | 14, 30, 70 | 超卖买入，超买卖出 |

## 回测示例

```bash
source .venv/bin/activate
python examples/run_backtest.py
```

输出：
```
============================================================
回测结果
============================================================
【绩效指标】
  总收益率:          24.06%
  年化收益率:        24.06%
  夏普比率:           1.00
  最大回撤:          10.41%
  胜率:               66.7%
  盈亏比:             4.55
  总交易次数:            6
```

## 添加自定义策略

1. 在 `plugins/strategies/` 创建新文件
2. 继承 `StrategyBase` 类
3. 实现 `configure_indicators` 和 `create_signal_fn`

```python
from backend.services.strategy_base import StrategyBase
import sys
sys.path.insert(0, "cpp_core/build")
import quant_core

class Strategy(StrategyBase):
    name = "我的策略"
    description = "自定义策略描述"
    
    default_params = {"period": 10}
    
    def configure_indicators(self, engine, params):
        engine.add_indicator("SMA", {"period": params["period"]})
    
    def create_signal_fn(self, params):
        def signal_fn(ctx):
            sma = ctx.get_indicator(0)
            if sma != sma:
                return quant_core.Signal.HOLD
            if ctx.get_close() > sma and ctx.position == 0:
                return quant_core.Signal.BUY
            if ctx.get_close() < sma and ctx.position > 0:
                return quant_core.Signal.SELL
            return quant_core.Signal.HOLD
        return signal_fn
```

## 运行测试

```bash
# Python 测试
python -m pytest tests/ -v

# C++ 测试
cd cpp_core/build && ./tests/quant_tests
```

## 目录结构

```
trader/
├── cpp_core/           # C++ 核心
├── backend/            # FastAPI 后端
├── frontend/           # Dash 可视化
│   ├── dash_app.py    # 回测界面
│   └── trading_app.py # 交易终端
├── plugins/strategies/ # 策略插件
├── tests/              # 测试
├── examples/           # 示例
└── data/               # 数据
```

## 常见问题

### Q: C++ 模块未编译？
```bash
bash build_cpp.sh
```

### Q: 如何使用真实数据？
界面会自动尝试使用 akshare 获取 A 股数据。需要联网。

### Q: 如何修改回测参数？
在左侧边栏修改参数，点击「运行回测」。

### Q: 如何重置交易账户？
在交易终端点击「重置账户」或调用 API：
```bash
curl -X POST http://localhost:8000/api/trading/reset
```
