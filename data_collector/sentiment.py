"""
市场情绪数据采集器

数据来源：
1. Alternative.me - 恐惧贪婪指数（免费）
2. 其他情绪指标

恐惧贪婪指数 API 是完全免费的
"""

import asyncio
from typing import Dict, List, Optional, Any
from datetime import datetime
import aiohttp
from loguru import logger

import sys
sys.path.append('..')
from config import config


class SentimentCollector:
    """
    市场情绪数据采集器
    
    主要指标：
    1. Fear & Greed Index (恐惧贪婪指数)
       - 0-24: 极端恐惧
       - 25-49: 恐惧
       - 50-74: 贪婪
       - 75-100: 极端贪婪
    """
    
    def __init__(self):
        self.fear_greed_url = config.alternative.fear_greed_url
        self.session: Optional[aiohttp.ClientSession] = None
        
        # 缓存（恐惧贪婪指数更新不频繁）
        self._cache: Optional[Dict] = None
        self._cache_time: Optional[datetime] = None
        self._cache_ttl = 1800  # 30分钟缓存
        
    async def _ensure_session(self):
        """确保会话存在"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
            
    async def close(self):
        """关闭会话"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    def _is_cache_valid(self) -> bool:
        """检查缓存是否有效"""
        if self._cache_time is None or self._cache is None:
            return False
        return (datetime.now() - self._cache_time).seconds < self._cache_ttl
    
    # ==================== 恐惧贪婪指数 ====================
    
    async def get_fear_greed_index(self, limit: int = 1) -> Optional[Dict]:
        """
        获取恐惧贪婪指数
        
        API完全免费，无需API Key
        
        Returns:
            {
                "value": 75,           # 0-100
                "value_classification": "Greed",  # Extreme Fear, Fear, Neutral, Greed, Extreme Greed
                "timestamp": "...",
                "time_until_update": "..."  # 下次更新时间
            }
        """
        # 检查缓存
        if limit == 1 and self._is_cache_valid():
            return self._cache
        
        await self._ensure_session()
        
        try:
            params = {"limit": limit, "format": "json"}
            async with self.session.get(
                self.fear_greed_url,
                params=params,
                timeout=10
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if data.get("data"):
                        result = self._parse_fear_greed_data(data)
                        
                        # 更新缓存
                        if limit == 1:
                            self._cache = result
                            self._cache_time = datetime.now()
                        
                        return result
        except Exception as e:
            logger.error(f"Fear & Greed Index fetch failed: {e}")
        
        return None
    
    def _parse_fear_greed_data(self, data: Dict) -> Dict:
        """解析恐惧贪婪指数数据"""
        items = data.get("data", [])
        
        if not items:
            return None
        
        latest = items[0]
        
        result = {
            "value": int(latest["value"]),
            "value_classification": latest["value_classification"],
            "timestamp": datetime.fromtimestamp(
                int(latest["timestamp"])
            ).isoformat(),
            "time_until_update": latest.get("time_until_update"),
            "fetched_at": datetime.now().isoformat()
        }
        
        # 如果有历史数据
        if len(items) > 1:
            result["history"] = [
                {
                    "value": int(item["value"]),
                    "classification": item["value_classification"],
                    "timestamp": datetime.fromtimestamp(
                        int(item["timestamp"])
                    ).isoformat()
                }
                for item in items
            ]
        
        return result
    
    async def get_fear_greed_history(self, days: int = 30) -> Optional[List[Dict]]:
        """
        获取恐惧贪婪指数历史
        
        Args:
            days: 获取多少天的历史数据
        """
        data = await self.get_fear_greed_index(limit=days)
        
        if data and "history" in data:
            return data["history"]
        elif data:
            return [data]  # 只有当天数据
        
        return None
    
    # ==================== 辅助分析方法 ====================
    
    def analyze_sentiment_trend(self, history: List[Dict]) -> Dict:
        """
        分析情绪趋势
        
        Args:
            history: 历史数据列表
        """
        if not history or len(history) < 2:
            return {"trend": "INSUFFICIENT_DATA"}
        
        values = [item["value"] for item in history]
        
        # 当前值
        current = values[0]
        
        # 7天平均（如果有）
        avg_7d = sum(values[:7]) / min(7, len(values))
        
        # 趋势判断
        if len(values) >= 7:
            recent_avg = sum(values[:3]) / 3
            older_avg = sum(values[3:7]) / min(4, len(values) - 3)
            
            if recent_avg > older_avg + 10:
                trend = "RISING"
            elif recent_avg < older_avg - 10:
                trend = "FALLING"
            else:
                trend = "STABLE"
        else:
            trend = "UNKNOWN"
        
        # 极端值检测
        extremes = {
            "has_extreme_fear": any(v <= 10 for v in values[:7]),
            "has_extreme_greed": any(v >= 90 for v in values[:7]),
            "days_since_extreme_fear": self._days_since_value(values, 10, "below"),
            "days_since_extreme_greed": self._days_since_value(values, 90, "above")
        }
        
        return {
            "current": current,
            "avg_7d": round(avg_7d, 1),
            "trend": trend,
            "extremes": extremes,
            "min_7d": min(values[:7]) if len(values) >= 7 else min(values),
            "max_7d": max(values[:7]) if len(values) >= 7 else max(values)
        }
    
    def _days_since_value(
        self, 
        values: List[int], 
        threshold: int, 
        direction: str
    ) -> Optional[int]:
        """计算距离某个阈值的天数"""
        for i, v in enumerate(values):
            if direction == "below" and v <= threshold:
                return i
            elif direction == "above" and v >= threshold:
                return i
        return None
    
    def classify_sentiment(self, value: int) -> str:
        """
        根据数值给出情绪分类
        使用我们自己的阈值
        """
        thresholds = config.sentiment
        
        if value >= thresholds.extreme_greed:
            return "EXTREME_GREED"
        elif value >= thresholds.greed:
            return "GREED"
        elif value >= thresholds.healthy_max:
            return "SLIGHTLY_GREEDY"
        elif value >= thresholds.healthy_min:
            return "NEUTRAL"
        elif value >= thresholds.fear:
            return "FEAR"
        elif value >= thresholds.extreme_fear:
            return "EXTREME_FEAR"
        else:
            return "PANIC"  # < 10


# 测试代码
async def test():
    collector = SentimentCollector()
    try:
        print("=== Sentiment Data Collector ===")
        
        # 获取当前恐惧贪婪指数
        fg = await collector.get_fear_greed_index()
        print(f"Fear & Greed Index: {fg}")
        
        # 获取历史数据
        history = await collector.get_fear_greed_history(days=7)
        if history:
            print(f"\nHistory (last 7 days):")
            for item in history:
                print(f"  {item['timestamp']}: {item['value']} ({item['classification']})")
        
        # 分析趋势
        if history:
            trend = collector.analyze_sentiment_trend(history)
            print(f"\nTrend Analysis: {trend}")
        
        # 分类测试
        print(f"\nClassification Examples:")
        for v in [5, 15, 35, 50, 70, 85, 95]:
            print(f"  {v}: {collector.classify_sentiment(v)}")
        
    finally:
        await collector.close()


if __name__ == "__main__":
    asyncio.run(test())

