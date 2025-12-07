"""
盘口深度信号生成器
Orderbook Signal Generator

盘口反映即时的买卖力量：
- 大单堆积 = 支撑/阻力
- 大单撤除 = 支撑/阻力失效
- 买卖比失衡 = 短期方向

盘口变化速度快，需要高频监控
"""

from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

import sys
sys.path.append('..')
from config import config


class OrderbookLevel(Enum):
    """盘口信号等级"""
    STRONG_BID = "BOOK_STRONG_BID"           # 买盘强势
    MODERATE_BID = "BOOK_MODERATE_BID"       # 买盘略强
    BALANCED = "BOOK_BALANCED"               # 买卖平衡
    MODERATE_ASK = "BOOK_MODERATE_ASK"       # 卖盘略强
    STRONG_ASK = "BOOK_STRONG_ASK"           # 卖盘强势


class SupportResistance(Enum):
    """支撑阻力状态"""
    TRUE_SUPPORT = "BOOK_TRUE_SUPPORT"        # 真实支撑（大单护盘）
    SUPPORT_DROP = "BOOK_SUPPORT_DROP"        # 支撑位挂单撤掉
    TRUE_RESIST = "BOOK_TRUE_RESIST"          # 真实阻力（大单压盘）
    RESIST_BREAK_READY = "BOOK_RESIST_BREAK"  # 阻力位真空，突破在即
    NORMAL = "BOOK_NORMAL"                     # 正常


@dataclass
class OrderbookSignalResult:
    """盘口信号结果"""
    level: OrderbookLevel
    support_resist: SupportResistance
    
    bid_ask_ratio: float     # 买卖比
    total_bid_qty: float     # 总买量
    total_ask_qty: float     # 总卖量
    spread: float            # 买卖价差
    
    top_bid: Tuple[float, float]  # (价格, 数量)
    top_ask: Tuple[float, float]
    
    description: str
    action_hint: str
    
    # 大单检测
    large_bid_levels: List[Tuple[float, float]]  # 大买单
    large_ask_levels: List[Tuple[float, float]]  # 大卖单


class OrderbookSignal:
    """
    盘口信号生成器
    
    核心规则：
    1. 买卖比信号:
       - ratio > 1.5: 买盘强势
       - ratio < 0.67: 卖盘强势
    
    2. 支撑/阻力检测:
       - 支撑位挂单撤掉 > 70%: SUPPORT_DROP
       - 阻力位网格卖单消失 + 真空: RESIST_BREAK_READY
       - 明显网格护盘/压盘: TRUE_SUPPORT / TRUE_RESIST
    
    3. 大单检测:
       - 某一价位挂单量 > 平均挂单量 * 3
    """
    
    def __init__(self):
        self.thresholds = config.orderbook
    
    def analyze(
        self,
        bids: List[Tuple[float, float]],
        asks: List[Tuple[float, float]],
        previous_bids: Optional[List[Tuple[float, float]]] = None,
        previous_asks: Optional[List[Tuple[float, float]]] = None
    ) -> OrderbookSignalResult:
        """
        分析盘口并生成信号
        
        Args:
            bids: 买单 [(价格, 数量), ...] 按价格降序
            asks: 卖单 [(价格, 数量), ...] 按价格升序
            previous_bids: 上一次的买单（用于检测撤单）
            previous_asks: 上一次的卖单
        
        Returns:
            OrderbookSignalResult
        """
        if not bids or not asks:
            raise ValueError("Empty orderbook")
        
        # 基础计算
        total_bid = sum(qty for _, qty in bids)
        total_ask = sum(qty for _, qty in asks)
        ratio = total_bid / total_ask if total_ask > 0 else 0
        spread = asks[0][0] - bids[0][0]
        
        # 分析买卖力量
        level = self._analyze_level(ratio)
        
        # 检测大单
        large_bids = self._detect_large_orders(bids)
        large_asks = self._detect_large_orders(asks)
        
        # 分析支撑阻力
        support_resist = self._analyze_support_resistance(
            bids, asks, previous_bids, previous_asks, large_bids, large_asks
        )
        
        # 生成描述
        description, action_hint = self._generate_summary(
            level, support_resist, ratio, large_bids, large_asks
        )
        
        return OrderbookSignalResult(
            level=level,
            support_resist=support_resist,
            bid_ask_ratio=ratio,
            total_bid_qty=total_bid,
            total_ask_qty=total_ask,
            spread=spread,
            top_bid=bids[0],
            top_ask=asks[0],
            description=description,
            action_hint=action_hint,
            large_bid_levels=large_bids,
            large_ask_levels=large_asks
        )
    
    def _analyze_level(self, ratio: float) -> OrderbookLevel:
        """分析买卖力量等级"""
        if ratio >= 2.0:
            return OrderbookLevel.STRONG_BID
        elif ratio >= 1.3:
            return OrderbookLevel.MODERATE_BID
        elif ratio >= 0.77:
            return OrderbookLevel.BALANCED
        elif ratio >= 0.5:
            return OrderbookLevel.MODERATE_ASK
        else:
            return OrderbookLevel.STRONG_ASK
    
    def _detect_large_orders(
        self, 
        orders: List[Tuple[float, float]]
    ) -> List[Tuple[float, float]]:
        """检测大单"""
        if len(orders) < 3:
            return []
        
        # 计算平均挂单量
        avg_qty = sum(qty for _, qty in orders) / len(orders)
        threshold = avg_qty * 3  # 大于平均的3倍视为大单
        
        return [(price, qty) for price, qty in orders if qty > threshold]
    
    def _analyze_support_resistance(
        self,
        bids: List[Tuple[float, float]],
        asks: List[Tuple[float, float]],
        prev_bids: Optional[List[Tuple[float, float]]],
        prev_asks: Optional[List[Tuple[float, float]]],
        large_bids: List[Tuple[float, float]],
        large_asks: List[Tuple[float, float]]
    ) -> SupportResistance:
        """分析支撑阻力状态"""
        
        # 检测支撑位撤单
        if prev_bids:
            support_drop = self._check_order_drop(prev_bids[:5], bids)
            if support_drop > self.thresholds.support_drop_pct:
                return SupportResistance.SUPPORT_DROP
        
        # 检测阻力位真空
        if prev_asks:
            resist_drop = self._check_order_drop(prev_asks[:5], asks)
            if resist_drop > 0.8:  # 阻力位挂单消失80%以上
                return SupportResistance.RESIST_BREAK_READY
        
        # 检测真实支撑（大单护盘）
        if large_bids and len(large_bids) >= 2:
            return SupportResistance.TRUE_SUPPORT
        
        # 检测真实阻力（大单压盘）
        if large_asks and len(large_asks) >= 2:
            return SupportResistance.TRUE_RESIST
        
        return SupportResistance.NORMAL
    
    def _check_order_drop(
        self,
        prev_orders: List[Tuple[float, float]],
        current_orders: List[Tuple[float, float]]
    ) -> float:
        """检查挂单撤除比例"""
        if not prev_orders:
            return 0
        
        prev_total = sum(qty for _, qty in prev_orders)
        if prev_total == 0:
            return 0
        
        # 找到相同价位的当前挂单
        current_dict = {price: qty for price, qty in current_orders}
        current_total = sum(
            current_dict.get(price, 0) 
            for price, _ in prev_orders
        )
        
        drop_ratio = 1 - (current_total / prev_total)
        return max(0, drop_ratio)
    
    def _generate_summary(
        self,
        level: OrderbookLevel,
        support_resist: SupportResistance,
        ratio: float,
        large_bids: List[Tuple[float, float]],
        large_asks: List[Tuple[float, float]]
    ) -> Tuple[str, str]:
        """生成描述和建议"""
        
        parts = []
        action = ""
        
        # 买卖力量描述
        if level == OrderbookLevel.STRONG_BID:
            parts.append(f"🟢 买盘强势 (比率{ratio:.2f})")
            action = "买方占优，看涨"
        elif level == OrderbookLevel.STRONG_ASK:
            parts.append(f"🔴 卖盘强势 (比率{ratio:.2f})")
            action = "卖方占优，看跌"
        else:
            parts.append(f"⚪ 买卖{ratio:.2f}")
            action = "观望"
        
        # 支撑阻力描述
        if support_resist == SupportResistance.SUPPORT_DROP:
            parts.append("⚠️ 支撑位挂单撤掉")
            action = "支撑失效，注意下跌风险"
        elif support_resist == SupportResistance.RESIST_BREAK_READY:
            parts.append("🚀 阻力位真空")
            action = "可能突破，准备追涨"
        elif support_resist == SupportResistance.TRUE_SUPPORT:
            parts.append(f"🛡️ 有{len(large_bids)}个大单支撑")
            action = "支撑有效"
        elif support_resist == SupportResistance.TRUE_RESIST:
            parts.append(f"🧱 有{len(large_asks)}个大单压制")
            action = "阻力明显"
        
        description = " | ".join(parts)
        return description, action
    
    def track_changes(
        self,
        current: Dict,
        previous: Dict,
        time_diff_seconds: float = 30
    ) -> Dict:
        """
        追踪盘口变化
        
        Args:
            current: 当前盘口数据
            previous: 上一次盘口数据
            time_diff_seconds: 时间差（秒）
        
        Returns:
            变化分析
        """
        curr_ratio = current.get("bid_ask_ratio", 1)
        prev_ratio = previous.get("bid_ask_ratio", 1)
        
        ratio_change = (curr_ratio - prev_ratio) / prev_ratio if prev_ratio > 0 else 0
        
        curr_bid = current.get("total_bid_qty", 0)
        prev_bid = previous.get("total_bid_qty", 0)
        bid_change = (curr_bid - prev_bid) / prev_bid if prev_bid > 0 else 0
        
        curr_ask = current.get("total_ask_qty", 0)
        prev_ask = previous.get("total_ask_qty", 0)
        ask_change = (curr_ask - prev_ask) / prev_ask if prev_ask > 0 else 0
        
        # 判断异常变化
        alert = None
        if abs(ratio_change) > 0.3:  # 买卖比变化超过30%
            if ratio_change > 0:
                alert = "买盘突然增强"
            else:
                alert = "卖盘突然增强"
        elif abs(bid_change) > 0.5:  # 买盘变化超过50%
            if bid_change < 0:
                alert = "买盘大幅撤单"
        elif abs(ask_change) > 0.5:  # 卖盘变化超过50%
            if ask_change < 0:
                alert = "卖盘大幅撤单"
        
        return {
            "ratio_change": ratio_change,
            "bid_change": bid_change,
            "ask_change": ask_change,
            "alert": alert
        }


# 测试代码
def test():
    signal_gen = OrderbookSignal()
    
    print("=== Orderbook Signal Tests ===\n")
    
    # 模拟盘口数据
    bids = [
        (50000, 10), (49990, 8), (49980, 15),
        (49970, 5), (49960, 20), (49950, 50),  # 大单
    ]
    asks = [
        (50010, 8), (50020, 5), (50030, 12),
        (50040, 7), (50050, 6), (50060, 100),  # 大单
    ]
    
    result = signal_gen.analyze(bids, asks)
    
    print(f"Bid/Ask Ratio: {result.bid_ask_ratio:.2f}")
    print(f"Level: {result.level.value}")
    print(f"Support/Resist: {result.support_resist.value}")
    print(f"Spread: {result.spread}")
    print(f"Top Bid: {result.top_bid}")
    print(f"Top Ask: {result.top_ask}")
    print(f"Large Bids: {result.large_bid_levels}")
    print(f"Large Asks: {result.large_ask_levels}")
    print(f"Description: {result.description}")
    print(f"Action: {result.action_hint}")
    
    # 测试支撑位撤单
    print("\n=== Support Drop Test ===")
    new_bids = [
        (50000, 2), (49990, 1), (49980, 3),  # 大幅减少
        (49970, 1), (49960, 2), (49950, 5),
    ]
    result2 = signal_gen.analyze(new_bids, asks, bids, asks)
    print(f"Support/Resist: {result2.support_resist.value}")
    print(f"Description: {result2.description}")


if __name__ == "__main__":
    test()

