"""
资金费率信号生成器
Funding Rate Signal Generator

资金费率反映市场的杠杆偏向：
- 正费率 = 多头付费给空头 = 市场偏多
- 负费率 = 空头付费给多头 = 市场偏空

极端费率通常预示着反向行情
"""

from typing import Dict, List, Optional
from dataclasses import dataclass
from enum import Enum

import sys
sys.path.append('..')
from config import config


class FundingLevel(Enum):
    """资金费率等级"""
    EXTREME_POS = "FUNDING_EXTREME_POS"      # 极端正费率 >= +0.10%
    HIGH_POS = "FUNDING_HIGH_POS"            # 高烧 +0.07% ~ +0.09%
    MID_POS = "FUNDING_MID_POS"              # 正常偏高 +0.03% ~ +0.06%
    HEALTHY = "FUNDING_HEALTHY"              # 健康区间 0 ~ +0.02%
    LIGHT_NEG = "FUNDING_LIGHT_NEG"          # 轻度负费率 -0.01% ~ -0.04%
    EXTREME_NEG = "FUNDING_EXTREME_NEG"      # 极端负费率 < -0.04%


@dataclass
class FundingSignalResult:
    """资金费率信号结果"""
    level: FundingLevel
    funding_rate: float
    funding_rate_pct: str  # 百分比显示
    description: str
    action_hint: str
    risk_level: int  # 1-5, 5最高风险


class FundingSignal:
    """
    资金费率信号生成器
    
    阈值说明（以小数表示，0.001 = 0.1%）：
    - >= +0.10% (0.001): 极端正费率，多头过热
    - +0.07% ~ +0.09%: 高烧区间
    - +0.03% ~ +0.06%: 正常偏高
    - 0 ~ +0.02%: 健康区间
    - -0.01% ~ -0.04%: 轻度负费率
    - < -0.04%: 极端负费率，空头过热
    """
    
    def __init__(self):
        self.thresholds = config.funding
    
    def analyze(self, funding_rate: float) -> FundingSignalResult:
        """
        分析资金费率并生成信号
        
        Args:
            funding_rate: 资金费率（小数形式，如 0.001 = 0.1%）
        
        Returns:
            FundingSignalResult
        """
        fr = funding_rate
        
        # 确定等级
        if fr >= self.thresholds.extreme_pos:
            level = FundingLevel.EXTREME_POS
            description = "🔴 极端正费率：多头过度拥挤"
            action_hint = "警惕多头清算，考虑减仓或反手"
            risk_level = 5
            
        elif fr >= self.thresholds.high_pos:
            level = FundingLevel.HIGH_POS
            description = "🟠 高烧费率：多头情绪亢奋"
            action_hint = "高风险区间，建议减仓70%"
            risk_level = 4
            
        elif fr >= self.thresholds.mid_pos:
            level = FundingLevel.MID_POS
            description = "🟡 偏高费率：多头占优"
            action_hint = "正常偏热，注意风控"
            risk_level = 3
            
        elif fr >= self.thresholds.healthy_min:
            level = FundingLevel.HEALTHY
            description = "🟢 健康费率：市场平衡"
            action_hint = "正常区间，可维持仓位"
            risk_level = 1
            
        elif fr >= self.thresholds.light_neg:
            level = FundingLevel.LIGHT_NEG
            description = "🔵 轻度负费率：空头略占优"
            action_hint = "观察是否持续，可能是买入机会"
            risk_level = 2
            
        else:
            level = FundingLevel.EXTREME_NEG
            description = "🟣 极端负费率：空头过度拥挤"
            action_hint = "空头可能被清算，考虑抄底做多"
            risk_level = 4
        
        return FundingSignalResult(
            level=level,
            funding_rate=fr,
            funding_rate_pct=f"{fr * 100:.4f}%",
            description=description,
            action_hint=action_hint,
            risk_level=risk_level
        )
    
    def analyze_history(
        self, 
        funding_history: List[Dict]
    ) -> Dict:
        """
        分析资金费率历史趋势
        
        Args:
            funding_history: 历史资金费率列表 [{"funding_rate": 0.0001, ...}, ...]
        
        Returns:
            趋势分析结果
        """
        if not funding_history:
            return {"error": "No data"}
        
        rates = [item["funding_rate"] for item in funding_history]
        
        # 基本统计
        current = rates[0]
        avg_8h = sum(rates[:3]) / min(3, len(rates))  # 最近3个周期（24h）
        avg_24h = sum(rates[:9]) / min(9, len(rates))  # 最近9个周期（72h）
        
        # 趋势判断
        if len(rates) >= 6:
            recent = sum(rates[:3]) / 3
            older = sum(rates[3:6]) / 3
            
            if recent > older * 1.5:
                trend = "RISING_FAST"
                trend_desc = "费率快速上升"
            elif recent > older * 1.1:
                trend = "RISING"
                trend_desc = "费率上升中"
            elif recent < older * 0.5:
                trend = "FALLING_FAST"
                trend_desc = "费率快速下降"
            elif recent < older * 0.9:
                trend = "FALLING"
                trend_desc = "费率下降中"
            else:
                trend = "STABLE"
                trend_desc = "费率稳定"
        else:
            trend = "UNKNOWN"
            trend_desc = "数据不足"
        
        # 极端值检测
        extreme_pos_count = sum(1 for r in rates[:9] if r >= self.thresholds.extreme_pos)
        extreme_neg_count = sum(1 for r in rates[:9] if r < self.thresholds.light_neg)
        
        # 持续高费率检测（连续3个周期高于0.05%）
        sustained_high = all(r >= 0.0005 for r in rates[:3]) if len(rates) >= 3 else False
        sustained_neg = all(r < 0 for r in rates[:3]) if len(rates) >= 3 else False
        
        return {
            "current": self.analyze(current),
            "avg_8h": avg_8h,
            "avg_24h": avg_24h,
            "trend": trend,
            "trend_description": trend_desc,
            "extreme_pos_count_24h": extreme_pos_count,
            "extreme_neg_count_24h": extreme_neg_count,
            "sustained_high": sustained_high,
            "sustained_negative": sustained_neg,
            "warning": self._generate_warning(
                current, trend, sustained_high, sustained_neg
            )
        }
    
    def _generate_warning(
        self, 
        current: float,
        trend: str,
        sustained_high: bool,
        sustained_neg: bool
    ) -> Optional[str]:
        """生成警告信息"""
        warnings = []
        
        if current >= self.thresholds.extreme_pos:
            warnings.append("⚠️ 极端正费率，多头爆仓风险高")
        
        if current < self.thresholds.light_neg:
            warnings.append("⚠️ 极端负费率，空头爆仓风险高")
        
        if sustained_high:
            warnings.append("⚠️ 持续高费率，多头成本累积")
        
        if sustained_neg:
            warnings.append("⚠️ 持续负费率，可能触底")
        
        if trend == "RISING_FAST" and current > 0:
            warnings.append("⚠️ 费率快速上升，市场过热")
        
        return " | ".join(warnings) if warnings else None


# 简便函数
def funding_signal(fr: float) -> str:
    """
    快速获取资金费率信号等级
    
    Args:
        fr: 资金费率（小数形式）
    
    Returns:
        信号等级字符串
    """
    return FundingSignal().analyze(fr).level.value


# 测试代码
def test():
    signal_gen = FundingSignal()
    
    print("=== Funding Rate Signal Tests ===\n")
    
    # 测试不同费率
    test_rates = [
        0.0015,   # 0.15% - 极端正
        0.0008,   # 0.08% - 高烧
        0.0004,   # 0.04% - 正常偏高
        0.0001,   # 0.01% - 健康
        -0.0002,  # -0.02% - 轻度负
        -0.0006,  # -0.06% - 极端负
    ]
    
    for rate in test_rates:
        result = signal_gen.analyze(rate)
        print(f"Rate: {result.funding_rate_pct}")
        print(f"  Level: {result.level.value}")
        print(f"  Description: {result.description}")
        print(f"  Action: {result.action_hint}")
        print(f"  Risk: {result.risk_level}/5")
        print()


if __name__ == "__main__":
    test()

