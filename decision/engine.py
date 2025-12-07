"""
决策引擎
Decision Engine

将所有信号合并成最终的操作建议：
- 加仓 / 减仓 / 做空 / 观望

优先级层次：
1. 宏观周期信号（ETF + 恐惧贪婪）= 大方向
2. 趋势质量信号（资金费率 + OI + 价格趋势）= 趋势健康度
3. 短线极端信号（多空比）= 反向操作时机
4. 执行时机信号（盘口）= 具体执行时机
"""

from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

import sys
sys.path.append('..')
from signals.funding_signal import FundingSignal, FundingLevel
from signals.oi_signal import OISignal, OIBase, OIStructure, OITrend
from signals.ratio_signal import RatioSignal, TopRatioLevel, RetailRatioLevel
from signals.etf_signal import ETFSignal, ETFFlowLevel, ETFTrend
from signals.sentiment_signal import SentimentSignal, SentimentLevel
from signals.orderbook_signal import OrderbookSignal, OrderbookLevel, SupportResistance


class Action(Enum):
    """操作建议"""
    STRONG_BUY = "STRONG_BUY"           # 强烈买入 / 加仓
    BUY = "BUY"                         # 买入
    HOLD = "HOLD"                       # 持有 / 观望
    REDUCE = "REDUCE"                   # 减仓
    SELL = "SELL"                       # 卖出
    SHORT = "SHORT"                     # 做空
    WAIT = "WAIT"                       # 等待时机


class MarketPhase(Enum):
    """市场阶段"""
    BOTTOM = "BOTTOM"                   # 底部区间
    EARLY_BULL = "EARLY_BULL"           # 牛市初期
    MID_BULL = "MID_BULL"               # 牛市中期
    LATE_BULL = "LATE_BULL"             # 牛市后期
    TOP = "TOP"                         # 顶部区间
    EARLY_BEAR = "EARLY_BEAR"           # 熊市初期
    MID_BEAR = "MID_BEAR"               # 熊市中期
    LATE_BEAR = "LATE_BEAR"             # 熊市后期
    NEUTRAL = "NEUTRAL"                 # 中性/震荡


@dataclass
class Decision:
    """决策结果"""
    action: Action
    confidence: float  # 0-100 置信度
    phase: MarketPhase
    
    # 建议仓位比例
    position_pct: int  # 0-100
    
    # 各层级信号
    macro_signal: str          # 宏观信号
    trend_signal: str          # 趋势信号
    extreme_signal: str        # 极端信号
    timing_signal: str         # 时机信号
    
    # 详细理由
    reasons: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    
    # 风险等级
    risk_level: int = 3  # 1-5
    
    # 时间戳
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_message(self) -> str:
        """生成通知消息"""
        action_emoji = {
            Action.STRONG_BUY: "🚀",
            Action.BUY: "📈",
            Action.HOLD: "⏸️",
            Action.REDUCE: "📉",
            Action.SELL: "🔻",
            Action.SHORT: "🔴",
            Action.WAIT: "⏳"
        }
        
        risk_bar = "🟢" * (5 - self.risk_level) + "🔴" * self.risk_level
        
        msg = f"""
{action_emoji.get(self.action, "📊")} **{self.action.value}** | 置信度: {self.confidence:.0f}%

📍 **市场阶段**: {self.phase.value}
📊 **建议仓位**: {self.position_pct}%
⚠️ **风险等级**: {risk_bar}

**信号层级**:
• 宏观: {self.macro_signal}
• 趋势: {self.trend_signal}
• 极端: {self.extreme_signal}
• 时机: {self.timing_signal}

**决策理由**:
{chr(10).join('• ' + r for r in self.reasons)}
"""
        
        if self.warnings:
            msg += f"""
⚠️ **警告**:
{chr(10).join('• ' + w for w in self.warnings)}
"""
        
        return msg.strip()


class DecisionEngine:
    """
    决策引擎
    
    优先级：
    1. 宏观周期（ETF + 恐惧贪婪）-> 大方向
    2. 趋势质量（资金费率 + OI + 价格）-> 健康度
    3. 短线极端（多空比）-> 反向时机
    4. 执行时机（盘口）-> 具体执行
    """
    
    def __init__(self):
        self.funding_signal = FundingSignal()
        self.oi_signal = OISignal()
        self.ratio_signal = RatioSignal()
        self.etf_signal = ETFSignal()
        self.sentiment_signal = SentimentSignal()
        self.orderbook_signal = OrderbookSignal()
    
    def decide(
        self,
        # 资金费率
        funding_rate: Optional[float] = None,
        
        # OI 数据
        oi_series: Optional[List[float]] = None,
        price_series: Optional[List[float]] = None,
        
        # 多空比
        top_ratio: Optional[float] = None,
        retail_ratio: Optional[float] = None,
        
        # ETF
        etf_today: Optional[float] = None,
        etf_recent: Optional[List[float]] = None,
        price_new_high: bool = False,
        
        # 情绪
        fear_greed: Optional[int] = None,
        fear_greed_history: Optional[List[int]] = None,
        
        # 盘口
        bids: Optional[List[tuple]] = None,
        asks: Optional[List[tuple]] = None
    ) -> Decision:
        """
        综合决策
        
        Args:
            funding_rate: 资金费率（小数）
            oi_series: OI历史数据
            price_series: 价格历史数据
            top_ratio: 顶级账户多空比
            retail_ratio: 散户多空比
            etf_today: 今日ETF流入（百万美元）
            etf_recent: 近期ETF流入
            price_new_high: 价格是否创新高
            fear_greed: 恐惧贪婪指数
            fear_greed_history: 恐惧贪婪历史
            bids: 买单
            asks: 卖单
        
        Returns:
            Decision
        """
        reasons = []
        warnings = []
        scores = {
            "bullish": 0,
            "bearish": 0
        }
        
        # ========== 优先级1: 宏观周期信号 ==========
        macro_signal, macro_phase = self._analyze_macro(
            etf_today, etf_recent, fear_greed, fear_greed_history,
            price_new_high, scores, reasons, warnings
        )
        
        # ========== 优先级2: 趋势质量信号 ==========
        trend_signal = self._analyze_trend(
            funding_rate, oi_series, price_series,
            scores, reasons, warnings
        )
        
        # ========== 优先级3: 短线极端信号 ==========
        extreme_signal = self._analyze_extreme(
            top_ratio, retail_ratio,
            scores, reasons, warnings
        )
        
        # ========== 优先级4: 执行时机信号 ==========
        timing_signal = self._analyze_timing(
            bids, asks,
            scores, reasons, warnings
        )
        
        # ========== 综合决策 ==========
        action, confidence, position_pct = self._make_decision(
            scores, macro_phase, warnings
        )
        
        # 风险评估
        risk_level = self._assess_risk(scores, warnings)
        
        return Decision(
            action=action,
            confidence=confidence,
            phase=macro_phase,
            position_pct=position_pct,
            macro_signal=macro_signal,
            trend_signal=trend_signal,
            extreme_signal=extreme_signal,
            timing_signal=timing_signal,
            reasons=reasons,
            warnings=warnings,
            risk_level=risk_level
        )
    
    def _analyze_macro(
        self,
        etf_today: Optional[float],
        etf_recent: Optional[List[float]],
        fear_greed: Optional[int],
        fear_greed_history: Optional[List[int]],
        price_new_high: bool,
        scores: Dict,
        reasons: List,
        warnings: List
    ) -> tuple:
        """分析宏观周期信号"""
        
        macro_parts = []
        phase = MarketPhase.NEUTRAL
        
        # ETF 分析
        if etf_today is not None:
            etf_result = self.etf_signal.analyze(
                etf_today, etf_recent, price_new_high
            )
            
            if etf_result.is_bottom_signal:
                scores["bullish"] += 30
                reasons.append(f"ETF大额流入 ({etf_today:.0f}M)")
                phase = MarketPhase.BOTTOM
            elif etf_result.is_top_signal:
                scores["bearish"] += 30
                reasons.append(f"ETF持续流出")
                phase = MarketPhase.TOP
                
            if etf_result.trend == ETFTrend.OUTFLOW_FAKE_BREAK:
                scores["bearish"] += 40
                warnings.append("假突破：资金流出但价格新高")
            
            macro_parts.append(etf_result.description)
        
        # 情绪分析
        if fear_greed is not None:
            sentiment_result = self.sentiment_signal.analyze(
                fear_greed, fear_greed_history
            )
            
            if sentiment_result.is_contrarian_buy:
                scores["bullish"] += 25
                reasons.append(f"极端恐惧 (FG={fear_greed})")
                if phase == MarketPhase.NEUTRAL:
                    phase = MarketPhase.LATE_BEAR
            elif sentiment_result.is_contrarian_sell:
                scores["bearish"] += 25
                reasons.append(f"极端贪婪 (FG={fear_greed})")
                if phase == MarketPhase.NEUTRAL:
                    phase = MarketPhase.LATE_BULL
            
            macro_parts.append(sentiment_result.description)
        
        macro_signal = " | ".join(macro_parts) if macro_parts else "数据不足"
        return macro_signal, phase
    
    def _analyze_trend(
        self,
        funding_rate: Optional[float],
        oi_series: Optional[List[float]],
        price_series: Optional[List[float]],
        scores: Dict,
        reasons: List,
        warnings: List
    ) -> str:
        """分析趋势质量信号"""
        
        trend_parts = []
        
        # 资金费率分析
        if funding_rate is not None:
            fr_result = self.funding_signal.analyze(funding_rate)
            
            if fr_result.level == FundingLevel.EXTREME_POS:
                scores["bearish"] += 25
                warnings.append("资金费率极端正值")
            elif fr_result.level == FundingLevel.HIGH_POS:
                scores["bearish"] += 15
            elif fr_result.level == FundingLevel.EXTREME_NEG:
                scores["bullish"] += 25
                reasons.append("资金费率极端负值，空头拥挤")
            elif fr_result.level == FundingLevel.LIGHT_NEG:
                scores["bullish"] += 10
            
            trend_parts.append(fr_result.description)
        
        # OI 分析
        if oi_series and price_series and len(oi_series) >= 3:
            oi_result = self.oi_signal.analyze(oi_series, price_series)
            
            if oi_result.structure == OIStructure.DEATH_TRIPLE:
                scores["bearish"] += 30
                warnings.append("OI死亡三连")
            elif oi_result.trend == OITrend.TOPPING:
                scores["bearish"] += 25
                warnings.append("价格新高但OI回落")
            elif oi_result.trend == OITrend.CLEAN_UPTREND:
                scores["bullish"] += 20
                reasons.append("价格+OI双新高，趋势健康")
            elif oi_result.trend == OITrend.V_REVERSAL:
                scores["bullish"] += 15
                reasons.append("可能V反")
            
            trend_parts.append(oi_result.description)
        
        return " | ".join(trend_parts) if trend_parts else "数据不足"
    
    def _analyze_extreme(
        self,
        top_ratio: Optional[float],
        retail_ratio: Optional[float],
        scores: Dict,
        reasons: List,
        warnings: List
    ) -> str:
        """分析短线极端信号"""
        
        if top_ratio is None:
            return "数据不足"
        
        ratio_result = self.ratio_signal.analyze(top_ratio, retail_ratio)
        
        # 顶级账户极端信号
        if ratio_result.top_level == TopRatioLevel.EXTREME_LONG:
            scores["bearish"] += 35
            warnings.append(f"顶级账户极端做多 ({top_ratio:.2f})")
        elif ratio_result.top_level == TopRatioLevel.HIGH_LONG:
            scores["bearish"] += 20
            warnings.append(f"顶级账户高度做多 ({top_ratio:.2f})")
        elif ratio_result.top_level == TopRatioLevel.EXTREME_SHORT:
            scores["bullish"] += 35
            reasons.append(f"顶级账户极端做空，反弹机会")
        
        # 散户极端信号
        if ratio_result.retail_level == RetailRatioLevel.EXTREME_LONG:
            scores["bearish"] += 20
            warnings.append("散户极端做多")
        elif ratio_result.retail_level == RetailRatioLevel.EXTREME_SHORT:
            scores["bullish"] += 20
            reasons.append("散户极端做空，反弹机会")
        
        return ratio_result.description
    
    def _analyze_timing(
        self,
        bids: Optional[List[tuple]],
        asks: Optional[List[tuple]],
        scores: Dict,
        reasons: List,
        warnings: List
    ) -> str:
        """分析执行时机信号"""
        
        if not bids or not asks:
            return "数据不足"
        
        ob_result = self.orderbook_signal.analyze(bids, asks)
        
        # 支撑阻力信号
        if ob_result.support_resist == SupportResistance.SUPPORT_DROP:
            scores["bearish"] += 10
            warnings.append("支撑位挂单撤掉")
        elif ob_result.support_resist == SupportResistance.RESIST_BREAK_READY:
            scores["bullish"] += 10
            reasons.append("阻力位真空，可能突破")
        elif ob_result.support_resist == SupportResistance.TRUE_SUPPORT:
            scores["bullish"] += 5
        elif ob_result.support_resist == SupportResistance.TRUE_RESIST:
            scores["bearish"] += 5
        
        # 买卖力量
        if ob_result.level == OrderbookLevel.STRONG_BID:
            scores["bullish"] += 5
        elif ob_result.level == OrderbookLevel.STRONG_ASK:
            scores["bearish"] += 5
        
        return ob_result.description
    
    def _make_decision(
        self,
        scores: Dict,
        phase: MarketPhase,
        warnings: List
    ) -> tuple:
        """
        综合打分做出决策
        
        Returns:
            (action, confidence, position_pct)
        """
        bullish = scores["bullish"]
        bearish = scores["bearish"]
        
        net_score = bullish - bearish
        
        # 置信度计算
        total = bullish + bearish
        if total > 0:
            confidence = min(100, abs(net_score) / total * 100 + 30)
        else:
            confidence = 30
        
        # 根据净分数决定操作
        if net_score >= 60:
            action = Action.STRONG_BUY
            position_pct = 90
        elif net_score >= 35:
            action = Action.BUY
            position_pct = 70
        elif net_score >= 15:
            action = Action.BUY
            position_pct = 50
        elif net_score >= -15:
            action = Action.HOLD
            position_pct = 30
        elif net_score >= -35:
            action = Action.REDUCE
            position_pct = 20
        elif net_score >= -60:
            action = Action.SELL
            position_pct = 10
        else:
            action = Action.SHORT
            position_pct = 0
        
        # 警告数量影响
        if len(warnings) >= 3:
            confidence = max(30, confidence - 20)
            if action in [Action.STRONG_BUY, Action.BUY]:
                position_pct = min(position_pct, 50)
        
        # 市场阶段修正
        if phase == MarketPhase.TOP and action == Action.STRONG_BUY:
            action = Action.HOLD
            position_pct = min(position_pct, 40)
            
        if phase == MarketPhase.BOTTOM and action == Action.SELL:
            action = Action.HOLD
            position_pct = max(position_pct, 30)
        
        return action, confidence, position_pct
    
    def _assess_risk(self, scores: Dict, warnings: List) -> int:
        """评估风险等级"""
        risk = 2  # 基础风险
        
        # 信号冲突增加风险
        if scores["bullish"] > 30 and scores["bearish"] > 30:
            risk += 1
        
        # 警告数量增加风险
        risk += min(2, len(warnings) // 2)
        
        return min(5, risk)


# 测试代码
def test():
    engine = DecisionEngine()
    
    print("=== Decision Engine Tests ===\n")
    
    # 场景1: 底部信号
    print("Scenario 1: Bottom Signal")
    decision1 = engine.decide(
        funding_rate=-0.0006,  # 极端负费率
        fear_greed=12,         # 极端恐惧
        etf_today=800,         # 大额流入
        top_ratio=0.35,        # 大户做空
        retail_ratio=0.25      # 散户绝望
    )
    print(decision1.to_message())
    print()
    
    # 场景2: 顶部信号
    print("Scenario 2: Top Signal")
    decision2 = engine.decide(
        funding_rate=0.0012,   # 极端正费率
        fear_greed=92,         # 极端贪婪
        etf_today=-200,        # 流出
        etf_recent=[-150, -180],  # 连续流出
        price_new_high=True,   # 价格新高
        top_ratio=3.2,         # 大户极端做多
        retail_ratio=7.5       # 散户疯狂
    )
    print(decision2.to_message())
    print()
    
    # 场景3: 中性
    print("Scenario 3: Neutral")
    decision3 = engine.decide(
        funding_rate=0.0002,
        fear_greed=55,
        top_ratio=1.2,
        retail_ratio=1.1
    )
    print(decision3.to_message())


if __name__ == "__main__":
    test()

