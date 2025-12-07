"""
ETF 资金流数据采集器

数据来源：
1. SosoValue API (如果有)
2. Farside Investors 网页抓取
3. 备用：手动数据输入

注意：ETF数据通常是日更新，不需要高频采集
"""

import asyncio
from typing import Dict, List, Optional, Any
from datetime import datetime, date, timedelta
import aiohttp
from loguru import logger
import re

import sys
sys.path.append('..')
from config import config


class ETFCollector:
    """
    ETF 资金流数据采集器
    
    主要追踪：
    - BTC 现货ETF（如 IBIT, FBTC, GBTC 等）
    - ETH 现货ETF
    """
    
    def __init__(self):
        self.session: Optional[aiohttp.ClientSession] = None
        
        # SosoValue API（如果可用）
        self.sosovalue_url = "https://api.sosovalue.com"
        
        # Farside Investors（备用）
        self.farside_url = "https://farside.co.uk/bitcoin-etf-flow-all-data/"
        
        # 缓存ETF数据（因为日更新）
        self._cache: Dict[str, Any] = {}
        self._cache_time: Optional[datetime] = None
        self._cache_ttl = 3600  # 1小时缓存
        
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
        if self._cache_time is None:
            return False
        return (datetime.now() - self._cache_time).seconds < self._cache_ttl
    
    # ==================== SosoValue API ====================
    
    async def get_btc_etf_flow_sosovalue(self) -> Optional[Dict]:
        """
        从SosoValue获取BTC ETF资金流
        
        注意：这个API可能需要付费或有访问限制
        如果失败，会fallback到其他方案
        """
        await self._ensure_session()
        
        try:
            # SosoValue可能的API端点（需要验证）
            url = f"{self.sosovalue_url}/v1/etf/btc/flow"
            async with self.session.get(url, timeout=15) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return self._parse_sosovalue_data(data)
        except Exception as e:
            logger.debug(f"SosoValue API not available: {e}")
        
        return None
    
    def _parse_sosovalue_data(self, data: Dict) -> Dict:
        """解析SosoValue数据"""
        # 根据实际API响应格式调整
        return {
            "source": "sosovalue",
            "date": date.today().isoformat(),
            "total_flow": data.get("totalFlow", 0),
            "etfs": data.get("etfs", []),
            "timestamp": datetime.now().isoformat()
        }
    
    # ==================== 手动/模拟数据 ====================
    
    async def get_btc_etf_flow(self) -> Dict:
        """
        获取BTC ETF资金流数据
        
        优先使用API，如果不可用则返回需要手动更新的结构
        """
        # 检查缓存
        if self._is_cache_valid() and "btc_etf" in self._cache:
            return self._cache["btc_etf"]
        
        # 尝试从SosoValue获取
        data = await self.get_btc_etf_flow_sosovalue()
        
        if data:
            self._cache["btc_etf"] = data
            self._cache_time = datetime.now()
            return data
        
        # 返回模拟/待更新的数据结构
        return self._get_placeholder_data("BTC")
    
    async def get_eth_etf_flow(self) -> Dict:
        """获取ETH ETF资金流数据"""
        if self._is_cache_valid() and "eth_etf" in self._cache:
            return self._cache["eth_etf"]
        
        # ETH ETF可能数据较少
        return self._get_placeholder_data("ETH")
    
    def _get_placeholder_data(self, symbol: str) -> Dict:
        """
        返回占位数据结构
        
        实际使用时，可以：
        1. 手动更新这些数据
        2. 从网页抓取
        3. 使用第三方数据服务
        """
        return {
            "source": "manual",
            "symbol": symbol,
            "date": date.today().isoformat(),
            "total_flow_usd": None,  # 需要手动填入（单位：百万美元）
            "is_placeholder": True,
            "etfs": [
                # BTC ETFs
                {"name": "IBIT", "flow": None},  # BlackRock
                {"name": "FBTC", "flow": None},  # Fidelity
                {"name": "GBTC", "flow": None},  # Grayscale (通常流出)
                {"name": "ARKB", "flow": None},  # ARK
                {"name": "BITB", "flow": None},  # Bitwise
            ] if symbol == "BTC" else [
                # ETH ETFs
                {"name": "ETHA", "flow": None},  # BlackRock
                {"name": "FETH", "flow": None},  # Fidelity
                {"name": "ETHE", "flow": None},  # Grayscale
            ],
            "note": "Data needs manual update or API configuration",
            "timestamp": datetime.now().isoformat()
        }
    
    # ==================== 数据更新方法 ====================
    
    def update_etf_data(
        self, 
        symbol: str,
        date_str: str,
        total_flow: float,
        etf_flows: Optional[Dict[str, float]] = None
    ):
        """
        手动更新ETF数据
        
        Args:
            symbol: "BTC" 或 "ETH"
            date_str: 日期 "YYYY-MM-DD"
            total_flow: 总净流入/流出（百万美元，负数表示流出）
            etf_flows: 各ETF的流入/流出 {"IBIT": 100, "GBTC": -50, ...}
        """
        cache_key = f"{symbol.lower()}_etf"
        
        self._cache[cache_key] = {
            "source": "manual",
            "symbol": symbol,
            "date": date_str,
            "total_flow_usd": total_flow,
            "is_placeholder": False,
            "etfs": etf_flows or {},
            "timestamp": datetime.now().isoformat()
        }
        self._cache_time = datetime.now()
        
        logger.info(f"Updated {symbol} ETF data: {total_flow}M USD on {date_str}")
    
    def get_recent_flows(self, symbol: str = "BTC", days: int = 7) -> List[Dict]:
        """
        获取最近几天的资金流数据
        
        注意：这需要持久化存储来实现
        目前返回模拟数据结构
        """
        # 这里应该从数据库读取历史数据
        # 暂时返回模拟结构
        return [
            {
                "date": (date.today() - timedelta(days=i)).isoformat(),
                "flow": None,
                "note": "Historical data needs database"
            }
            for i in range(days)
        ]
    
    def calculate_flow_signals(self, recent_flows: List[float]) -> Dict:
        """
        根据最近的资金流计算信号
        
        Args:
            recent_flows: 最近几天的资金流列表（最新的在前）
        """
        if not recent_flows or len(recent_flows) < 3:
            return {"signal": "INSUFFICIENT_DATA"}
        
        today_flow = recent_flows[0]
        
        # 检查连续流出
        consecutive_outflow = all(f < 0 for f in recent_flows[:3])
        total_outflow_3d = sum(recent_flows[:3]) if consecutive_outflow else 0
        
        signals = {
            "today_flow": today_flow,
            "is_super_inflow": today_flow >= 1000,  # 10亿美元
            "is_strong_inflow": today_flow >= 500,   # 5亿美元
            "is_consecutive_outflow": consecutive_outflow,
            "outflow_3d_total": total_outflow_3d,
            "is_warning_outflow": consecutive_outflow and abs(total_outflow_3d) >= 300
        }
        
        return signals


# ==================== Web Scraper (备用) ====================

class FarsideScraper:
    """
    Farside Investors 网页抓取器
    
    注意：网页抓取可能因网站结构变化而失效
    仅作为备用方案
    """
    
    def __init__(self):
        self.url = "https://farside.co.uk/bitcoin-etf-flow-all-data/"
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def _ensure_session(self):
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
    
    async def close(self):
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def fetch_data(self) -> Optional[str]:
        """获取网页内容"""
        await self._ensure_session()
        
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"
            }
            async with self.session.get(
                self.url, 
                headers=headers,
                timeout=30
            ) as resp:
                if resp.status == 200:
                    return await resp.text()
        except Exception as e:
            logger.error(f"Farside fetch failed: {e}")
        
        return None
    
    async def parse_latest_flow(self) -> Optional[Dict]:
        """
        解析最新的ETF资金流数据
        
        注意：需要根据实际网页结构实现
        """
        html = await self.fetch_data()
        if not html:
            return None
        
        # TODO: 实现HTML解析
        # 这里需要使用BeautifulSoup等库来解析
        # 由于网页结构可能变化，暂时不实现
        
        logger.warning("Farside scraper not implemented yet")
        return None


# 测试代码
async def test():
    collector = ETFCollector()
    try:
        print("=== ETF Data Collector ===")
        
        btc_data = await collector.get_btc_etf_flow()
        print(f"BTC ETF Data: {btc_data}")
        
        # 手动更新示例
        collector.update_etf_data(
            symbol="BTC",
            date_str="2024-01-15",
            total_flow=500,  # 5亿美元流入
            etf_flows={"IBIT": 300, "FBTC": 200, "GBTC": -100}
        )
        
        btc_data = await collector.get_btc_etf_flow()
        print(f"Updated BTC ETF Data: {btc_data}")
        
    finally:
        await collector.close()


if __name__ == "__main__":
    asyncio.run(test())

