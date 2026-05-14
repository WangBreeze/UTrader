"""全股票监测模块 - 实时监控所有股票，触发策略信号时发送通知

支持多线程批量监控，根据电脑性能自动调整线程数
"""

import time
import json
import threading
import requests
import psutil
from datetime import datetime, timedelta
from typing import Dict, List, Callable, Optional, Any
from dataclasses import dataclass, field, asdict
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import os
import sys

# 添加项目路径
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root / "backend"))
sys.path.insert(0, str(project_root / "cpp_core" / "build"))


@dataclass
class SignalAlert:
    """信号警报"""
    timestamp: str
    symbol: str
    name: str
    strategy: str
    signal: str  # BUY / SELL
    price: float
    reason: str
    notified: bool = False


@dataclass
class MonitorConfig:
    """监控配置"""
    symbols: List[str] = field(default_factory=list)
    strategies: List[str] = field(default_factory=list)
    check_interval: int = 60  # 检查间隔（秒）
    enabled: bool = True
    # 线程配置
    max_workers: int = 0  # 0=自动检测CPU核心数
    batch_size: int = 10  # 每批处理股票数量
    # 通知配置
    webhook_url: str = ""  # 企业微信/钉钉 webhook
    feishu_webhook: str = ""  # 飞书 webhook
    bark_url: str = ""  # iOS Bark 推送
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""


class StockMonitor:
    """股票监控器"""
    
    def __init__(self):
        self.config = MonitorConfig()
        self.alerts: List[SignalAlert] = []
        self.running = False
        self.thread: Optional[threading.Thread] = None
        self.callbacks: List[Callable] = []
        self.data_dir = os.path.join(project_root, "data", "monitor")
        os.makedirs(self.data_dir, exist_ok=True)
        
        # 加载配置
        self._load_config()
        
        # 策略管理器
        self._strategy_manager = None
        self._fetcher = None
    
    @property
    def strategy_manager(self):
        if self._strategy_manager is None:
            from app.services.custom_strategies import get_strategy_manager
            self._strategy_manager = get_strategy_manager()
        return self._strategy_manager
    
    @property
    def fetcher(self):
        if self._fetcher is None:
            from data_fetcher.unified_fetcher import get_fetcher
            self._fetcher = get_fetcher()
        return self._fetcher
    
    def _get_config_path(self) -> str:
        return os.path.join(self.data_dir, "monitor_config.json")
    
    def _get_alerts_path(self) -> str:
        return os.path.join(self.data_dir, "alerts.json")
    
    def _load_config(self):
        """加载配置"""
        path = self._get_config_path()
        if os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                for key, value in data.items():
                    if hasattr(self.config, key):
                        setattr(self.config, key, value)
            except Exception as e:
                print(f"加载监控配置失败: {e}")
    
    def _save_config(self):
        """保存配置"""
        with open(self._get_config_path(), 'w', encoding='utf-8') as f:
            json.dump(asdict(self.config), f, ensure_ascii=False, indent=2)
    
    def _save_alerts(self):
        """保存警报记录"""
        with open(self._get_alerts_path(), 'w', encoding='utf-8') as f:
            json.dump([asdict(a) for a in self.alerts[-1000:]], f, ensure_ascii=False, indent=2)
    
    def update_config(self, **kwargs):
        """更新配置"""
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)
        self._save_config()
    
    def add_symbol(self, symbol: str):
        """添加监控股票"""
        if symbol not in self.config.symbols:
            self.config.symbols.append(symbol)
            self._save_config()
    
    def remove_symbol(self, symbol: str):
        """移除监控股票"""
        if symbol in self.config.symbols:
            self.config.symbols.remove(symbol)
            self._save_config()
    
    def add_strategy(self, strategy_name: str):
        """添加监控策略"""
        if strategy_name not in self.config.strategies:
            self.config.strategies.append(strategy_name)
            self._save_config()
    
    def remove_strategy(self, strategy_name: str):
        """移除监控策略"""
        if strategy_name in self.config.strategies:
            self.config.strategies.remove(strategy_name)
            self._save_config()
    
    def register_callback(self, callback: Callable):
        """注册回调函数"""
        self.callbacks.append(callback)
    
    def _get_max_workers(self) -> int:
        """获取最大线程数（基于CPU性能自动计算）"""
        if self.config.max_workers > 0:
            return self.config.max_workers
        
        # 根据CPU核心数和内存自动计算
        cpu_count = psutil.cpu_count(logical=True)
        memory_gb = psutil.virtual_memory().total / (1024**3)
        
        # 建议：每核心2-4个线程，考虑内存限制
        if memory_gb >= 16:
            workers = min(cpu_count * 3, 32)
        elif memory_gb >= 8:
            workers = min(cpu_count * 2, 16)
        else:
            workers = min(cpu_count, 8)
        
        return max(4, workers)
    
    def check_stock(self, symbol: str) -> List[SignalAlert]:
        """检查单只股票"""
        alerts = []
        
        try:
            # 获取数据
            df = self.fetcher.fetch_daily(symbol, days=100, use_cache=False)
            if df.empty:
                return alerts
            
            from data_fetcher.stock_list import STOCK_LIST
            stock_name = STOCK_LIST.get(symbol, {}).get('name', symbol)
            
            # 获取实时价格
            from data_fetcher.sina_fetcher import SinaDataFetcher
            realtime = SinaDataFetcher.fetch_realtime(symbol)
            current_price = realtime.get('price', df['close'].iloc[-1]) if realtime else df['close'].iloc[-1]
            
            # 检查每个策略
            for strategy_name in self.config.strategies:
                strategy_info = self.strategy_manager.get_strategy(strategy_name)
                if not strategy_info:
                    continue
                
                try:
                    import quant_core
                    
                    # 创建引擎
                    engine = quant_core.BacktestEngine()
                    config = quant_core.BacktestConfig()
                    config.initial_capital = 1000000
                    engine.initialize(config)
                    
                    # 准备数据
                    data = quant_core.DataBundle()
                    data.timestamps = [int(d.timestamp()) for d in df.index]
                    data.opens = df['open'].tolist()
                    data.highs = df['high'].tolist()
                    data.lows = df['low'].tolist()
                    data.closes = df['close'].tolist()
                    data.volumes = df['volume'].tolist()
                    
                    # 配置指标和信号函数
                    signal_fn = self._create_signal_fn(strategy_name, engine, strategy_info)
                    if signal_fn is None:
                        continue
                    
                    engine.set_signal_function(signal_fn)
                    engine.run(data)
                    
                    result = engine.get_result()
                    
                    # 检查最后一笔交易
                    if result.total_trades > 0:
                        trades = engine.get_trades()
                        if trades:
                            last_trade = trades[-1]
                            # 检查是否是今天触发的信号
                            trade_date = datetime.fromtimestamp(last_trade.timestamp)
                            if trade_date.date() == datetime.now().date():
                                alert = SignalAlert(
                                    timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                    symbol=symbol,
                                    name=stock_name,
                                    strategy=strategy_name,
                                    signal="BUY" if last_trade.direction == 1 else "SELL",
                                    price=last_trade.price,
                                    reason=f"{strategy_name}触发信号"
                                )
                                alerts.append(alert)
                
                except Exception as e:
                    print(f"策略 {strategy_name} 检查失败: {e}")
                    continue
        
        except Exception as e:
            print(f"检查股票 {symbol} 失败: {e}")
        
        return alerts
    
    def _create_signal_fn(self, strategy_name: str, engine, strategy_info: dict):
        """创建信号函数"""
        import quant_core
        
        indicators = strategy_info.get('indicators', [])
        for ind in indicators:
            name = ind.get('name', 'SMA')
            period = ind.get('params', {}).get('period', 20)
            engine.add_indicator(name, period)
        
        # 根据策略类型创建信号函数
        if strategy_name == "双均线策略":
            def signal_fn(ctx):
                fast_ma = ctx.get_indicator(0)
                slow_ma = ctx.get_indicator(1)
                if fast_ma > slow_ma:
                    return quant_core.Signal.BUY
                elif fast_ma < slow_ma:
                    return quant_core.Signal.SELL
                return quant_core.Signal.HOLD
            return signal_fn
        
        elif strategy_name == "MACD策略":
            def signal_fn(ctx):
                macd = ctx.get_indicator(0, 0)
                signal = ctx.get_indicator(0, 1)
                if macd > signal:
                    return quant_core.Signal.BUY
                elif macd < signal:
                    return quant_core.Signal.SELL
                return quant_core.Signal.HOLD
            return signal_fn
        
        elif strategy_name == "RSI反转策略":
            def signal_fn(ctx):
                rsi = ctx.get_indicator(0)
                if rsi < 30:
                    return quant_core.Signal.BUY
                elif rsi > 70:
                    return quant_core.Signal.SELL
                return quant_core.Signal.HOLD
            return signal_fn
        
        elif strategy_name == "布林带策略":
            def signal_fn(ctx):
                close = ctx.close
                upper = ctx.get_indicator(0, 1)
                lower = ctx.get_indicator(0, 2)
                if close < lower:
                    return quant_core.Signal.BUY
                elif close > upper:
                    return quant_core.Signal.SELL
                return quant_core.Signal.HOLD
            return signal_fn
        
        elif strategy_name == "KDJ策略":
            def signal_fn(ctx):
                k = ctx.get_indicator(0, 0)
                d = ctx.get_indicator(0, 1)
                if k > d:
                    return quant_core.Signal.BUY
                elif k < d:
                    return quant_core.Signal.SELL
                return quant_core.Signal.HOLD
            return signal_fn
        
        elif strategy_name == "多因子策略":
            def signal_fn(ctx):
                fast_ma = ctx.get_indicator(0)
                slow_ma = ctx.get_indicator(1)
                rsi = ctx.get_indicator(2)
                
                buy_signals = 0
                sell_signals = 0
                
                if fast_ma > slow_ma:
                    buy_signals += 1
                else:
                    sell_signals += 1
                
                if rsi < 40:
                    buy_signals += 1
                elif rsi > 60:
                    sell_signals += 1
                
                if buy_signals > sell_signals:
                    return quant_core.Signal.BUY
                elif sell_signals > buy_signals:
                    return quant_core.Signal.SELL
                return quant_core.Signal.HOLD
            return signal_fn
        
        return None
    
    def check_all(self) -> List[SignalAlert]:
        """检查所有监控股票（多线程批量处理）"""
        all_alerts = []
        
        if not self.config.symbols:
            return all_alerts
        
        max_workers = self._get_max_workers()
        batch_size = self.config.batch_size
        symbols = self.config.symbols.copy()
        
        print(f"[监控] 开始检查 {len(symbols)} 只股票, 线程数: {max_workers}, 批次大小: {batch_size}")
        
        # 分批处理
        for batch_start in range(0, len(symbols), batch_size):
            batch_symbols = symbols[batch_start:batch_start + batch_size]
            
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                # 提交所有任务
                future_to_symbol = {
                    executor.submit(self.check_stock, symbol): symbol
                    for symbol in batch_symbols
                }
                
                # 收集结果
                for future in as_completed(future_to_symbol):
                    symbol = future_to_symbol[future]
                    try:
                        alerts = future.result(timeout=30)
                        if alerts:
                            all_alerts.extend(alerts)
                            print(f"  ✓ {symbol}: 发现 {len(alerts)} 个信号")
                    except Exception as e:
                        print(f"  ✗ {symbol}: 检查失败 - {e}")
            
            # 批次间短暂休息，避免API限流
            if batch_start + batch_size < len(symbols):
                time.sleep(2)
        
        # 保存并通知
        if all_alerts:
            self.alerts.extend(all_alerts)
            self._save_alerts()
            
            for alert in all_alerts:
                self._notify(alert)
                for callback in self.callbacks:
                    try:
                        callback(alert)
                    except:
                        pass
        
        print(f"[监控] 检查完成, 发现 {len(all_alerts)} 个信号")
        return all_alerts
    
    def _notify(self, alert: SignalAlert):
        """发送通知"""
        if alert.notified:
            return
        
        message = self._format_message(alert)
        
        # 企业微信 webhook
        if self.config.webhook_url:
            try:
                requests.post(self.config.webhook_url, json={
                    "msgtype": "markdown",
                    "markdown": {"content": message}
                }, timeout=5)
                alert.notified = True
            except Exception as e:
                print(f"企业微信通知失败: {e}")
        
        # 飞书 webhook
        if self.config.feishu_webhook:
            try:
                requests.post(self.config.feishu_webhook, json={
                    "msg_type": "text",
                    "content": {"text": message}
                }, timeout=5)
                alert.notified = True
            except Exception as e:
                print(f"飞书通知失败: {e}")
        
        # Bark 推送
        if self.config.bark_url:
            try:
                requests.get(f"{self.config.bark_url}/{alert.signal}/{alert.name}({alert.symbol})", 
                           params={"body": message}, timeout=5)
                alert.notified = True
            except Exception as e:
                print(f"Bark通知失败: {e}")
        
        # Telegram
        if self.config.telegram_bot_token and self.config.telegram_chat_id:
            try:
                url = f"https://api.telegram.org/bot{self.config.telegram_bot_token}/sendMessage"
                requests.post(url, json={
                    "chat_id": self.config.telegram_chat_id,
                    "text": message,
                    "parse_mode": "Markdown"
                }, timeout=5)
                alert.notified = True
            except Exception as e:
                print(f"Telegram通知失败: {e}")
    
    def _format_message(self, alert: SignalAlert) -> str:
        """格式化消息"""
        signal_emoji = "🟢" if alert.signal == "BUY" else "🔴"
        signal_text = "买入" if alert.signal == "BUY" else "卖出"
        
        return f"""{signal_emoji} **股票信号提醒**

- **股票**: {alert.name} ({alert.symbol})
- **信号**: {signal_text}
- **价格**: {alert.price:.2f}
- **策略**: {alert.strategy}
- **原因**: {alert.reason}
- **时间**: {alert.timestamp}"""
    
    def start(self):
        """启动监控"""
        if self.running:
            return
        
        self.running = True
        self.thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.thread.start()
        print(f"监控已启动: 监控 {len(self.config.symbols)} 只股票, {len(self.config.strategies)} 个策略")
    
    def stop(self):
        """停止监控"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        print("监控已停止")
    
    def _monitor_loop(self):
        """监控循环"""
        while self.running:
            try:
                now = datetime.now()
                # 只在交易时间检查 (9:30-15:00)
                if now.weekday() < 5 and (
                    (now.hour == 9 and now.minute >= 30) or
                    (10 <= now.hour < 15) or
                    (now.hour == 11 and now.minute <= 30) or
                    (now.hour == 13) or
                    (now.hour == 14) or
                    (now.hour == 15 and now.minute == 0)
                ):
                    print(f"[{now.strftime('%H:%M:%S')}] 开始检查...")
                    alerts = self.check_all()
                    if alerts:
                        print(f"  发现 {len(alerts)} 个信号!")
                    else:
                        print(f"  无新信号")
                
                time.sleep(self.config.check_interval)
            except Exception as e:
                print(f"监控异常: {e}")
                time.sleep(10)
    
    def get_status(self) -> Dict:
        """获取监控状态"""
        max_workers = self._get_max_workers()
        cpu_percent = psutil.cpu_percent(interval=1)
        memory_percent = psutil.virtual_memory().percent
        
        return {
            "running": self.running,
            "symbols": len(self.config.symbols),
            "strategies": len(self.config.strategies),
            "alerts_today": len([a for a in self.alerts 
                               if a.timestamp.startswith(datetime.now().strftime("%Y-%m-%d"))]),
            "total_alerts": len(self.alerts),
            "max_workers": max_workers,
            "batch_size": self.config.batch_size,
            "cpu_percent": cpu_percent,
            "memory_percent": memory_percent,
            "config": asdict(self.config)
        }
    
    def get_recent_alerts(self, limit: int = 50) -> List[Dict]:
        """获取最近的警报"""
        return [asdict(a) for a in self.alerts[-limit:]]


# 全局实例
_monitor = None


def get_monitor() -> StockMonitor:
    global _monitor
    if _monitor is None:
        _monitor = StockMonitor()
    return _monitor


if __name__ == "__main__":
    monitor = get_monitor()
    print(f"监控状态: {monitor.get_status()}")
