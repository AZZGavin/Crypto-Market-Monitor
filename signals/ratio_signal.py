"""
多空持仓比信号生成器
Long/Short Ratio Signal Generator

多空比反映市场的持仓偏向：
- 顶级账户比：大户的持仓方向，通常更准确
- 散户比：散户的持仓方向，常作为反向指标

极端的多空比往往预示着反向行情
"""

from typing import Dict, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

import sys
sys.path.append('..')
from config import config


class TopRatioLevel(Enum):
    """顶级账户多空比等级"""
    EXTREME_LONG = "TOP_EXTREME_LONG"     # >= 3.0 多头必炸
    HIGH_LONG = "TOP_HIGH_LONG"           # >= 2.5 高危
    LONG_BIAS = "TOP_LONG_BIAS"           # >= 1.5 偏多
    NEUTRAL = "TOP_NEUTRAL"               # 0.7 ~ 1.5 中性
    SHORT_BIAS = "TOP_SHORT_BIAS"         # <= 0.7 偏空
    EXTREME_SHORT = "TOP_EXTREME_SHORT"   # <= 0.4 空头必炸


class RetailRatioLevel(Enum):
    """散户多空比等级"""
    EXTREME_LONG = "RETAIL_EXTREME_LONG"     # >= 7.0 散户发疯
    HIGH_LONG = "RETAIL_HIGH_LONG"           # >= 3.0 散户乐观
    LONG_BIAS = "RETAIL_LONG_BIAS"           # >= 1.5 散户偏多
    NEUTRAL = "RETAIL_NEUTRAL"               # 0.5 ~ 1.5 中性
    SHORT_BIAS = "RETAIL_SHORT_BIAS"         # <= 0.5 散户偏空
    EXTREME_SHORT = "RETAIL_EXTREME_SHORT"   # <= 0.2 散户绝望


@dataclass
class RatioSignalResult:
    """多空比信号结果"""
    top_level: TopRatioLevel
    retail_level: RetailRatioLevel
    
    top_ratio: float
    retail_ratio: float
    
    combined_signal: str  # 综合信号
    description: str
    action_hint: str
    risk_level: int
    
    # 具体建议
    should_reduce: bool
    should_add: bool
    consider_short: bool


class RatioSignal:
    """
    多空比信号生成器
    
    核心规则：
    1. 顶级账户比（大户）:
       - >= 3.0: 必炸多头，反手做空
       - >= 2.5: 减仓70%
       - <= 0.4: 空头必炸，满仓做多
    
    2. 散户比:
       - >= 7.0: 散户发疯，闪崩倒计时
       - <= 0.2: 散户绝望，抄底信号
    
    3. 综合判断:
       - 顶级账户做多 + 散户做多 = 谨慎
       - 顶级账户做多 + 散户做空 = 跟随大户
       - 顶级账户做空 + 散户做多 = 危险信号
    """
    
    def __init__(self):
        self.thresholds = config.ratio
    
    def analyze(
        self, 
        top_ratio: float,
        retail_ratio: Optional[float] = None
    ) -> RatioSignalResult:
        """
        分析多空比并生成信号
        
        Args:
            top_ratio: 顶级账户多空比（多头/空头）
            retail_ratio: 散户多空比（可选）
        
        Returns:
            RatioSignalResult
        """
        # 分析顶级账户
        top_level, top_desc = self._analyze_top_ratio(top_ratio)
        
        # 分析散户
        if retail_ratio is not None:
            retail_level, retail_desc = self._analyze_retail_ratio(retail_ratio)
        else:
            retail_level = RetailRatioLevel.NEUTRAL
            retail_desc = "散户数据未知"
        
        # 综合分析
        combined_signal, description, action_hint, risk_level = self._combine_signals(
            top_level, retail_level, top_ratio, retail_ratio
        )
        
        # 具体建议
        should_reduce = top_level in [TopRatioLevel.EXTREME_LONG, TopRatioLevel.HIGH_LONG]
        should_add = top_level == TopRatioLevel.EXTREME_SHORT
        consider_short = (
            top_level == TopRatioLevel.EXTREME_LONG or
            retail_level == RetailRatioLevel.EXTREME_LONG
        )
        
        return RatioSignalResult(
            top_level=top_level,
            retail_level=retail_level,
            top_ratio=top_ratio,
            retail_ratio=retail_ratio or 0,
            combined_signal=combined_signal,
            description=description,
            action_hint=action_hint,
            risk_level=risk_level,
            should_reduce=should_reduce,
            should_add=should_add,
            consider_short=consider_short
        )
    
    def _analyze_top_ratio(self, ratio: float) -> Tuple[TopRatioLevel, str]:
        """分析顶级账户多空比"""
        thresholds = self.thresholds
        
        if ratio >= thresholds.top_extreme_long:
            return TopRatioLevel.EXTREME_LONG, f"🔴 顶级账户极端做多 ({ratio:.2f})"
        elif ratio >= thresholds.top_high_long:
            return TopRatioLevel.HIGH_LONG, f"🟠 顶级账户高度做多 ({ratio:.2f})"
        elif ratio >= 1.5:
            return TopRatioLevel.LONG_BIAS, f"🟡 顶级账户偏多 ({ratio:.2f})"
        elif ratio >= 0.7:
            return TopRatioLevel.NEUTRAL, f"⚪ 顶级账户中性 ({ratio:.2f})"
        elif ratio > thresholds.top_extreme_short:
            return TopRatioLevel.SHORT_BIAS, f"🔵 顶级账户偏空 ({ratio:.2f})"
        else:
            return TopRatioLevel.EXTREME_SHORT, f"🟣 顶级账户极端做空 ({ratio:.2f})"
    
    def _analyze_retail_ratio(self, ratio: float) -> Tuple[RetailRatioLevel, str]:
        """分析散户多空比"""
        thresholds = self.thresholds
        
        if ratio >= thresholds.retail_extreme_long:
            return RetailRatioLevel.EXTREME_LONG, f"🔴 散户极端做多 ({ratio:.2f})"
        elif ratio >= 3.0:
            return RetailRatioLevel.HIGH_LONG, f"🟠 散户高度做多 ({ratio:.2f})"
        elif ratio >= 1.5:
            return RetailRatioLevel.LONG_BIAS, f"🟡 散户偏多 ({ratio:.2f})"
        elif ratio >= 0.5:
            return RetailRatioLevel.NEUTRAL, f"⚪ 散户中性 ({ratio:.2f})"
        elif ratio > thresholds.retail_extreme_short:
            return RetailRatioLevel.SHORT_BIAS, f"🔵 散户偏空 ({ratio:.2f})"
        else:
            return RetailRatioLevel.EXTREME_SHORT, f"🟣 散户极端做空 ({ratio:.2f})"
    
    def _combine_signals(
        self,
        top_level: TopRatioLevel,
        retail_level: RetailRatioLevel,
        top_ratio: float,
        retail_ratio: Optional[float]
    ) -> Tuple[str, str, str, int]:
        """综合信号分析"""
        
        risk_level = 2  # 默认风险
        
        # 最危险的组合：顶级账户极端做多
        if top_level == TopRatioLevel.EXTREME_LONG:
            combined = "EXTREME_DANGER_LONG"
            description = "⚠️ 多头极端危险区"
            action = "立即减仓或反手做空"
            risk_level = 5
        
        # 顶级账户高度做多
        elif top_level == TopRatioLevel.HIGH_LONG:
            combined = "HIGH_DANGER_LONG"
            description = "⚠️ 多头高危区"
            action = "减仓70%，设置止损"
            risk_level = 4
        
        # 顶级账户极端做空 = 做多机会
        elif top_level == TopRatioLevel.EXTREME_SHORT:
            combined = "EXTREME_OPPORTUNITY_LONG"
            description = "🟢 空头极端，做多机会"
            action = "可满仓做多"
            risk_level = 2
        
        # 散户极端做多（反向指标）
        elif retail_level == RetailRatioLevel.EXTREME_LONG:
            combined = "RETAIL_FOMO"
            description = "⚠️ 散户疯狂做多，危险"
            action = "减仓，准备反向操作"
            risk_level = 4
        
        # 散户极端做空 = 可能的底部
        elif retail_level == RetailRatioLevel.EXTREME_SHORT:
            combined = "RETAIL_CAPITULATION"
            description = "🟢 散户投降，可能见底"
            action = "抄底机会"
            risk_level = 2
        
        # 顶级账户和散户方向相反
        elif (
            top_level in [TopRatioLevel.LONG_BIAS, TopRatioLevel.NEUTRAL] and
            retail_level in [RetailRatioLevel.SHORT_BIAS, RetailRatioLevel.EXTREME_SHORT]
        ):
            combined = "SMART_MONEY_LONG"
            description = "🟢 聪明钱做多，散户做空"
            action = "跟随大户做多"
            risk_level = 2
        
        elif (
            top_level in [TopRatioLevel.SHORT_BIAS] and
            retail_level in [RetailRatioLevel.HIGH_LONG, RetailRatioLevel.EXTREME_LONG]
        ):
            combined = "SMART_MONEY_SHORT"
            description = "🔴 聪明钱做空，散户做多"
            action = "谨慎做多，考虑减仓"
            risk_level = 4
        
        # 中性
        else:
            combined = "NEUTRAL"
            description = "⚪ 多空比正常"
            action = "维持现有仓位"
            risk_level = 2
        
        return combined, description, action, risk_level


def ratio_signal(
    top_ratio: float, 
    retail_ratio: Optional[float] = None
) -> Dict:
    """
    快速获取多空比信号
    
    Args:
        top_ratio: 顶级账户多空比
        retail_ratio: 散户多空比（可选）
    
    Returns:
        信号字典
    """
    result = RatioSignal().analyze(top_ratio, retail_ratio)
    return {
        "top_level": result.top_level.value,
        "retail_level": result.retail_level.value,
        "combined": result.combined_signal,
        "action": result.action_hint
    }


# 测试代码
def test():
    signal_gen = RatioSignal()
    
    print("=== Ratio Signal Tests ===\n")
    
    # 测试场景
    test_cases = [
        (3.5, 8.0, "极端多头"),
        (2.7, 5.0, "高度多头"),
        (0.35, 0.15, "极端空头"),
        (1.2, 0.5, "聪明钱做多"),
        (0.6, 6.0, "聪明钱做空"),
        (1.0, 1.2, "中性"),
    ]
    
    for top, retail, scenario in test_cases:
        print(f"Scenario: {scenario}")
        print(f"  Top Ratio: {top}, Retail Ratio: {retail}")
        result = signal_gen.analyze(top, retail)
        print(f"  Top Level: {result.top_level.value}")
        print(f"  Retail Level: {result.retail_level.value}")
        print(f"  Combined: {result.combined_signal}")
        print(f"  Description: {result.description}")
        print(f"  Action: {result.action_hint}")
        print(f"  Risk: {result.risk_level}/5")
        print(f"  Should Reduce: {result.should_reduce}")
        print(f"  Should Add: {result.should_add}")
        print(f"  Consider Short: {result.consider_short}")
        print()


if __name__ == "__main__":
    test()

