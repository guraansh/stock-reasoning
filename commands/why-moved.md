---
description: Analyze why a stock moved — fetches live/previous-day data and produces a detailed report
argument-hint: <TICKER>
allowed-tools: Bash(python3 *), Bash(curl *), WebFetch, WebSearch
---

## Stock data

<stock_data>
!`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/stock_data.py $ARGUMENTS 2>&1`
</stock_data>

## Your task

You are a senior equity research analyst. Using the stock data above AND your own knowledge, produce a detailed stock movement report for **$ARGUMENTS**.

### Instructions

1. **Search the web** for recent news about this ticker to find the actual catalysts. Search for:
   - "$ARGUMENTS stock news today"
   - "$ARGUMENTS earnings analyst upgrade downgrade"
   - Any sector/macro news if relevant (e.g. Fed decision, tariffs, regulation)

2. **Produce the report** with these sections:

### PRICE ACTION SUMMARY
- State the move: direction, magnitude, current price
- Compare to recent 5-day trend from the daily bars
- Flag any volume anomaly and what it implies

### CATALYSTS — WHY IT MOVED
- List each identified catalyst with a 1-2 sentence explanation
- Distinguish between company-specific news (earnings, guidance, analyst actions, insider activity, product launches, legal/regulatory) and macro/sector factors
- If you found nothing concrete, say so honestly — don't fabricate reasons

### TECHNICAL CONTEXT
- Where the price sits relative to 52-week high/low
- Any notable support/resistance levels from the daily bars
- Volume conviction assessment

### SENTIMENT & ANALYST VIEW
- Recent analyst ratings, price target changes if found
- Institutional activity if available
- Options flow or short interest if notable

### RISK FACTORS
- Key risks to the current move continuing or reversing
- Upcoming events (earnings date, ex-dividend, FDA decision, etc.)

### BOTTOM LINE
- One-paragraph synthesis: what happened, why, and what to watch next

**Rules:**
- Be specific. Cite actual news, numbers, analyst names where possible.
- If the data shows the stock barely moved (<0.5%), say that plainly — don't manufacture drama.
- If you can't find a clear catalyst, state that the move may be noise or sector rotation.
- Never give buy/sell recommendations.
