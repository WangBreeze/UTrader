"""模拟券商测试"""

import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import pytest
# 导入需要调整路径
sys.path.insert(0, str(project_root / "backend"))
from app.services.sim_broker import SimBroker, OrderSide, OrderStatus


@pytest.fixture
def broker():
    """创建模拟券商实例"""
    b = SimBroker(initial_capital=1000000)
    b.login()
    return b


class TestSimBroker:
    """模拟券商测试"""
    
    def test_initial_account(self, broker):
        """测试初始账户"""
        account = broker.get_account()
        
        assert account.cash == 1000000
        assert account.total_value == 1000000
        assert len(account.positions) == 0
        assert len(account.orders) == 0
    
    def test_buy_order(self, broker):
        """测试买入订单"""
        broker.set_price("000001", 10.0)
        
        order = broker.place_order(
            symbol="000001",
            side=OrderSide.BUY,
            quantity=1000,
            price=10.0
        )
        
        assert order.status == OrderStatus.FILLED
        assert order.filled_quantity == 1000
        assert order.filled_price > 10.0  # 含滑点
        
        # 检查持仓
        positions = broker.get_positions()
        assert len(positions) == 1
        assert positions[0].symbol == "000001"
        assert positions[0].quantity == 1000
        
        # 检查资金
        account = broker.get_account()
        assert account.cash < 1000000
    
    def test_sell_order(self, broker):
        """测试卖出订单"""
        broker.set_price("000001", 10.0)
        
        # 买入
        broker.place_order("000001", OrderSide.BUY, 1000, 10.0)
        
        # 卖出
        order = broker.place_order("000001", OrderSide.SELL, 1000, 11.0)
        
        assert order.status == OrderStatus.FILLED
        assert order.filled_quantity == 1000
        
        # 检查持仓
        positions = broker.get_positions()
        assert len(positions) == 0
        
        # 检查资金（应该盈利）
        account = broker.get_account()
        assert account.cash > 1000000  # 考虑佣金
    
    def test_insufficient_funds(self, broker):
        """测试资金不足"""
        broker.set_price("000001", 100.0)
        
        # 尝试买入超过资金的股票
        order = broker.place_order(
            symbol="000001",
            side=OrderSide.BUY,
            quantity=1000000,  # 需要1亿
            price=100.0
        )
        
        assert order.status == OrderStatus.REJECTED
    
    def test_insufficient_position(self, broker):
        """测试持仓不足"""
        broker.set_price("000001", 10.0)
        
        # 尝试卖出没有的股票
        order = broker.place_order(
            symbol="000001",
            side=OrderSide.SELL,
            quantity=1000,
            price=10.0
        )
        
        assert order.status == OrderStatus.REJECTED
    
    def test_pnl_summary(self, broker):
        """测试盈亏汇总"""
        broker.set_price("000001", 10.0)
        
        # 买入
        broker.place_order("000001", OrderSide.BUY, 1000, 10.0)
        
        # 更新价格
        broker.set_price("000001", 12.0)
        
        pnl = broker.get_pnl_summary()
        
        assert pnl["initial_capital"] == 1000000
        assert pnl["current_value"] > 1000000  # 浮动盈利
        assert pnl["unrealized_pnl"] > 0
    
    def test_multiple_positions(self, broker):
        """测试多只股票持仓"""
        broker.set_price("000001", 10.0)
        broker.set_price("600519", 100.0)
        
        # 买入两只股票
        broker.place_order("000001", OrderSide.BUY, 1000, 10.0)
        broker.place_order("600519", OrderSide.BUY, 100, 100.0)
        
        positions = broker.get_positions()
        assert len(positions) == 2
    
    def test_reset(self, broker):
        """测试重置账户"""
        broker.set_price("000001", 10.0)
        broker.place_order("000001", OrderSide.BUY, 1000, 10.0)
        
        broker.reset()
        
        account = broker.get_account()
        assert account.cash == 1000000
        assert len(account.positions) == 0
        assert len(account.orders) == 0
    
    def test_trade_history(self, broker):
        """测试交易历史"""
        broker.set_price("000001", 10.0)
        
        broker.place_order("000001", OrderSide.BUY, 1000, 10.0)
        broker.place_order("000001", OrderSide.SELL, 500, 11.0)
        
        history = broker.get_trade_history()
        assert len(history) == 2
        assert history[0]["side"] == "BUY"
        assert history[1]["side"] == "SELL"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
