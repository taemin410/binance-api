# Quick Start: Backtesting & Paper Trading

This guide will help you get started with backtesting and paper trading your strategies.

## Setup

1. **Install dependencies:**
```bash
uv sync
# or
pip install -r requirements.txt
```

2. **Set up environment (optional for public data):**
```bash
cp env.example .env
# Edit .env and add your Binance API keys if needed
```

## Step 1: Fetch Historical Data

Before backtesting, you need historical market data:

```python
from historical_data import HistoricalDataFetcher
from datetime import datetime, timedelta

fetcher = HistoricalDataFetcher()

# Fetch 3 months of 1-hour candles for BTC/USDT
end_date = datetime.now()
start_date = end_date - timedelta(days=90)

data = fetcher.fetch_klines(
    symbol='BTCUSDT',
    interval='1h',  # 1m, 5m, 15m, 1h, 4h, 1d, etc.
    start_date=start_date,
    end_date=end_date
)

# Save for later use
fetcher.save_to_csv(data, 'data/btcusdt_1h_90days.csv')
```

## Step 2: Create a Strategy

Create your own strategy by inheriting from `BaseStrategy`:

```python
from strategies.base_strategy import BaseStrategy, Signal
import pandas as pd

class MyStrategy(BaseStrategy):
    def __init__(self, symbol: str, initial_capital: float = 10000.0):
        super().__init__(
            name="MyStrategy",
            symbol=symbol,
            initial_capital=initial_capital
        )
    
    def on_bar(self, bar: pd.Series, data: pd.DataFrame) -> Signal:
        # Your strategy logic here
        # Return Signal.BUY, Signal.SELL, Signal.HOLD, or Signal.CLOSE
        
        # Example: Buy if price is above 20-period SMA
        if len(data) >= 20:
            sma = data['close'].rolling(20).mean().iloc[-1]
            if bar['close'] > sma:
                return Signal.BUY
            else:
                return Signal.SELL
        
        return Signal.HOLD
```

See `strategies/example_strategy.py` for a complete example (Moving Average Crossover).

## Step 3: Run a Backtest

Use the example script or create your own:

```bash
uv run run_backtest.py
```

Or programmatically:

```python
from historical_data import HistoricalDataFetcher
from backtest_engine import BacktestEngine
from strategies.example_strategy import MovingAverageCrossoverStrategy
import pandas as pd

# Load or fetch data
fetcher = HistoricalDataFetcher()
data = fetcher.load_from_csv('data/btcusdt_1h_90days.csv')
# Or fetch fresh: data = fetcher.fetch_klines('BTCUSDT', '1h', ...)

# Create strategy
strategy = MovingAverageCrossoverStrategy(
    symbol='BTCUSDT',
    fast_period=10,
    slow_period=30,
    initial_capital=10000.0
)

# Run backtest
engine = BacktestEngine(strategy, data, initial_capital=10000.0)
results = engine.run()

# View results
print(engine.get_results_summary())

# Access detailed results
trades = results['trades']
equity_curve = results['equity_curve']
metrics = results['metrics']
```

## Step 4: Paper Trading

Test your strategy with live market data (no real money):

```bash
uv run run_paper_trade.py
```

Or programmatically:

```python
import asyncio
from strategies.example_strategy import MovingAverageCrossoverStrategy
from paper_trader import PaperTrader

async def main():
    strategy = MovingAverageCrossoverStrategy(
        symbol='BTCUSDT',
        fast_period=10,
        slow_period=30,
        initial_capital=10000.0
    )
    
    trader = PaperTrader(strategy, initial_capital=10000.0)
    
    await trader.start('btcusdt')
    
    # Let it run...
    # Press Ctrl+C to stop

asyncio.run(main())
```

## Understanding Results

### Backtest Metrics

- **Total Return**: Overall profit/loss percentage
- **Sharpe Ratio**: Risk-adjusted returns (higher is better, >1 is good)
- **Max Drawdown**: Largest peak-to-trough decline
- **Win Rate**: Percentage of profitable trades
- **Profit Factor**: Gross profit / Gross loss (>1 means profitable)
- **Average Trade Duration**: How long positions are held

### Trade Log

All trades are logged with:
- Entry/exit timestamps and prices
- Quantity and fees
- P&L and return percentage
- Entry/exit reasons

## Best Practices

1. **Start Simple**: Begin with basic strategies
2. **Test Thoroughly**: Backtest on 3-6 months of data
3. **Paper Trade First**: Test with live data before real money
4. **Log Everything**: Review all trades for patterns
5. **Risk Management**: Never risk more than 1-2% per trade
6. **Avoid Overfitting**: Don't optimize too much on historical data

## Next Steps

1. Read `BACKTESTING_GUIDELINES.md` for detailed best practices
2. Study `strategies/example_strategy.py` to understand the interface
3. Create your own strategy
4. Backtest extensively
5. Paper trade for at least 1-3 months
6. Only then consider live trading (with small amounts)

## Common Issues

**"Not enough data"**: Make sure you fetch enough historical data (at least slow_period bars for your indicators)

**"No trades executed"**: Check your strategy logic - signals might not be triggering

**"Poor performance"**: This is normal! Most strategies don't work. Keep iterating and learning.

## Resources

- Binance API Docs: https://binance-docs.github.io/apidocs/
- Strategy Examples: See `strategies/` directory
- Historical Data: Use `historical_data.py`
- Backtesting: Use `backtest_engine.py`
- Paper Trading: Use `paper_trader.py`

