"""
全市场监控软件 - 主运行脚本
Crypto Market Monitor - Main Script

功能：
1. 定时采集市场数据
2. 生成交易信号
3. 综合决策
4. Telegram 通知

使用方法：
    python main.py                    # 运行监控
    python main.py --once             # 只运行一次
    python main.py --test             # 测试模式（不发送通知）
"""

import asyncio
import argparse
from datetime import datetime
from typing import Dict, List, Optional, Any
from loguru import logger
import sys

# 配置日志
logger.remove()
logger.add(
    sys.stdout,
    format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | {message}",
    level="INFO"
)
logger.add(
    "logs/monitor_{time:YYYY-MM-DD}.log",
    rotation="1 day",
    retention="30 days",
    level="DEBUG"
)

from config import config
from data_collector.binance_api import BinanceCollector
from data_collector.coinglass_api import AlternativeOICollector
from data_collector.sentiment import SentimentCollector
from data_collector.etf_data import ETFCollector
from signals.funding_signal import FundingSignal
from signals.oi_signal import OISignal
from signals.ratio_signal import RatioSignal
from signals.sentiment_signal import SentimentSignal
from signals.orderbook_signal import OrderbookSignal
from decision.engine import DecisionEngine, Action
from notifier.telegram import TelegramNotifier


class MarketMonitor:
    """
    市场监控器
    
    整合数据采集、信号生成、决策和通知
    """
    
    def __init__(self, test_mode: bool = False):
        self.test_mode = test_mode
        
        # 数据采集器
        self.binance = BinanceCollector()
        self.alt_oi = AlternativeOICollector()
        self.sentiment = SentimentCollector()
        self.etf = ETFCollector()
        
        # 信号生成器
        self.funding_signal = FundingSignal()
        self.oi_signal = OISignal()
        self.ratio_signal = RatioSignal()
        self.sentiment_signal = SentimentSignal()
        self.orderbook_signal = OrderbookSignal()
        
        # 决策引擎
        self.decision_engine = DecisionEngine()
        
        # 通知器
        self.notifier = TelegramNotifier()
        
        # 状态缓存
        self._last_signals: Dict[str, Dict] = {}
        self._last_decisions: Dict[str, Any] = {}
        
    async def close(self):
        """关闭所有连接"""
        await asyncio.gather(
            self.binance.close(),
            self.alt_oi.close(),
            self.sentiment.close(),
            self.etf.close(),
            self.notifier.close()
        )
    
    async def collect_data(self, symbol: str) -> Dict:
        """
        采集指定交易对的所有数据
        
        Args:
            symbol: 交易对，如 "BTCUSDT"
        
        Returns:
            包含所有数据的字典
        """
        logger.info(f"Collecting data for {symbol}...")
        
        # 并行采集数据
        results = await asyncio.gather(
            self.binance.get_all_data(symbol),
            self.sentiment.get_fear_greed_index(),
            return_exceptions=True
        )
        
        binance_data = results[0] if not isinstance(results[0], Exception) else {}
        fear_greed = results[1] if not isinstance(results[1], Exception) else None
        
        # 提取数据
        data = {
            "symbol": symbol,
            "timestamp": datetime.now().isoformat(),
            
            # 价格
            "klines": binance_data.get("klines"),
            "current_price": binance_data.get("klines", [{}])[-1].get("close") if binance_data.get("klines") else None,
            
            # 资金费率
            "funding_rate": binance_data.get("funding_rate", {}).get("funding_rate"),
            
            # OI
            "open_interest": binance_data.get("open_interest", {}).get("open_interest"),
            
            # 多空比
            "top_ratio": binance_data.get("top_ratio", {}).get("long_short_ratio"),
            "global_ratio": binance_data.get("global_ratio", {}).get("long_short_ratio"),
            
            # 盘口
            "orderbook": binance_data.get("orderbook"),
            
            # 情绪
            "fear_greed": fear_greed.get("value") if fear_greed else None,
            "fear_greed_classification": fear_greed.get("value_classification") if fear_greed else None,
        }
        
        logger.debug(f"Collected data: price={data['current_price']}, fr={data['funding_rate']}")
        
        return data
    
    def generate_signals(self, data: Dict) -> Dict:
        """
        根据数据生成所有信号
        
        Args:
            data: 采集的市场数据
        
        Returns:
            信号字典
        """
        signals = {
            "symbol": data["symbol"],
            "timestamp": data["timestamp"]
        }
        
        # 资金费率信号
        if data.get("funding_rate") is not None:
            fr_result = self.funding_signal.analyze(data["funding_rate"])
            signals["funding"] = {
                "level": fr_result.level.value,
                "rate": data["funding_rate"],
                "rate_pct": fr_result.funding_rate_pct,
                "description": fr_result.description,
                "action": fr_result.action_hint,
                "risk": fr_result.risk_level
            }
        
        # 多空比信号
        if data.get("top_ratio") is not None:
            ratio_result = self.ratio_signal.analyze(
                data["top_ratio"],
                data.get("global_ratio")
            )
            signals["ratio"] = {
                "top_level": ratio_result.top_level.value,
                "retail_level": ratio_result.retail_level.value,
                "combined": ratio_result.combined_signal,
                "description": ratio_result.description,
                "action": ratio_result.action_hint,
                "risk": ratio_result.risk_level
            }
        
        # 情绪信号
        if data.get("fear_greed") is not None:
            sentiment_result = self.sentiment_signal.analyze(data["fear_greed"])
            signals["sentiment"] = {
                "level": sentiment_result.level.value,
                "value": data["fear_greed"],
                "description": sentiment_result.description,
                "action": sentiment_result.action_hint,
                "contrarian_buy": sentiment_result.is_contrarian_buy,
                "contrarian_sell": sentiment_result.is_contrarian_sell
            }
        
        # 盘口信号
        if data.get("orderbook"):
            ob = data["orderbook"]
            ob_result = self.orderbook_signal.analyze(ob["bids"], ob["asks"])
            signals["orderbook"] = {
                "level": ob_result.level.value,
                "support_resist": ob_result.support_resist.value,
                "bid_ask_ratio": ob_result.bid_ask_ratio,
                "description": ob_result.description,
                "action": ob_result.action_hint
            }
        
        return signals
    
    def make_decision(self, data: Dict, signals: Dict):
        """
        根据数据和信号做出决策
        """
        # 准备OI和价格序列
        oi_series = None
        price_series = None
        
        if data.get("klines"):
            klines = data["klines"]
            price_series = [k["close"] for k in klines]
            # 暂时用单个OI值
            # TODO: 获取OI历史序列
        
        # 检查价格是否创新高
        price_new_high = False
        if price_series and len(price_series) > 1:
            price_new_high = price_series[-1] >= max(price_series[:-1]) * 0.999
        
        # 准备盘口数据
        bids = data.get("orderbook", {}).get("bids")
        asks = data.get("orderbook", {}).get("asks")
        
        decision = self.decision_engine.decide(
            funding_rate=data.get("funding_rate"),
            oi_series=oi_series,
            price_series=price_series,
            top_ratio=data.get("top_ratio"),
            retail_ratio=data.get("global_ratio"),
            etf_today=None,  # ETF需要手动更新
            fear_greed=data.get("fear_greed"),
            price_new_high=price_new_high,
            bids=bids,
            asks=asks
        )
        
        return decision
    
    async def check_and_notify(
        self, 
        symbol: str, 
        signals: Dict, 
        decision
    ):
        """
        检查信号变化并发送通知
        """
        if self.test_mode:
            logger.info("Test mode: skipping notifications")
            return
        
        # 检查是否有重要信号变化
        old_signals = self._last_signals.get(symbol, {})
        old_decision = self._last_decisions.get(symbol)
        
        should_notify = False
        notifications = []
        
        # 检查决策变化
        if old_decision:
            if decision.action != old_decision.action:
                should_notify = True
                notifications.append(
                    f"决策变化: {old_decision.action.value} → {decision.action.value}"
                )
        
        # 检查极端信号
        if signals.get("funding", {}).get("risk", 0) >= 4:
            should_notify = True
            notifications.append(
                f"资金费率警报: {signals['funding']['description']}"
            )
        
        if signals.get("ratio", {}).get("risk", 0) >= 4:
            should_notify = True
            notifications.append(
                f"多空比警报: {signals['ratio']['description']}"
            )
        
        if signals.get("sentiment", {}).get("contrarian_buy"):
            should_notify = True
            notifications.append("情绪极端恐惧，可能底部")
        
        if signals.get("sentiment", {}).get("contrarian_sell"):
            should_notify = True
            notifications.append("情绪极端贪婪，可能顶部")
        
        # 发送通知
        if should_notify and decision.action != Action.HOLD:
            logger.info(f"Sending notification for {symbol}")
            
            # 发送决策
            await self.notifier.send_decision(decision)
            
            # 发送警报
            for note in notifications[:3]:  # 最多3条
                await self.notifier.send_alert(
                    title=symbol,
                    message=note,
                    level="WARNING" if decision.risk_level >= 4 else "INFO"
                )
        
        # 更新缓存
        self._last_signals[symbol] = signals
        self._last_decisions[symbol] = decision
    
    async def run_once(self, symbols: List[str] = None):
        """
        运行一次监控
        """
        symbols = symbols or list(config.monitor.symbols)
        
        logger.info(f"Running monitor for: {symbols}")
        
        for symbol in symbols:
            try:
                # 采集数据
                data = await self.collect_data(symbol)
                
                # 生成信号
                signals = self.generate_signals(data)
                
                # 做出决策
                decision = self.make_decision(data, signals)
                
                # 打印结果
                self._print_summary(symbol, data, signals, decision)
                
                # 发送通知
                await self.check_and_notify(symbol, signals, decision)
                
            except Exception as e:
                logger.error(f"Error processing {symbol}: {e}")
                import traceback
                traceback.print_exc()
        
        logger.info("Monitor run completed")
    
    def _print_summary(
        self, 
        symbol: str, 
        data: Dict, 
        signals: Dict, 
        decision
    ):
        """打印摘要"""
        print("\n" + "="*60)
        print(f"📊 {symbol} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("="*60)
        
        # 价格
        if data.get("current_price"):
            print(f"💰 价格: ${data['current_price']:,.2f}")
        
        # 资金费率
        if signals.get("funding"):
            fr = signals["funding"]
            print(f"📈 资金费率: {fr['rate_pct']} - {fr['description']}")
        
        # 多空比
        if signals.get("ratio"):
            ratio = signals["ratio"]
            print(f"⚖️ 多空比: {ratio['description']}")
        
        # 情绪
        if signals.get("sentiment"):
            sent = signals["sentiment"]
            print(f"😊 情绪: {sent['value']} - {sent['description']}")
        
        # 盘口
        if signals.get("orderbook"):
            ob = signals["orderbook"]
            print(f"📖 盘口: {ob['description']}")
        
        print("-"*60)
        print(f"🎯 决策: {decision.action.value}")
        print(f"📊 置信度: {decision.confidence:.0f}%")
        print(f"💼 建议仓位: {decision.position_pct}%")
        print(f"⚠️ 风险等级: {decision.risk_level}/5")
        
        if decision.reasons:
            print("\n理由:")
            for r in decision.reasons[:3]:
                print(f"  • {r}")
        
        if decision.warnings:
            print("\n警告:")
            for w in decision.warnings[:3]:
                print(f"  ⚠️ {w}")
        
        print("="*60 + "\n")
    
    async def run_continuous(
        self, 
        symbols: List[str] = None,
        interval_seconds: int = 300
    ):
        """
        持续运行监控
        
        Args:
            symbols: 监控的交易对
            interval_seconds: 间隔秒数
        """
        symbols = symbols or list(config.monitor.symbols)
        
        logger.info(f"Starting continuous monitor for: {symbols}")
        logger.info(f"Interval: {interval_seconds} seconds")
        
        # 发送启动通知
        if not self.test_mode:
            await self.notifier.send_alert(
                title="市场监控启动",
                message=f"监控交易对: {', '.join(symbols)}\n间隔: {interval_seconds}秒",
                level="INFO"
            )
        
        try:
            while True:
                await self.run_once(symbols)
                logger.info(f"Sleeping for {interval_seconds} seconds...")
                await asyncio.sleep(interval_seconds)
                
        except KeyboardInterrupt:
            logger.info("Monitor stopped by user")
        except Exception as e:
            logger.error(f"Monitor error: {e}")
            if not self.test_mode:
                await self.notifier.send_alert(
                    title="监控错误",
                    message=str(e),
                    level="CRITICAL"
                )
        finally:
            await self.close()


async def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="Crypto Market Monitor")
    parser.add_argument("--once", action="store_true", help="Run once and exit")
    parser.add_argument("--test", action="store_true", help="Test mode (no notifications)")
    parser.add_argument("--symbols", nargs="+", default=["BTCUSDT", "ETHUSDT"], 
                        help="Symbols to monitor")
    parser.add_argument("--interval", type=int, default=300,
                        help="Interval in seconds (default: 300)")
    
    args = parser.parse_args()
    
    monitor = MarketMonitor(test_mode=args.test)
    
    try:
        if args.once:
            await monitor.run_once(args.symbols)
        else:
            await monitor.run_continuous(args.symbols, args.interval)
    finally:
        await monitor.close()


if __name__ == "__main__":
    asyncio.run(main())

