"""
ETF资金流信号生成器
ETF Flow Signal Generator

ETF资金流反映机构资金动向：
- 大额流入：机构买入，底部信号
- 大额流出：机构卖出，顶部信号
- 连续流出：持续卖压

ETF流向是判断中长期趋势的重要指标
"""

from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

import sys
sys.path.append('..')
from config import config


class ETFFlowLevel(Enum):
    """ETF资金流等级"""
    SUPER_INFLOW = "ETF_SUPER_INFLOW"        # > 10亿美元 超级底
    STRONG_INFLOW = "ETF_STRONG_INFLOW"      # > 5亿美元 中短期底
    NORMAL_INFLOW = "ETF_NORMAL_INFLOW"      # 0 ~ 5亿 正常流入
    NEUTRAL = "ETF_NEUTRAL"                   # 接近0
    NORMAL_OUTFLOW = "ETF_NORMAL_OUTFLOW"    # 0 ~ -3亿 正常流出
    STRONG_OUTFLOW = "ETF_STRONG_OUTFLOW"    # < -3亿 大额流出
    CONTINUOUS_OUTFLOW = "ETF_CONTINUOUS"     # 连续3天流出 > 3亿


class ETFTrend(Enum):
    """ETF与价格联合趋势"""
    INFLOW_BOTTOM = "ETF_INFLOW_BOTTOM"           # 大额流入 + 低价 = 抄底
    INFLOW_TREND = "ETF_INFLOW_TREND"             # 流入 + 上涨 = 趋势确认
    OUTFLOW_TOP = "ETF_OUTFLOW_TOP"               # 流出 + 高价 = 顶部
    OUTFLOW_FAKE_BREAK = "ETF_FAKE_BREAKOUT"      # 流出 + 价格创新高 = 假突破
    NEUTRAL = "ETF_TREND_NEUTRAL"                  # 中性


@dataclass
class ETFSignalResult:
    """ETF信号结果"""
    flow_level: ETFFlowLevel
    trend: ETFTrend
    
    today_flow: float           # 今日流入/流出（百万美元）
    flow_3d_total: float        # 3日累计
    consecutive_days: int       # 连续流入/流出天数
    
    description: str
    action_hint: str
    risk_level: int
    
    is_bottom_signal: bool
    is_top_signal: bool


class ETFSignal:
    """
    ETF资金流信号生成器
    
    核心规则：
    1. 单日流入:
       - > 10亿美元: 超级底（配合负费率可满仓杠杆）
       - > 5亿美元: 中短期底部信号
    
    2. 连续流出:
       - 连续3天净流出 > 3亿: 顶部预警
    
    3. 价格联动:
       - 流出 + 价格创新高 = 假突破，诱多，清仓
       - 大额流入 + 价格低位 = 底部确认
    """
    
    def __init__(self):
        self.thresholds = config.etf
    
    def analyze(
        self,
        today_flow: float,
        recent_flows: Optional[List[float]] = None,
        price_new_high: bool = False,
        is_price_low: bool = False
    ) -> ETFSignalResult:
        """
        分析ETF资金流并生成信号
        
        Args:
            today_flow: 今日净流入（百万美元，负数为流出）
            recent_flows: 最近几天的流入数据（不含今日）
            price_new_high: 价格是否创新高
            is_price_low: 价格是否在低位
        
        Returns:
            ETFSignalResult
        """
        # 计算累计和连续天数
        all_flows = [today_flow] + (recent_flows or [])
        flow_3d = sum(all_flows[:3]) if len(all_flows) >= 3 else sum(all_flows)
        
        consecutive = self._count_consecutive(all_flows)
        
        # 分析流入等级
        flow_level = self._analyze_flow_level(today_flow, all_flows)
        
        # 分析趋势
        trend = self._analyze_trend(
            flow_level, today_flow, price_new_high, is_price_low
        )
        
        # 生成描述和建议
        description, action_hint, risk_level = self._generate_summary(
            flow_level, trend, today_flow, consecutive
        )
        
        # 判断是否是底部/顶部信号
        is_bottom = flow_level in [
            ETFFlowLevel.SUPER_INFLOW, 
            ETFFlowLevel.STRONG_INFLOW
        ] or trend == ETFTrend.INFLOW_BOTTOM
        
        is_top = flow_level in [
            ETFFlowLevel.STRONG_OUTFLOW,
            ETFFlowLevel.CONTINUOUS_OUTFLOW
        ] or trend in [ETFTrend.OUTFLOW_TOP, ETFTrend.OUTFLOW_FAKE_BREAK]
        
        return ETFSignalResult(
            flow_level=flow_level,
            trend=trend,
            today_flow=today_flow,
            flow_3d_total=flow_3d,
            consecutive_days=consecutive,
            description=description,
            action_hint=action_hint,
            risk_level=risk_level,
            is_bottom_signal=is_bottom,
            is_top_signal=is_top
        )
    
    def _analyze_flow_level(
        self, 
        today_flow: float,
        all_flows: List[float]
    ) -> ETFFlowLevel:
        """分析资金流等级"""
        thresholds = self.thresholds
        
        # 检查连续流出
        if len(all_flows) >= 3:
            last_3 = all_flows[:3]
            if (
                all(f < 0 for f in last_3) and
                abs(sum(last_3)) >= thresholds.continuous_outflow_amount * 100
            ):
                return ETFFlowLevel.CONTINUOUS_OUTFLOW
        
        # 今日流量判断
        if today_flow >= thresholds.super_inflow * 100:  # 转换为百万
            return ETFFlowLevel.SUPER_INFLOW
        elif today_flow >= thresholds.strong_inflow * 100:
            return ETFFlowLevel.STRONG_INFLOW
        elif today_flow > 50:  # > 5000万
            return ETFFlowLevel.NORMAL_INFLOW
        elif today_flow >= -50:  # -5000万 ~ 5000万
            return ETFFlowLevel.NEUTRAL
        elif today_flow > -thresholds.continuous_outflow_amount * 100:
            return ETFFlowLevel.NORMAL_OUTFLOW
        else:
            return ETFFlowLevel.STRONG_OUTFLOW
    
    def _analyze_trend(
        self,
        flow_level: ETFFlowLevel,
        today_flow: float,
        price_new_high: bool,
        is_price_low: bool
    ) -> ETFTrend:
        """分析趋势"""
        
        # 假突破：流出 + 价格新高
        if today_flow < -50 and price_new_high:
            return ETFTrend.OUTFLOW_FAKE_BREAK
        
        # 大额流入 + 低价 = 抄底
        if flow_level in [ETFFlowLevel.SUPER_INFLOW, ETFFlowLevel.STRONG_INFLOW]:
            if is_price_low:
                return ETFTrend.INFLOW_BOTTOM
            else:
                return ETFTrend.INFLOW_TREND
        
        # 大额流出 + 高价 = 顶部
        if flow_level in [ETFFlowLevel.STRONG_OUTFLOW, ETFFlowLevel.CONTINUOUS_OUTFLOW]:
            if price_new_high:
                return ETFTrend.OUTFLOW_TOP
        
        return ETFTrend.NEUTRAL
    
    def _count_consecutive(self, flows: List[float]) -> int:
        """计算连续流入/流出天数"""
        if not flows:
            return 0
        
        direction = flows[0] > 0  # True = 流入, False = 流出
        count = 0
        
        for flow in flows:
            if (flow > 0) == direction:
                count += 1
            else:
                break
        
        # 返回正数表示连续流入，负数表示连续流出
        return count if direction else -count
    
    def _generate_summary(
        self,
        flow_level: ETFFlowLevel,
        trend: ETFTrend,
        today_flow: float,
        consecutive: int
    ) -> Tuple[str, str, int]:
        """生成描述和建议"""
        
        flow_str = f"{today_flow/100:.1f}亿" if abs(today_flow) >= 100 else f"{today_flow:.0f}M"
        
        if flow_level == ETFFlowLevel.SUPER_INFLOW:
            description = f"🟢 超级流入 ({flow_str})"
            action = "底部信号强烈，配合其他指标可重仓"
            risk = 1
        
        elif flow_level == ETFFlowLevel.STRONG_INFLOW:
            description = f"🟢 大额流入 ({flow_str})"
            action = "中短期底部信号，可逐步建仓"
            risk = 2
        
        elif flow_level == ETFFlowLevel.CONTINUOUS_OUTFLOW:
            description = f"🔴 连续{abs(consecutive)}天流出"
            action = "顶部预警，减仓观望"
            risk = 4
        
        elif flow_level == ETFFlowLevel.STRONG_OUTFLOW:
            description = f"🔴 大额流出 ({flow_str})"
            action = "机构卖出，谨慎"
            risk = 4
        
        elif trend == ETFTrend.OUTFLOW_FAKE_BREAK:
            description = f"⚠️ 资金流出但价格新高 ({flow_str})"
            action = "假突破信号，诱多，考虑清仓"
            risk = 5
        
        else:
            description = f"⚪ 资金流正常 ({flow_str})"
            action = "维持现有仓位"
            risk = 2
        
        return description, action, risk


def etf_signal(
    today_flow: float,
    recent_flows: Optional[List[float]] = None,
    price_new_high: bool = False
) -> Dict:
    """
    快速获取ETF信号
    
    Args:
        today_flow: 今日净流入（百万美元）
        recent_flows: 最近几天的流入数据
        price_new_high: 价格是否创新高
    
    Returns:
        信号字典
    """
    result = ETFSignal().analyze(today_flow, recent_flows, price_new_high)
    return {
        "flow_level": result.flow_level.value,
        "trend": result.trend.value,
        "is_bottom": result.is_bottom_signal,
        "is_top": result.is_top_signal,
        "action": result.action_hint
    }


# 测试代码
def test():
    signal_gen = ETFSignal()
    
    print("=== ETF Signal Tests ===\n")
    
    # 测试场景
    test_cases = [
        (1200, [], False, False, "超级流入"),
        (600, [300, 200], False, True, "强流入+低价"),
        (-150, [-200, -180], False, False, "连续流出"),
        (-100, [], True, False, "流出+价格新高"),
        (50, [30, -20], False, False, "正常"),
    ]
    
    for flow, recent, new_high, low_price, scenario in test_cases:
        print(f"Scenario: {scenario}")
        print(f"  Today: {flow}M, Recent: {recent}")
        result = signal_gen.analyze(flow, recent, new_high, low_price)
        print(f"  Level: {result.flow_level.value}")
        print(f"  Trend: {result.trend.value}")
        print(f"  Description: {result.description}")
        print(f"  Action: {result.action_hint}")
        print(f"  Risk: {result.risk_level}/5")
        print(f"  Is Bottom: {result.is_bottom_signal}")
        print(f"  Is Top: {result.is_top_signal}")
        print()


if __name__ == "__main__":
    test()

