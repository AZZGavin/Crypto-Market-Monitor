"""
情绪指数信号生成器
Sentiment Signal Generator

恐惧贪婪指数反映市场情绪：
- 极端恐惧 = 可能的底部
- 极端贪婪 = 可能的顶部

作为反向指标使用效果较好
"""

from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

import sys
sys.path.append('..')
from config import config


class SentimentLevel(Enum):
    """情绪等级"""
    EXTREME_GREED = "SENTIMENT_EXTREME_GREED"    # >= 90 极端贪婪
    GREED = "SENTIMENT_GREED"                     # 75-89 贪婪
    SLIGHTLY_GREEDY = "SENTIMENT_SLIGHTLY_GREEDY" # 60-74 略贪婪
    NEUTRAL = "SENTIMENT_NEUTRAL"                 # 40-59 中性
    FEAR = "SENTIMENT_FEAR"                       # 20-39 恐惧
    EXTREME_FEAR = "SENTIMENT_EXTREME_FEAR"       # 10-19 极端恐惧
    PANIC = "SENTIMENT_PANIC"                     # < 10 恐慌


@dataclass
class SentimentSignalResult:
    """情绪信号结果"""
    level: SentimentLevel
    value: int
    
    trend: str              # RISING, FALLING, STABLE
    avg_7d: float
    
    description: str
    action_hint: str
    risk_level: int
    
    is_contrarian_buy: bool   # 反向抄底信号
    is_contrarian_sell: bool  # 反向卖出信号


class SentimentSignal:
    """
    情绪指数信号生成器
    
    核心规则（反向指标）：
    - >= 90: 极端贪婪，所有人都在高潮，减仓或做空
    - >= 75: 贪婪，高风险预警
    - 40-60: 健康区间
    - < 20: 恐惧，轻度底部
    - < 10: 极端恐惧，熊市底部
    
    注意：情绪指标的延迟性较高，不宜单独使用
    """
    
    def __init__(self):
        self.thresholds = config.sentiment
    
    def analyze(
        self,
        current_value: int,
        history: Optional[List[int]] = None
    ) -> SentimentSignalResult:
        """
        分析情绪指数并生成信号
        
        Args:
            current_value: 当前恐惧贪婪指数 (0-100)
            history: 历史数据（最新的在前）
        
        Returns:
            SentimentSignalResult
        """
        # 确定等级
        level = self._classify_level(current_value)
        
        # 分析趋势
        trend, avg_7d = self._analyze_trend(current_value, history)
        
        # 生成描述和建议
        description, action_hint, risk_level = self._generate_summary(
            level, current_value, trend
        )
        
        # 反向信号判断
        is_contrarian_buy = level in [
            SentimentLevel.EXTREME_FEAR, 
            SentimentLevel.PANIC
        ]
        is_contrarian_sell = level in [
            SentimentLevel.EXTREME_GREED
        ]
        
        return SentimentSignalResult(
            level=level,
            value=current_value,
            trend=trend,
            avg_7d=avg_7d,
            description=description,
            action_hint=action_hint,
            risk_level=risk_level,
            is_contrarian_buy=is_contrarian_buy,
            is_contrarian_sell=is_contrarian_sell
        )
    
    def _classify_level(self, value: int) -> SentimentLevel:
        """分类情绪等级"""
        thresholds = self.thresholds
        
        if value >= thresholds.extreme_greed:
            return SentimentLevel.EXTREME_GREED
        elif value >= thresholds.greed:
            return SentimentLevel.GREED
        elif value >= thresholds.healthy_max:
            return SentimentLevel.SLIGHTLY_GREEDY
        elif value >= thresholds.healthy_min:
            return SentimentLevel.NEUTRAL
        elif value >= thresholds.fear:
            return SentimentLevel.FEAR
        elif value >= thresholds.extreme_fear:
            return SentimentLevel.EXTREME_FEAR
        else:
            return SentimentLevel.PANIC
    
    def _analyze_trend(
        self, 
        current: int,
        history: Optional[List[int]]
    ) -> Tuple[str, float]:
        """分析趋势"""
        if not history:
            return "UNKNOWN", float(current)
        
        all_values = [current] + history
        avg_7d = sum(all_values[:7]) / min(7, len(all_values))
        
        if len(all_values) >= 3:
            recent = sum(all_values[:3]) / 3
            older_start = min(3, len(all_values) - 1)
            older_end = min(7, len(all_values))
            
            if older_end > older_start:
                older = sum(all_values[older_start:older_end]) / (older_end - older_start)
                
                if recent > older + 10:
                    return "RISING", avg_7d
                elif recent < older - 10:
                    return "FALLING", avg_7d
        
        return "STABLE", avg_7d
    
    def _generate_summary(
        self,
        level: SentimentLevel,
        value: int,
        trend: str
    ) -> Tuple[str, str, int]:
        """生成描述和建议"""
        
        if level == SentimentLevel.EXTREME_GREED:
            description = f"🔴 极端贪婪 ({value})"
            action = "市场过热，减仓或考虑做空"
            risk = 5
        
        elif level == SentimentLevel.GREED:
            description = f"🟠 贪婪 ({value})"
            action = "高风险区间，注意止盈"
            risk = 4
        
        elif level == SentimentLevel.SLIGHTLY_GREEDY:
            description = f"🟡 略贪婪 ({value})"
            action = "偏热，谨慎追涨"
            risk = 3
        
        elif level == SentimentLevel.NEUTRAL:
            description = f"⚪ 中性 ({value})"
            action = "健康区间，正常操作"
            risk = 2
        
        elif level == SentimentLevel.FEAR:
            description = f"🔵 恐惧 ({value})"
            action = "可逐步建仓"
            risk = 2
        
        elif level == SentimentLevel.EXTREME_FEAR:
            description = f"🟢 极端恐惧 ({value})"
            action = "底部区间，积极买入"
            risk = 2
        
        else:  # PANIC
            description = f"🟣 恐慌 ({value})"
            action = "极端底部，重仓抄底机会"
            risk = 1
        
        # 趋势修正
        if trend == "RISING" and level in [SentimentLevel.GREED, SentimentLevel.EXTREME_GREED]:
            action += "（情绪快速升温）"
            risk = min(5, risk + 1)
        elif trend == "FALLING" and level in [SentimentLevel.FEAR, SentimentLevel.EXTREME_FEAR]:
            action += "（情绪持续恶化）"
        
        return description, action, risk


def sentiment_signal(value: int) -> str:
    """
    快速获取情绪信号等级
    
    Args:
        value: 恐惧贪婪指数
    
    Returns:
        信号等级字符串
    """
    return SentimentSignal().analyze(value).level.value


# 测试代码
def test():
    signal_gen = SentimentSignal()
    
    print("=== Sentiment Signal Tests ===\n")
    
    # 测试不同值
    test_values = [5, 15, 30, 50, 65, 80, 95]
    
    for value in test_values:
        result = signal_gen.analyze(value)
        print(f"Value: {value}")
        print(f"  Level: {result.level.value}")
        print(f"  Description: {result.description}")
        print(f"  Action: {result.action_hint}")
        print(f"  Risk: {result.risk_level}/5")
        print(f"  Contrarian Buy: {result.is_contrarian_buy}")
        print(f"  Contrarian Sell: {result.is_contrarian_sell}")
        print()
    
    # 测试趋势分析
    print("=== Trend Analysis ===")
    result = signal_gen.analyze(75, [70, 65, 60, 55, 50, 45])
    print(f"Value: 75, History: [70,65,60,55,50,45]")
    print(f"  Trend: {result.trend}")
    print(f"  7D Avg: {result.avg_7d:.1f}")


if __name__ == "__main__":
    test()

