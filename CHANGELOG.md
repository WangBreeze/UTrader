# A股量化交易系统 - 开发日志

## 项目概述

基于 C++ 核心引擎 + Python 应用层的 A 股量化交易系统，支持策略回测、模拟交易、实盘交易。

---

## 2026-05-01 开发日志

### 1. WonderTrader 风格架构整合

**新增模块：**

| 模块 | 文件 | 说明 |
|------|------|------|
| 策略上下文 | `backend/app/services/strategy_context.py` | 借鉴 WonderTrader 的 CtaStraBaseCtx 设计 |
| 风险管理 | `backend/app/services/risk_manager.py` | 多级风控体系 |
| 执行管理 | `backend/app/services/execution_manager.py` | M+1+N 架构 |
| 数据管理 | `backend/app/services/data_manager.py` | 数据伺服设计 |
| 策略引擎 | `backend/app/services/strategy_engine.py` | CTA/SEL/HFT 引擎 |

**核心设计模式：**
- 策略上下文模式：每个策略独立上下文
- 信号与执行分离：策略只设目标仓位
- 多级风控体系：资金/仓位/交易风控
- 多引擎架构：CTA/SEL/HFT 引擎

**文档：**
- `docs/wondertrader_integration.md` - 详细架构说明

---

### 2. 账户登录功能

**新增模块：**
- `backend/app/services/auth.py` - 认证服务

**功能特性：**
- SHA256 + 盐值加密
- 会话管理（自动过期清理）
- 记住登录（30天有效期）
- 登出功能
- 用户显示（导航栏）

**默认账户：**
- 用户名: `admin`
- 密码: `admin123`

---

### 3. 导航栏股票搜索增强

**功能特性：**
- 中文名称搜索
- 拼音全拼搜索（如 `pingan` 匹配平安银行）
- 拼音首字母搜索（如 `payh` 匹配平安银行）
- 股票代码搜索

**依赖：**
- `pypinyin` - 拼音转换库

---

### 4. 全量股票支持

**功能特性：**
- 支持 14000+ 只 A 股
- 东方财富/新浪财经 API 获取
- 本地缓存（7天有效）
- 按市场分类统计

**股票列表：**
- 上海主板: 6000 只
- 深圳主板: 4000 只
- 创业板: 2000 只
- 中小板: 1000 只
- 科创板: 1000 只

---

### 5. Tick 级别数据监控

**新增模块：**
- `backend/data_fetcher/tick_fetcher.py` - Tick 数据获取器

**功能特性：**
- 毫秒级实时行情
- 买一/卖一价量
- 数据缓冲区
- 可配置刷新间隔（100ms-2s）
- 支持多股同时监控

**页面：**
- `/tick` - Tick 级别实时行情

---

### 6. 信号监控系统

**新增模块：**
- `backend/app/services/stock_monitor.py` - 股票监控

**功能特性：**
- 多线程并行监控
- 批量处理
- 通知分发（企业微信/飞书/Bark/Telegram）

**页面：**
- `/monitor` - 信号监控

---

### 7. 模拟交易系统

**新增模块：**
- `backend/app/services/paper_trading.py` - 模拟交易

**功能特性：**
- 买入/卖出
- 佣金/印花税计算
- 持仓跟踪
- 交易历史
- 持久化存储

**页面：**
- `/paper` - 模拟交易

---

### 8. 策略参数优化器

**新增模块：**
- `backend/app/services/strategy_optimizer.py` - 策略优化

**功能特性：**
- 网格搜索
- 蒙特卡洛模拟

---

### 9. 自定义指标/策略系统

**新增模块：**
- `backend/app/services/custom_indicators.py` - 自定义指标
- `backend/app/services/custom_strategies.py` - 自定义策略

**功能特性：**
- 8 个内置指标模板
- 6 个内置策略模板
- 代码编辑器
- 测试功能

**页面：**
- `/strategy` - 策略管理

---

### 10. 数据缓存系统

**新增模块：**
- `backend/data_fetcher/data_cache.py` - 数据缓存

**功能特性：**
- Parquet 本地存储
- 自动过期清理
- 多数据源支持

---

## 项目统计

| 类别 | 数量 |
|------|------|
| 源代码文件 | 70+ |
| 代码行数 | 9000+ |
| 测试用例 | 18 |
| 页面数量 | 7 |
| 策略模板 | 6 |
| 指标模板 | 8 |

---

## 技术栈

| 层级 | 技术 |
|------|------|
| 核心引擎 | C++ 20, pybind11 |
| 后端框架 | FastAPI |
| 前端框架 | Dash |
| 数据存储 | DuckDB, Parquet |
| 任务队列 | Celery |
| 数据源 | 新浪财经, akshare |

---

## 页面列表

| 路径 | 页面 | 说明 |
|------|------|------|
| `/` | 回测分析 | 策略回测 |
| `/paper` | 模拟交易 | 模拟交易 |
| `/monitor` | 信号监控 | 实时监控 |
| `/tick` | Tick行情 | Tick级别数据 |
| `/realtime` | 实盘数据 | 实时行情 |
| `/strategy` | 策略管理 | 策略编辑 |
| `/data` | 数据管理 | 数据下载 |

---

## 启动方式

```bash
# 启动所有服务
bash start.sh

# 或分别启动
# 后端
uvicorn backend.app.main:app --port 8000

# 前端
python frontend/dash_app.py
```

---

## 后续计划

1. **性能优化**
   - C++ 核心计算模块优化
   - 内存缓存优化
   - 并发处理优化

2. **功能扩展**
   - 算法交易
   - 多账户执行
   - 实时风控

3. **监控增强**
   - 策略绩效分析
   - 风险预警
   - 实时告警

---

## 更新日志

### 2026-05-01
- [x] WonderTrader 风格架构整合
- [x] 账户登录功能
- [x] 导航栏股票搜索增强（中文/拼音）
- [x] 全量股票支持（14000+）
- [x] Tick级别数据监控
- [x] 信号监控系统
- [x] 模拟交易系统
- [x] 策略参数优化器
- [x] 自定义指标/策略系统
- [x] 数据缓存系统

### 历史版本
- 完成 C++ 核心引擎开发
- 完成 Python 后端框架
- 完成 Dash 前端界面
- 完成策略回测系统
- 完成数据获取系统
