"""
CoinGlass API 数据采集器
采集：全市场OI数据、爆仓数据等

注意：CoinGlass 免费API有限制，部分数据可能需要付费
免费替代方案：使用 Binance OI 数据作为主要来源
"""

import asyncio
from typing import Dict, List, Optional, Any
from datetime import datetime
import aiohttp
from loguru import logger

import sys
sys.path.append('..')
from config import config


class CoinGlassCollector:
    """
    CoinGlass 数据采集器
    
    免费API限制：
    - 每分钟10次请求
    - 部分高级数据需要付费
    
    如果没有API Key，会尝试使用公开数据或备选方案
    """
    
    def __init__(self):
        self.base_url = config.coinglass.base_url
        self.api_key = config.coinglass.api_key
        self.session: Optional[aiohttp.ClientSession] = None
        
    async def _ensure_session(self):
        """确保会话存在"""
        if self.session is None or self.session.closed:
            headers = {}
            if self.api_key:
                headers["coinglassSecret"] = self.api_key
            self.session = aiohttp.ClientSession(headers=headers)
            
    async def close(self):
        """关闭会话"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def _get(self, endpoint: str, params: Dict = None) -> Optional[Dict]:
        """发送GET请求"""
        await self._ensure_session()
        url = f"{self.base_url}{endpoint}"
        
        try:
            async with self.session.get(url, params=params, timeout=15) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if data.get("code") == "0" or data.get("success"):
                        return data.get("data", data)
                    else:
                        logger.warning(f"CoinGlass API error: {data}")
                        return None
                elif resp.status == 429:
                    logger.warning("CoinGlass rate limit exceeded")
                    return None
                else:
                    logger.warning(f"CoinGlass API error: {resp.status}")
                    return None
        except Exception as e:
            logger.error(f"CoinGlass API request failed: {e}")
            return None
    
    # ==================== 全市场 OI ====================
    
    async def get_aggregated_oi(self, symbol: str = "BTC") -> Optional[Dict]:
        """
        获取全市场聚合OI数据
        
        注意：这是CoinGlass的核心价值 - 聚合所有交易所的OI
        免费API可能有限制
        """
        data = await self._get("/open_interest", {"symbol": symbol})
        
        if data:
            return {
                "symbol": symbol,
                "total_oi": data.get("openInterest"),
                "total_oi_usd": data.get("openInterestUsd"),
                "exchanges": data.get("list", []),
                "timestamp": datetime.now().isoformat()
            }
        return None
    
    async def get_oi_history(
        self, 
        symbol: str = "BTC",
        interval: str = "h1"  # h1, h4, h12, d1
    ) -> Optional[List[Dict]]:
        """获取OI历史数据"""
        data = await self._get("/open_interest_history", {
            "symbol": symbol,
            "interval": interval
        })
        
        if data and isinstance(data, list):
            return [
                {
                    "timestamp": item.get("t") or item.get("timestamp"),
                    "open_interest": item.get("o") or item.get("openInterest"),
                    "price": item.get("p") or item.get("price")
                }
                for item in data
            ]
        return None
    
    # ==================== 爆仓数据 ====================
    
    async def get_liquidations(
        self, 
        symbol: str = "BTC",
        interval: str = "h1"
    ) -> Optional[Dict]:
        """
        获取爆仓数据
        
        这对于理解市场极端情况很有价值
        """
        data = await self._get("/liquidation_history", {
            "symbol": symbol,
            "interval": interval
        })
        
        if data:
            return {
                "symbol": symbol,
                "liquidations": data,
                "timestamp": datetime.now().isoformat()
            }
        return None
    
    async def get_liquidation_aggregated(self, symbol: str = "BTC") -> Optional[Dict]:
        """获取聚合爆仓数据"""
        data = await self._get("/liquidation", {"symbol": symbol})
        
        if data:
            return {
                "symbol": symbol,
                "long_liquidations": data.get("longLiquidationUsd", 0),
                "short_liquidations": data.get("shortLiquidationUsd", 0),
                "total_liquidations": data.get("totalLiquidationUsd", 0),
                "timestamp": datetime.now().isoformat()
            }
        return None
    
    # ==================== 资金费率（全市场） ====================
    
    async def get_funding_rate_aggregated(self, symbol: str = "BTC") -> Optional[Dict]:
        """
        获取全市场加权平均资金费率
        比单交易所的数据更有参考价值
        """
        data = await self._get("/funding", {"symbol": symbol})
        
        if data:
            return {
                "symbol": symbol,
                "weighted_funding_rate": data.get("avgFundingRate"),
                "exchanges": data.get("list", []),
                "timestamp": datetime.now().isoformat()
            }
        return None


class AlternativeOICollector:
    """
    备选OI数据采集器
    
    当CoinGlass不可用时，可以使用以下免费数据源：
    1. Binance OI（单交易所，但是最大的）
    2. 多个交易所API聚合
    """
    
    def __init__(self):
        self.session: Optional[aiohttp.ClientSession] = None
        # 免费的交易所OI API端点
        self.exchanges = {
            "binance": "https://fapi.binance.com/fapi/v1/openInterest",
            "okx": "https://www.okx.com/api/v5/public/open-interest",
            "bybit": "https://api.bybit.com/v5/market/open-interest"
        }
        
    async def _ensure_session(self):
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
            
    async def close(self):
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def get_binance_oi(self, symbol: str = "BTCUSDT") -> Optional[float]:
        """获取Binance OI"""
        await self._ensure_session()
        try:
            async with self.session.get(
                self.exchanges["binance"],
                params={"symbol": symbol}
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return float(data.get("openInterest", 0))
        except Exception as e:
            logger.error(f"Binance OI fetch failed: {e}")
        return None
    
    async def get_okx_oi(self, symbol: str = "BTC-USDT-SWAP") -> Optional[float]:
        """获取OKX OI"""
        await self._ensure_session()
        try:
            async with self.session.get(
                self.exchanges["okx"],
                params={"instType": "SWAP", "instId": symbol}
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if data.get("data"):
                        return float(data["data"][0].get("oi", 0))
        except Exception as e:
            logger.error(f"OKX OI fetch failed: {e}")
        return None
    
    async def get_bybit_oi(
        self, 
        symbol: str = "BTCUSDT",
        category: str = "linear"
    ) -> Optional[float]:
        """获取Bybit OI"""
        await self._ensure_session()
        try:
            async with self.session.get(
                self.exchanges["bybit"],
                params={"category": category, "symbol": symbol}
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if data.get("result", {}).get("list"):
                        return float(data["result"]["list"][0].get("openInterest", 0))
        except Exception as e:
            logger.error(f"Bybit OI fetch failed: {e}")
        return None
    
    async def get_aggregated_oi(self, base_symbol: str = "BTC") -> Dict[str, Any]:
        """
        从多个交易所获取并聚合OI数据
        """
        symbol_map = {
            "BTC": {
                "binance": "BTCUSDT",
                "okx": "BTC-USDT-SWAP",
                "bybit": "BTCUSDT"
            },
            "ETH": {
                "binance": "ETHUSDT",
                "okx": "ETH-USDT-SWAP", 
                "bybit": "ETHUSDT"
            }
        }
        
        symbols = symbol_map.get(base_symbol, symbol_map["BTC"])
        
        results = await asyncio.gather(
            self.get_binance_oi(symbols["binance"]),
            self.get_okx_oi(symbols["okx"]),
            self.get_bybit_oi(symbols["bybit"]),
            return_exceptions=True
        )
        
        oi_data = {
            "binance": results[0] if not isinstance(results[0], Exception) else None,
            "okx": results[1] if not isinstance(results[1], Exception) else None,
            "bybit": results[2] if not isinstance(results[2], Exception) else None
        }
        
        # 计算总OI（只统计成功获取的）
        valid_oi = [v for v in oi_data.values() if v is not None]
        total_oi = sum(valid_oi) if valid_oi else None
        
        return {
            "symbol": base_symbol,
            "exchanges": oi_data,
            "total_oi": total_oi,
            "data_sources": len(valid_oi),
            "timestamp": datetime.now().isoformat()
        }


# 测试代码
async def test():
    # 测试备选OI采集器（不需要API Key）
    alt_collector = AlternativeOICollector()
    try:
        print("=== Alternative OI Collector ===")
        data = await alt_collector.get_aggregated_oi("BTC")
        print(f"BTC OI Data: {data}")
        
        data = await alt_collector.get_aggregated_oi("ETH")
        print(f"ETH OI Data: {data}")
    finally:
        await alt_collector.close()
    
    # 测试CoinGlass（需要API Key）
    if config.coinglass.api_key:
        cg_collector = CoinGlassCollector()
        try:
            print("\n=== CoinGlass Collector ===")
            oi = await cg_collector.get_aggregated_oi("BTC")
            print(f"CoinGlass BTC OI: {oi}")
        finally:
            await cg_collector.close()
    else:
        print("\nCoinGlass API Key not set, skipping CoinGlass test")


if __name__ == "__main__":
    asyncio.run(test())

