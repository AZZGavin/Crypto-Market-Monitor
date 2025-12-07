"""
未平仓合约（OI）信号生成器
Open Interest Signal Generator

OI 反映市场的杠杆规模：
- OI 上升 + 价格上升 = 趋势健康
- OI 上升 + 价格下跌 = 空头建仓
- OI 下降 + 价格下跌 = 多头平仓
- OI 下降 + 价格上升 = 空头平仓（逼空）

极端OI变化往往预示着大波动
"""

from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

import sys
sys.path.append('..')
from config import config


class OIBase(Enum):
    """OI基础变化"""
    SPIKE_UP = "OI_SPIKE_UP"        # 单日暴涨 >= 15%
    SPIKE_DOWN = "OI_SPIKE_DOWN"    # 单日暴跌 <= -12%
    NORMAL = "OI_NORMAL"            # 正常变化


class OIStructure(Enum):
    """OI结构形态"""
    DEATH_TRIPLE = "OI_DEATH_TRIPLE"   # 连续三天创新高（死亡三连）
    NEW_HIGH = "OI_NEW_HIGH"           # 创历史新高
    NO_EXTREME = "OI_NO_EXTREME"       # 无极端


class OITrend(Enum):
    """OI与价格联合趋势"""
    CLEAN_UPTREND = "OI_PRICE_CLEAN_UPTREND"    # 价格+OI双创新高，干净趋势
    TOPPING = "OI_PRICE_TOPPING"                 # 价格新高但OI回落，顶部信号
    V_REVERSAL = "OI_PRICE_V_REVERSAL"          # 价格暴跌但OI暴涨，V反信号
    BOTTOM_BUILDING = "OI_PRICE_BOTTOM"          # 价格低位OI增加，底部建仓
    NEUTRAL = "OI_PRICE_NEUTRAL"                 # 中性


@dataclass
class OISignalResult:
    """OI信号结果"""
    base: OIBase
    structure: OIStructure
    trend: OITrend
    
    change_pct: float
    oi_current: float
    oi_max_hist: float
    price_current: float
    
    description: str
    action_hint: str
    risk_level: int


class OISignal:
    """
    OI信号生成器
    
    信号逻辑：
    1. 基础变化（Base）：单日变化幅度
       - SPIKE_UP: >= 15% 暴涨
       - SPIKE_DOWN: <= -12% 暴跌
       - NORMAL: 正常
    
    2. 结构形态（Structure）：历史对比
       - DEATH_TRIPLE: 连续3天OI创新高
       - NEW_HIGH: OI创历史新高
       - NO_EXTREME: 无极端
    
    3. 价格趋势（Trend）：OI与价格联动
       - CLEAN_UPTREND: 价格+OI双新高，趋势健康
       - TOPPING: 价格新高但OI回落，顶部
       - V_REVERSAL: 暴跌+OI暴涨，V反
       - NEUTRAL: 中性
    """
    
    def __init__(self):
        self.thresholds = config.oi
    
    def analyze(
        self, 
        oi_series: List[float],
        price_series: List[float]
    ) -> OISignalResult:
        """
        分析OI并生成信号
        
        Args:
            oi_series: OI数据列表，最新的在最后 [..., yesterday, today]
            price_series: 价格数据列表，与OI对应
        
        Returns:
            OISignalResult
        """
        if len(oi_series) < 3 or len(price_series) < 3:
            raise ValueError("Need at least 3 data points")
        
        today_oi = oi_series[-1]
        yesterday_oi = oi_series[-2]
        max_hist_oi = max(oi_series[:-1])
        
        today_price = price_series[-1]
        max_hist_price = max(price_series[:-1])
        yesterday_price = price_series[-2]
        
        # 计算变化率
        change_pct = (today_oi - yesterday_oi) / yesterday_oi if yesterday_oi > 0 else 0
        
        # 1. 基础变化信号
        base, base_desc = self._analyze_base(change_pct)
        
        # 2. 结构形态信号
        structure, struct_desc = self._analyze_structure(oi_series, max_hist_oi)
        
        # 3. 价格趋势信号
        trend, trend_desc = self._analyze_trend(
            oi_series, price_series, 
            today_oi, max_hist_oi,
            today_price, max_hist_price, yesterday_price,
            change_pct
        )
        
        # 综合描述和行动建议
        description, action_hint, risk_level = self._generate_summary(
            base, structure, trend
        )
        
        return OISignalResult(
            base=base,
            structure=structure,
            trend=trend,
            change_pct=change_pct,
            oi_current=today_oi,
            oi_max_hist=max_hist_oi,
            price_current=today_price,
            description=description,
            action_hint=action_hint,
            risk_level=risk_level
        )
    
    def _analyze_base(self, change_pct: float) -> Tuple[OIBase, str]:
        """分析基础变化"""
        if change_pct >= self.thresholds.spike_up_pct:
            return OIBase.SPIKE_UP, f"OI暴涨 {change_pct*100:.1f}%"
        elif change_pct <= self.thresholds.spike_down_pct:
            return OIBase.SPIKE_DOWN, f"OI暴跌 {change_pct*100:.1f}%"
        else:
            return OIBase.NORMAL, f"OI变化 {change_pct*100:.1f}%"
    
    def _analyze_structure(
        self, 
        oi_series: List[float],
        max_hist_oi: float
    ) -> Tuple[OIStructure, str]:
        """分析结构形态"""
        today_oi = oi_series[-1]
        
        # 检查连续三天新高
        if len(oi_series) >= 3:
            last3 = oi_series[-3:]
            # 排除最后3天的历史最大值
            hist_max_before_3 = max(oi_series[:-3]) if len(oi_series) > 3 else 0
            
            three_high = (
                len(oi_series) > 3 and
                last3[0] >= hist_max_before_3 and
                last3[1] >= last3[0] and
                last3[2] >= last3[1]
            )
            
            if three_high:
                return OIStructure.DEATH_TRIPLE, "⚠️ OI死亡三连（连续3天创新高）"
        
        # 检查单日新高
        if today_oi > max_hist_oi:
            return OIStructure.NEW_HIGH, "OI创历史新高"
        
        return OIStructure.NO_EXTREME, "OI结构正常"
    
    def _analyze_trend(
        self,
        oi_series: List[float],
        price_series: List[float],
        today_oi: float,
        max_hist_oi: float,
        today_price: float,
        max_hist_price: float,
        yesterday_price: float,
        change_pct: float
    ) -> Tuple[OITrend, str]:
        """分析价格趋势"""
        
        # 价格是否创新高
        price_new_high = today_price >= max_hist_price * self.thresholds.price_new_high_tolerance
        
        # 价格是否暴跌
        price_dump = today_price < yesterday_price * self.thresholds.price_dump_pct
        
        # OI是否创新高
        oi_new_high = today_oi > max_hist_oi
        
        # 判断趋势
        if price_new_high and oi_new_high:
            return OITrend.CLEAN_UPTREND, "🟢 价格+OI双新高，趋势健康"
        
        elif price_new_high and change_pct < 0:
            return OITrend.TOPPING, "🔴 价格新高但OI回落，顶部信号"
        
        elif price_dump and change_pct >= self.thresholds.spike_up_pct:
            return OITrend.V_REVERSAL, "🟡 价格暴跌+OI暴涨，可能V反"
        
        elif not price_new_high and price_series[-1] < price_series[-3] and change_pct > 0:
            return OITrend.BOTTOM_BUILDING, "🔵 价格低位+OI增加，底部建仓"
        
        else:
            return OITrend.NEUTRAL, "⚪ OI与价格趋势中性"
    
    def _generate_summary(
        self,
        base: OIBase,
        structure: OIStructure,
        trend: OITrend
    ) -> Tuple[str, str, int]:
        """生成综合描述"""
        
        descriptions = []
        risk_level = 2  # 默认风险
        
        # 基础变化描述
        if base == OIBase.SPIKE_UP:
            descriptions.append("OI单日暴涨")
            risk_level = max(risk_level, 3)
        elif base == OIBase.SPIKE_DOWN:
            descriptions.append("OI单日暴跌（大规模平仓）")
            risk_level = max(risk_level, 4)
        
        # 结构描述
        if structure == OIStructure.DEATH_TRIPLE:
            descriptions.append("连续3天创新高")
            risk_level = 5
        elif structure == OIStructure.NEW_HIGH:
            descriptions.append("创历史新高")
            risk_level = max(risk_level, 4)
        
        # 趋势描述
        if trend == OITrend.CLEAN_UPTREND:
            action_hint = "趋势健康，可维持多头"
            risk_level = min(risk_level, 2)
        elif trend == OITrend.TOPPING:
            action_hint = "顶部信号，考虑减仓"
            risk_level = 5
        elif trend == OITrend.V_REVERSAL:
            action_hint = "V反信号，观察后可抄底"
            risk_level = max(risk_level, 3)
        elif trend == OITrend.BOTTOM_BUILDING:
            action_hint = "底部建仓迹象，可逐步买入"
            risk_level = max(risk_level, 2)
        else:
            action_hint = "继续观察"
        
        description = " | ".join(descriptions) if descriptions else "OI正常"
        
        return description, action_hint, risk_level


def oi_signal(oi_series: List[float], price_series: List[float]) -> Dict:
    """
    快速获取OI信号
    
    Args:
        oi_series: OI数据列表，最新的在最后
        price_series: 价格数据列表，与OI对应
    
    Returns:
        信号字典
    """
    result = OISignal().analyze(oi_series, price_series)
    return {
        "base": result.base.value,
        "structure": result.structure.value,
        "trend": result.trend.value
    }


# 测试代码
def test():
    signal_gen = OISignal()
    
    print("=== OI Signal Tests ===\n")
    
    # 测试场景1: 干净上升趋势
    print("Scenario 1: Clean Uptrend")
    oi1 = [100, 105, 110, 115, 120, 125, 130]  # 持续上升
    price1 = [40000, 41000, 42000, 43000, 44000, 45000, 46000]  # 价格也上升
    result1 = signal_gen.analyze(oi1, price1)
    print(f"  Base: {result1.base.value}")
    print(f"  Structure: {result1.structure.value}")
    print(f"  Trend: {result1.trend.value}")
    print(f"  Description: {result1.description}")
    print(f"  Action: {result1.action_hint}")
    print()
    
    # 测试场景2: 顶部信号
    print("Scenario 2: Topping")
    oi2 = [100, 110, 120, 130, 128, 125, 120]  # OI回落
    price2 = [40000, 42000, 44000, 46000, 47000, 48000, 49000]  # 价格继续创新高
    result2 = signal_gen.analyze(oi2, price2)
    print(f"  Base: {result2.base.value}")
    print(f"  Structure: {result2.structure.value}")
    print(f"  Trend: {result2.trend.value}")
    print(f"  Description: {result2.description}")
    print(f"  Action: {result2.action_hint}")
    print()
    
    # 测试场景3: OI暴涨（可能的V反）
    print("Scenario 3: V Reversal")
    oi3 = [100, 105, 110, 108, 106, 100, 120]  # 暴涨20%
    price3 = [45000, 46000, 47000, 46000, 44000, 43000, 41000]  # 价格下跌
    result3 = signal_gen.analyze(oi3, price3)
    print(f"  Base: {result3.base.value}")
    print(f"  Structure: {result3.structure.value}")
    print(f"  Trend: {result3.trend.value}")
    print(f"  Change: {result3.change_pct*100:.1f}%")
    print(f"  Description: {result3.description}")
    print(f"  Action: {result3.action_hint}")
    print()
    
    # 测试场景4: 死亡三连
    print("Scenario 4: Death Triple")
    oi4 = [100, 102, 101, 105, 110, 115, 120]  # 连续3天创新高
    price4 = [40000, 41000, 40500, 42000, 43000, 44000, 45000]
    result4 = signal_gen.analyze(oi4, price4)
    print(f"  Base: {result4.base.value}")
    print(f"  Structure: {result4.structure.value}")
    print(f"  Trend: {result4.trend.value}")
    print(f"  Description: {result4.description}")
    print(f"  Action: {result4.action_hint}")
    print(f"  Risk Level: {result4.risk_level}/5")


if __name__ == "__main__":
    test()

