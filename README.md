# stock-mover

A Claude Code plugin that analyzes why a stock moved. Give it a ticker, get a detailed research report.

## What it does

- Fetches real-time or previous-close data (auto-detects market hours)
- Pulls 5-day price history with volume analysis
- Searches the web for catalysts (news, earnings, analyst actions, macro events)
- Produces a structured equity research report

## Install

### From local directory (development)

```bash
claude --plugin-dir /path/to/stock-mover-plugin
```

### From a marketplace (after publishing)

```
/plugin install stock-mover
```

## Usage

```
/stock-mover:why-moved AAPL
/stock-mover:why-moved TSLA
/stock-mover:why-moved NVDA
```

## Requirements

- **Python 3.6+** (uses only stdlib — no pip installs)
- **Internet access** (fetches from Yahoo Finance API + web search)

## How it works

1. The `why-moved` slash command runs `scripts/stock_data.py` as a bash preprocessor via `!` syntax
2. The script hits Yahoo Finance's public chart and quote APIs to get price data, fundamentals, and volume
3. It auto-detects whether US markets are open (ET 9:30–16:00 weekdays):
   - **Market open** → uses live intraday data
   - **Market closed** → uses last trading day's data
4. The fetched data is injected into the prompt context
5. Claude then searches the web for recent news/catalysts for the ticker
6. Claude produces a structured report covering price action, catalysts, technicals, sentiment, and risks

## Plugin structure

```
stock-mover-plugin/
├── .claude-plugin/
│   └── plugin.json          # Plugin manifest
├── commands/
│   └── why-moved.md         # Slash command: /stock-mover:why-moved <TICKER>
├── scripts/
│   └── stock_data.py        # Data fetcher (Python stdlib only)
└── README.md
```

## Notes

- Yahoo Finance's public API has no auth key but may rate-limit aggressive usage
- The market-hours check uses approximate US DST rules — accurate for standard US trading
- This never gives buy/sell recommendations. It's analysis, not advice.
