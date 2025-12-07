"""
Telegram 通知模块
Telegram Notification Module

发送市场信号和决策通知到 Telegram
"""

import asyncio
from typing import Optional, List
from datetime import datetime
from loguru import logger

import sys
sys.path.append('..')
from config import config


class TelegramNotifier:
    """
    Telegram 通知器
    
    使用方法：
    1. 创建 Bot：与 @BotFather 对话，使用 /newbot 创建
    2. 获取 Bot Token
    3. 获取 Chat ID：与 bot 对话后，访问 
       https://api.telegram.org/bot<TOKEN>/getUpdates
    4. 设置环境变量：
       export TELEGRAM_BOT_TOKEN="your_token"
       export TELEGRAM_CHAT_ID="your_chat_id"
    """
    
    def __init__(
        self,
        bot_token: Optional[str] = None,
        chat_id: Optional[str] = None
    ):
        self.bot_token = bot_token or config.telegram.bot_token
        self.chat_id = chat_id or config.telegram.chat_id
        self.enabled = bool(self.bot_token and self.chat_id)
        self.base_url = f"https://api.telegram.org/bot{self.bot_token}"
        
        self._session = None
        
        if not self.enabled:
            logger.warning(
                "Telegram not configured. Set TELEGRAM_BOT_TOKEN and "
                "TELEGRAM_CHAT_ID environment variables."
            )
    
    async def _ensure_session(self):
        """确保会话存在"""
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
    
    async def close(self):
        """关闭会话"""
        if self._session and not self._session.closed:
            await self._session.close()
    
    async def send_message(
        self,
        text: str,
        parse_mode: str = "Markdown",
        disable_notification: bool = False
    ) -> bool:
        """
        发送消息
        
        Args:
            text: 消息内容
            parse_mode: 解析模式 (Markdown/HTML)
            disable_notification: 是否静音发送
        
        Returns:
            是否发送成功
        """
        if not self.enabled:
            logger.debug(f"Telegram disabled, would send: {text[:100]}...")
            return False
        
        await self._ensure_session()
        
        url = f"{self.base_url}/sendMessage"
        data = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_notification": disable_notification
        }
        
        try:
            async with self._session.post(url, json=data, timeout=10) as resp:
                if resp.status == 200:
                    logger.debug("Telegram message sent successfully")
                    return True
                else:
                    error = await resp.text()
                    logger.error(f"Telegram send failed: {resp.status} - {error}")
                    return False
        except Exception as e:
            logger.error(f"Telegram send error: {e}")
            return False
    
    # ==================== 格式化消息方法 ====================
    
    async def send_decision(self, decision) -> bool:
        """发送决策通知"""
        return await self.send_message(decision.to_message())
    
    async def send_alert(
        self,
        title: str,
        message: str,
        level: str = "INFO"  # INFO, WARNING, CRITICAL
    ) -> bool:
        """
        发送警报
        
        Args:
            title: 警报标题
            message: 警报内容
            level: 警报级别
        """
        emoji = {
            "INFO": "ℹ️",
            "WARNING": "⚠️",
            "CRITICAL": "🚨"
        }
        
        text = f"""
{emoji.get(level, "📢")} **{level}: {title}**

{message}

_时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}_
"""
        
        # 紧急警报不静音
        silent = level == "INFO"
        return await self.send_message(text.strip(), disable_notification=silent)
    
    async def send_market_summary(
        self,
        symbol: str,
        price: float,
        funding_rate: float,
        fear_greed: int,
        oi_change: float,
        signals: List[str]
    ) -> bool:
        """
        发送市场摘要
        
        Args:
            symbol: 交易对
            price: 当前价格
            funding_rate: 资金费率
            fear_greed: 恐惧贪婪指数
            oi_change: OI变化百分比
            signals: 当前信号列表
        """
        # 恐惧贪婪颜色
        if fear_greed >= 75:
            fg_emoji = "🔴"
        elif fear_greed >= 50:
            fg_emoji = "🟡"
        elif fear_greed >= 25:
            fg_emoji = "🔵"
        else:
            fg_emoji = "🟢"
        
        # 资金费率颜色
        if funding_rate >= 0.0005:
            fr_emoji = "🔴"
        elif funding_rate >= 0:
            fr_emoji = "🟡"
        else:
            fr_emoji = "🟢"
        
        signals_text = "\n".join(f"• {s}" for s in signals) if signals else "• 无特殊信号"
        
        text = f"""
📊 **{symbol} 市场摘要**

💰 **价格**: ${price:,.2f}
{fr_emoji} **资金费率**: {funding_rate*100:.4f}%
{fg_emoji} **恐惧贪婪**: {fear_greed}
📈 **OI变化**: {oi_change:+.2f}%

**当前信号**:
{signals_text}

_更新时间: {datetime.now().strftime('%H:%M:%S')}_
"""
        
        return await self.send_message(text.strip())
    
    async def send_signal_change(
        self,
        symbol: str,
        signal_type: str,
        old_value: str,
        new_value: str,
        description: str
    ) -> bool:
        """
        发送信号变化通知
        
        Args:
            symbol: 交易对
            signal_type: 信号类型
            old_value: 旧值
            new_value: 新值
            description: 描述
        """
        text = f"""
🔔 **信号变化: {symbol}**

**{signal_type}**
• 旧: {old_value}
• 新: {new_value}

{description}

_时间: {datetime.now().strftime('%H:%M:%S')}_
"""
        
        return await self.send_message(text.strip())
    
    async def send_extreme_alert(
        self,
        symbol: str,
        alert_type: str,
        value: float,
        threshold: float,
        action: str
    ) -> bool:
        """
        发送极端值警报
        
        Args:
            symbol: 交易对
            alert_type: 警报类型
            value: 当前值
            threshold: 阈值
            action: 建议操作
        """
        text = f"""
🚨 **极端值警报: {symbol}**

**类型**: {alert_type}
**当前值**: {value}
**阈值**: {threshold}

**建议操作**: {action}

_时间: {datetime.now().strftime('%H:%M:%S')}_
"""
        
        return await self.send_message(text.strip(), disable_notification=False)
    
    async def send_daily_report(
        self,
        date_str: str,
        symbols_data: dict
    ) -> bool:
        """
        发送每日报告
        
        Args:
            date_str: 日期
            symbols_data: 各交易对数据
        """
        lines = [f"📅 **每日报告 - {date_str}**\n"]
        
        for symbol, data in symbols_data.items():
            price_change = data.get("price_change", 0)
            price_emoji = "📈" if price_change > 0 else "📉" if price_change < 0 else "➡️"
            
            lines.append(f"""
**{symbol}**
{price_emoji} 价格变化: {price_change:+.2f}%
• 资金费率: {data.get('funding_rate', 0)*100:.4f}%
• OI变化: {data.get('oi_change', 0):+.2f}%
• 信号: {data.get('signal', 'N/A')}
""")
        
        lines.append(f"\n_生成时间: {datetime.now().strftime('%H:%M:%S')}_")
        
        return await self.send_message("\n".join(lines))


# 简便函数
async def send_telegram(message: str) -> bool:
    """快速发送Telegram消息"""
    notifier = TelegramNotifier()
    try:
        return await notifier.send_message(message)
    finally:
        await notifier.close()


# 测试代码
async def test():
    notifier = TelegramNotifier()
    
    print("=== Telegram Notifier Test ===\n")
    print(f"Enabled: {notifier.enabled}")
    
    if notifier.enabled:
        try:
            # 测试发送
            success = await notifier.send_message("🧪 测试消息 - Market Monitor")
            print(f"Send result: {success}")
            
            # 测试市场摘要
            await notifier.send_market_summary(
                symbol="BTCUSDT",
                price=45000.50,
                funding_rate=0.0003,
                fear_greed=65,
                oi_change=2.5,
                signals=["资金费率正常", "OI上升", "趋势健康"]
            )
            
        finally:
            await notifier.close()
    else:
        print("Telegram not configured, skipping test")
        print("To enable, set environment variables:")
        print("  export TELEGRAM_BOT_TOKEN='your_token'")
        print("  export TELEGRAM_CHAT_ID='your_chat_id'")


if __name__ == "__main__":
    asyncio.run(test())

