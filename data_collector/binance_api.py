"""
Binance API 数据采集器
采集：资金费率、盘口深度、多空比、K线数据
所有API均为公开免费API，无需API Key
"""

import asyncio
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import aiohttp
from loguru import logger

import sys
sys.path.append('..')
from config import config


class BinanceCollector:
    """Binance 数据采集器"""
    
    def __init__(self):
        self.futures_url = config.binance.base_url
        self.spot_url = config.binance.spot_url
        self.session: Optional[aiohttp.ClientSession] = None
        
    async def _ensure_session(self):
        """确保会话存在"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
            
    async def close(self):
        """关闭会话"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def _get(self, url: str, params: Dict = None) -> Optional[Dict]:
        """发送GET请求"""
        await self._ensure_session()
        try:
            async with self.session.get(url, params=params, timeout=10) as resp:
                if resp.status == 200:
                    return await resp.json()
                else:
                    logger.warning(f"Binance API error: {resp.status} - {await resp.text()}")
                    return None
        except Exception as e:
            logger.error(f"Binance API request failed: {e}")
            return None
    
    # ==================== 资金费率 ====================
    
    async def get_funding_rate(self, symbol: str) -> Optional[Dict]:
        """
        获取当前资金费率
        
        Returns:
            {
                "symbol": "BTCUSDT",
                "funding_rate": 0.0001,  # 小数形式
                "funding_time": 1699999999999,
                "next_funding_time": 1700003599999
            }
        """
        url = f"{self.futures_url}/fapi/v1/premiumIndex"
        data = await self._get(url, {"symbol": symbol})
        
        if data:
            return {
                "symbol": data["symbol"],
                "funding_rate": float(data["lastFundingRate"]),
                "mark_price": float(data["markPrice"]),
                "index_price": float(data["indexPrice"]),
                "next_funding_time": int(data["nextFundingTime"]),
                "timestamp": datetime.now().isoformat()
            }
        return None
    
    async def get_funding_rate_history(
        self, 
        symbol: str, 
        limit: int = 100
    ) -> Optional[List[Dict]]:
        """
        获取资金费率历史
        """
        url = f"{self.futures_url}/fapi/v1/fundingRate"
        data = await self._get(url, {"symbol": symbol, "limit": limit})
        
        if data:
            return [
                {
                    "symbol": item["symbol"],
                    "funding_rate": float(item["fundingRate"]),
                    "funding_time": int(item["fundingTime"]),
                    "timestamp": datetime.fromtimestamp(
                        int(item["fundingTime"]) / 1000
                    ).isoformat()
                }
                for item in data
            ]
        return None
    
    # ==================== 未平仓合约 OI ====================
    
    async def get_open_interest(self, symbol: str) -> Optional[Dict]:
        """
        获取当前未平仓合约数量
        """
        url = f"{self.futures_url}/fapi/v1/openInterest"
        data = await self._get(url, {"symbol": symbol})
        
        if data:
            return {
                "symbol": data["symbol"],
                "open_interest": float(data["openInterest"]),
                "timestamp": datetime.now().isoformat()
            }
        return None
    
    async def get_open_interest_history(
        self, 
        symbol: str, 
        period: str = "5m",
        limit: int = 500
    ) -> Optional[List[Dict]]:
        """
        获取OI历史数据
        period: 5m, 15m, 30m, 1h, 2h, 4h, 6h, 12h, 1d
        """
        url = f"{self.futures_url}/futures/data/openInterestHist"
        data = await self._get(url, {
            "symbol": symbol,
            "period": period,
            "limit": limit
        })
        
        if data:
            return [
                {
                    "symbol": item["symbol"],
                    "open_interest": float(item["sumOpenInterest"]),
                    "open_interest_value": float(item["sumOpenInterestValue"]),
                    "timestamp": datetime.fromtimestamp(
                        int(item["timestamp"]) / 1000
                    ).isoformat()
                }
                for item in data
            ]
        return None
    
    # ==================== 多空持仓比 ====================
    
    async def get_long_short_ratio_top_accounts(
        self, 
        symbol: str, 
        period: str = "5m",
        limit: int = 30
    ) -> Optional[List[Dict]]:
        """
        获取顶级账户多空持仓比
        这是大户的持仓比例
        """
        url = f"{self.futures_url}/futures/data/topLongShortAccountRatio"
        data = await self._get(url, {
            "symbol": symbol,
            "period": period,
            "limit": limit
        })
        
        if data:
            return [
                {
                    "symbol": symbol,
                    "long_ratio": float(item["longAccount"]),
                    "short_ratio": float(item["shortAccount"]),
                    "long_short_ratio": float(item["longShortRatio"]),
                    "timestamp": datetime.fromtimestamp(
                        int(item["timestamp"]) / 1000
                    ).isoformat()
                }
                for item in data
            ]
        return None
    
    async def get_long_short_ratio_top_positions(
        self, 
        symbol: str, 
        period: str = "5m",
        limit: int = 30
    ) -> Optional[List[Dict]]:
        """
        获取顶级账户持仓量多空比
        """
        url = f"{self.futures_url}/futures/data/topLongShortPositionRatio"
        data = await self._get(url, {
            "symbol": symbol,
            "period": period,
            "limit": limit
        })
        
        if data:
            return [
                {
                    "symbol": symbol,
                    "long_ratio": float(item["longAccount"]),
                    "short_ratio": float(item["shortAccount"]),
                    "long_short_ratio": float(item["longShortRatio"]),
                    "timestamp": datetime.fromtimestamp(
                        int(item["timestamp"]) / 1000
                    ).isoformat()
                }
                for item in data
            ]
        return None
    
    async def get_long_short_ratio_global(
        self, 
        symbol: str, 
        period: str = "5m",
        limit: int = 30
    ) -> Optional[List[Dict]]:
        """
        获取全网多空持仓人数比（散户比）
        """
        url = f"{self.futures_url}/futures/data/globalLongShortAccountRatio"
        data = await self._get(url, {
            "symbol": symbol,
            "period": period,
            "limit": limit
        })
        
        if data:
            return [
                {
                    "symbol": symbol,
                    "long_ratio": float(item["longAccount"]),
                    "short_ratio": float(item["shortAccount"]),
                    "long_short_ratio": float(item["longShortRatio"]),
                    "timestamp": datetime.fromtimestamp(
                        int(item["timestamp"]) / 1000
                    ).isoformat()
                }
                for item in data
            ]
        return None
    
    # ==================== 盘口深度 ====================
    
    async def get_orderbook(
        self, 
        symbol: str, 
        limit: int = 20
    ) -> Optional[Dict]:
        """
        获取盘口深度数据
        limit: 5, 10, 20, 50, 100, 500, 1000
        """
        url = f"{self.futures_url}/fapi/v1/depth"
        data = await self._get(url, {"symbol": symbol, "limit": limit})
        
        if data:
            bids = [(float(price), float(qty)) for price, qty in data["bids"]]
            asks = [(float(price), float(qty)) for price, qty in data["asks"]]
            
            # 计算买卖盘总量
            total_bid_qty = sum(qty for _, qty in bids)
            total_ask_qty = sum(qty for _, qty in asks)
            
            # 计算买卖压力比
            bid_ask_ratio = total_bid_qty / total_ask_qty if total_ask_qty > 0 else 0
            
            return {
                "symbol": symbol,
                "bids": bids,  # [(price, qty), ...]
                "asks": asks,
                "total_bid_qty": total_bid_qty,
                "total_ask_qty": total_ask_qty,
                "bid_ask_ratio": bid_ask_ratio,
                "best_bid": bids[0] if bids else None,
                "best_ask": asks[0] if asks else None,
                "spread": asks[0][0] - bids[0][0] if bids and asks else 0,
                "timestamp": datetime.now().isoformat()
            }
        return None
    
    # ==================== K线数据 ====================
    
    async def get_klines(
        self, 
        symbol: str, 
        interval: str = "1h",
        limit: int = 100
    ) -> Optional[List[Dict]]:
        """
        获取K线数据
        interval: 1m, 3m, 5m, 15m, 30m, 1h, 2h, 4h, 6h, 8h, 12h, 1d, 3d, 1w, 1M
        """
        url = f"{self.futures_url}/fapi/v1/klines"
        data = await self._get(url, {
            "symbol": symbol,
            "interval": interval,
            "limit": limit
        })
        
        if data:
            return [
                {
                    "open_time": int(k[0]),
                    "open": float(k[1]),
                    "high": float(k[2]),
                    "low": float(k[3]),
                    "close": float(k[4]),
                    "volume": float(k[5]),
                    "close_time": int(k[6]),
                    "quote_volume": float(k[7]),
                    "trades": int(k[8]),
                    "taker_buy_volume": float(k[9]),
                    "taker_buy_quote_volume": float(k[10]),
                    "timestamp": datetime.fromtimestamp(int(k[0]) / 1000).isoformat()
                }
                for k in data
            ]
        return None
    
    async def get_current_price(self, symbol: str) -> Optional[float]:
        """获取当前价格"""
        url = f"{self.futures_url}/fapi/v1/ticker/price"
        data = await self._get(url, {"symbol": symbol})
        
        if data:
            return float(data["price"])
        return None
    
    # ==================== 批量获取 ====================
    
    async def get_all_data(self, symbol: str) -> Dict[str, Any]:
        """
        一次性获取所有数据
        """
        results = await asyncio.gather(
            self.get_funding_rate(symbol),
            self.get_open_interest(symbol),
            self.get_long_short_ratio_top_accounts(symbol, limit=1),
            self.get_long_short_ratio_global(symbol, limit=1),
            self.get_orderbook(symbol),
            self.get_klines(symbol, interval="1d", limit=30),
            return_exceptions=True
        )
        
        return {
            "symbol": symbol,
            "funding_rate": results[0] if not isinstance(results[0], Exception) else None,
            "open_interest": results[1] if not isinstance(results[1], Exception) else None,
            "top_ratio": results[2][0] if results[2] and not isinstance(results[2], Exception) else None,
            "global_ratio": results[3][0] if results[3] and not isinstance(results[3], Exception) else None,
            "orderbook": results[4] if not isinstance(results[4], Exception) else None,
            "klines": results[5] if not isinstance(results[5], Exception) else None,
            "timestamp": datetime.now().isoformat()
        }


# 测试代码
async def test():
    collector = BinanceCollector()
    try:
        # 测试获取BTC数据
        data = await collector.get_all_data("BTCUSDT")
        print("=== Binance Data ===")
        print(f"Funding Rate: {data['funding_rate']}")
        print(f"Open Interest: {data['open_interest']}")
        print(f"Top Ratio: {data['top_ratio']}")
        print(f"Global Ratio: {data['global_ratio']}")
        if data['orderbook']:
            print(f"Orderbook Bid/Ask Ratio: {data['orderbook']['bid_ask_ratio']:.4f}")
    finally:
        await collector.close()


if __name__ == "__main__":
    asyncio.run(test())

