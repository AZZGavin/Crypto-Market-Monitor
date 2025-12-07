"""
全市场监控软件配置文件
Market Monitor Configuration
"""

import os
from dataclasses import dataclass
from typing import Optional

# ==================== API 配置 ====================

@dataclass
class BinanceConfig:
    """Binance API 配置 - 免费公开API，无需API Key"""
    base_url: str = "https://fapi.binance.com"  # 期货API
    spot_url: str = "https://api.binance.com"    # 现货API
    
@dataclass
class CoinGlassConfig:
    """CoinGlass API 配置 - 免费版有限制"""
    base_url: str = "https://open-api.coinglass.com/public/v2"
    api_key: str = os.getenv("COINGLASS_API_KEY", "")  # 可选，免费tier
    
@dataclass
class AlternativeConfig:
    """Alternative.me API - 恐惧贪婪指数（完全免费）"""
    fear_greed_url: str = "https://api.alternative.me/fng/"
    
@dataclass
class TelegramConfig:
    """Telegram 通知配置"""
    bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    chat_id: str = os.getenv("TELEGRAM_CHAT_ID", "")
    enabled: bool = bool(os.getenv("TELEGRAM_BOT_TOKEN"))


# ==================== 监控参数配置 ====================

@dataclass
class MonitorConfig:
    """监控参数"""
    # 监控的交易对
    symbols: tuple = ("BTCUSDT", "ETHUSDT")
    
    # 数据采集间隔（秒）
    funding_interval: int = 60 * 5        # 资金费率：5分钟
    oi_interval: int = 60 * 5             # OI：5分钟
    ratio_interval: int = 60 * 5          # 多空比：5分钟
    orderbook_interval: int = 30          # 盘口：30秒
    sentiment_interval: int = 60 * 60     # 恐惧贪婪：1小时
    etf_interval: int = 60 * 60           # ETF：1小时
    kline_interval: int = 60              # K线：1分钟
    
    # 历史数据天数
    history_days: int = 30


# ==================== 信号阈值配置 ====================

@dataclass
class FundingThresholds:
    """资金费率阈值"""
    extreme_pos: float = 0.001      # >= +0.10% 极端正费率
    high_pos: float = 0.0007        # >= +0.07% 高烧
    mid_pos: float = 0.0003         # >= +0.03% 正常偏高
    healthy_min: float = 0.0        # >= 0% 健康区间
    light_neg: float = -0.0004      # >= -0.04% 轻度负费率
    # < -0.04% 极端负费率


@dataclass  
class OIThresholds:
    """OI阈值"""
    spike_up_pct: float = 0.15      # 单日暴涨 ≥ 15%
    spike_down_pct: float = -0.12   # 单日暴跌 ≤ -12%
    price_new_high_tolerance: float = 0.999  # 价格新高容差
    price_dump_pct: float = 0.97    # 价格暴跌阈值 (跌幅>3%)


@dataclass
class RatioThresholds:
    """多空比阈值"""
    # 顶级账户比
    top_extreme_long: float = 3.0   # 必炸多头
    top_high_long: float = 2.5      # 减仓70%
    top_extreme_short: float = 0.4  # 空头必炸
    
    # 散户比
    retail_extreme_long: float = 7.0  # 散户发疯
    retail_extreme_short: float = 0.2 # 散户绝望


@dataclass
class ETFThresholds:
    """ETF资金流阈值（单位：亿美元）"""
    super_inflow: float = 10.0      # 超级底
    strong_inflow: float = 5.0      # 中短期底
    continuous_outflow_days: int = 3  # 连续流出天数
    continuous_outflow_amount: float = 3.0  # 连续流出金额


@dataclass
class SentimentThresholds:
    """恐惧贪婪指数阈值"""
    extreme_greed: int = 90         # 极端贪婪
    greed: int = 75                 # 贪婪
    healthy_max: int = 60           # 健康区间上限
    healthy_min: int = 40           # 健康区间下限
    fear: int = 20                  # 恐惧
    extreme_fear: int = 10          # 极端恐惧


@dataclass
class OrderbookThresholds:
    """盘口阈值"""
    support_drop_pct: float = 0.70  # 支撑位挂单撤掉 >70%
    depth_levels: int = 20          # 盘口深度层数


# ==================== 全局配置实例 ====================

class Config:
    """全局配置"""
    binance = BinanceConfig()
    coinglass = CoinGlassConfig()
    alternative = AlternativeConfig()
    telegram = TelegramConfig()
    monitor = MonitorConfig()
    
    # 信号阈值
    funding = FundingThresholds()
    oi = OIThresholds()
    ratio = RatioThresholds()
    etf = ETFThresholds()
    sentiment = SentimentThresholds()
    orderbook = OrderbookThresholds()


# 全局配置实例
config = Config()

