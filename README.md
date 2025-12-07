# 🚀 Crypto Market Monitor - 全市场监控软件

一个基于 Python 的加密货币市场监控系统，集成多数据源，提供实时信号和智能决策建议。

## ✨ 功能特点

### 📊 数据采集模块
- **资金费率 (Funding Rate)** - Binance API（免费）
- **未平仓合约 OI (Open Interest)** - Binance + 多交易所聚合
- **多空持仓比** - 顶级账户比 + 散户比
- **盘口挂单深度 (Order Book)** - 实时买卖盘分析
- **恐惧与贪婪指数** - Alternative.me API（免费）
- **K线价格** - 用于判断创新高/创新低
- **ETF 资金流** - 支持手动更新（SosoValue/Farside）

### 🎯 信号判定模块

#### 1. 资金费率信号
| 费率区间 | 信号 | 含义 |
|---------|------|------|
| >= +0.10% | EXTREME_POS | 极端正费率，多头过热 |
| +0.07% ~ +0.09% | HIGH_POS | 高烧区间 |
| +0.03% ~ +0.06% | MID_POS | 正常偏高 |
| 0 ~ +0.02% | HEALTHY | 健康区间 |
| -0.01% ~ -0.04% | LIGHT_NEG | 轻度负费率 |
| < -0.04% | EXTREME_NEG | 极端负费率，空头过热 |

#### 2. OI信号
- **基础变化**: 单日涨跌幅度
- **结构形态**: 连续新高（死亡三连）、创历史新高
- **价格趋势**: 价格+OI双新高、价格新高但OI回落（顶部）等

#### 3. 多空比信号
| 顶级账户比 | 信号 |
|-----------|------|
| >= 3.0 | 多头必炸，反手做空 |
| >= 2.5 | 减仓70% |
| <= 0.4 | 空头必炸，满仓做多 |

| 散户比 | 信号 |
|--------|------|
| >= 7.0 | 散户发疯，闪崩倒计时 |
| <= 0.2 | 散户绝望，抄底信号 |

#### 4. ETF信号
| 资金流 | 信号 |
|--------|------|
| 单日 > 10亿 | 超级底（可满仓杠杆） |
| 单日 > 5亿 | 中短期底部 |
| 连续3天流出 > 3亿 | 顶部预警 |
| 流出 + 价格新高 | 假突破，诱多 |

#### 5. 情绪信号
| 指数 | 信号 |
|------|------|
| >= 90 | 极端贪婪，减仓或做空 |
| >= 75 | 贪婪，高风险 |
| 40-60 | 健康区间 |
| < 20 | 恐惧，轻度底 |
| < 10 | 极端恐惧，熊底 |

### 🧠 决策引擎

按优先级综合判断：

1. **优先级1 - 宏观周期** (ETF + 恐惧贪婪)
   - 决定大方向：顶部区/底部区/中性

2. **优先级2 - 趋势质量** (资金费率 + OI + 价格)
   - 决定趋势健康度

3. **优先级3 - 短线极端** (多空比)
   - 决定反向操作时机

4. **优先级4 - 执行时机** (盘口)
   - 决定具体执行时机

最终输出：**STRONG_BUY / BUY / HOLD / REDUCE / SELL / SHORT**

### 📱 通知模块
- Telegram 实时推送
- 决策变化通知
- 极端信号警报
- 每日市场摘要

## 🛠️ 安装

### 1. 克隆项目
```bash
cd /path/to/your/directory
git clone <repo_url> TransactionReminder
cd TransactionReminder
```

### 2. 创建虚拟环境
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
venv\Scripts\activate  # Windows
```

### 3. 安装依赖
```bash
pip install -r requirements.txt
```

### 4. 配置环境变量
```bash
# 创建 .env 文件（可选）
cp .env.example .env

# 或直接设置环境变量
export TELEGRAM_BOT_TOKEN="your_bot_token"
export TELEGRAM_CHAT_ID="your_chat_id"

# CoinGlass API Key（可选，免费版有限制）
export COINGLASS_API_KEY="your_api_key"
```

### 5. 获取 Telegram 配置
1. 与 @BotFather 对话，发送 `/newbot` 创建机器人
2. 获取 Bot Token
3. 与你的机器人对话，发送任意消息
4. 访问 `https://api.telegram.org/bot<TOKEN>/getUpdates` 获取 Chat ID

## 🚀 使用方法

### 运行监控
```bash
# 持续监控（默认5分钟间隔）
python main.py

# 只运行一次
python main.py --once

# 测试模式（不发送通知）
python main.py --test

# 自定义交易对和间隔
python main.py --symbols BTCUSDT ETHUSDT --interval 60
```

### 测试单个模块
```bash
# 测试数据采集
python -m data_collector.binance_api
python -m data_collector.sentiment

# 测试信号生成
python -m signals.funding_signal
python -m signals.oi_signal
python -m signals.ratio_signal

# 测试决策引擎
python -m decision.engine

# 测试Telegram通知
python -m notifier.telegram
```

## 📁 项目结构

```
TransactionReminder/
├── config.py              # 配置文件
├── requirements.txt       # 依赖
├── main.py               # 主运行脚本
├── README.md             # 说明文档
│
├── data_collector/       # 数据采集模块
│   ├── __init__.py
│   ├── binance_api.py    # Binance数据
│   ├── coinglass_api.py  # CoinGlass/多交易所OI
│   ├── etf_data.py       # ETF数据
│   └── sentiment.py      # 恐惧贪婪指数
│
├── signals/              # 信号判定模块
│   ├── __init__.py
│   ├── funding_signal.py     # 资金费率信号
│   ├── oi_signal.py          # OI信号
│   ├── ratio_signal.py       # 多空比信号
│   ├── etf_signal.py         # ETF信号
│   ├── sentiment_signal.py   # 情绪信号
│   └── orderbook_signal.py   # 盘口信号
│
├── decision/             # 决策引擎
│   ├── __init__.py
│   └── engine.py         # 综合决策
│
├── notifier/             # 通知模块
│   ├── __init__.py
│   └── telegram.py       # Telegram通知
│
└── logs/                 # 日志目录
```

## 🔧 API 说明

### 免费 API（无需Key）
- **Binance Public API**: 资金费率、OI、多空比、K线、盘口
- **Alternative.me**: 恐惧贪婪指数

### 需要 API Key（可选）
- **CoinGlass**: 全市场聚合OI、爆仓数据（免费版有限制）

### 手动更新
- **ETF资金流**: 目前需要手动更新
  ```python
  from data_collector.etf_data import ETFCollector
  etf = ETFCollector()
  etf.update_etf_data(
      symbol="BTC",
      date_str="2024-01-15",
      total_flow=500,  # 百万美元
      etf_flows={"IBIT": 300, "FBTC": 200, "GBTC": -100}
  )
  ```

## 📊 输出示例

```
============================================================
📊 BTCUSDT - 2024-01-15 14:30:00
============================================================
💰 价格: $42,500.00
📈 资金费率: 0.0350% - 🟡 偏高费率：多头占优
⚖️ 多空比: 🟠 顶级账户高度做多 (2.60)
😊 情绪: 72 - 🟡 略贪婪 (72)
📖 盘口: 🟢 买盘强势 (比率1.45)
------------------------------------------------------------
🎯 决策: REDUCE
📊 置信度: 65%
💼 建议仓位: 30%
⚠️ 风险等级: 3/5

理由:
  • 贪婪情绪
  
警告:
  ⚠️ 顶级账户高度做多 (2.60)
============================================================
```

## ⚙️ 自定义配置

编辑 `config.py` 修改阈值：

```python
@dataclass
class FundingThresholds:
    extreme_pos: float = 0.001      # 极端正费率阈值
    high_pos: float = 0.0007        # 高烧阈值
    # ...

@dataclass  
class RatioThresholds:
    top_extreme_long: float = 3.0   # 顶级账户极端做多
    top_high_long: float = 2.5      # 顶级账户高度做多
    # ...
```

## 🔒 安全提示

1. **不要在代码中硬编码API Key**，使用环境变量
2. **定期检查API用量**，避免超出免费限额
3. **本工具仅供参考**，不构成投资建议
4. **交易有风险**，请谨慎操作

## 📝 TODO

- [ ] 添加数据持久化（SQLite/PostgreSQL）
- [ ] 添加 Web 界面
- [ ] 支持更多交易所
- [ ] 添加回测功能
- [ ] 支持 Discord 通知
- [ ] 添加 ETF 数据自动抓取

## 📄 许可证

MIT License

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

