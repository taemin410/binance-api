# Binance WebSocket Listener

A comprehensive Python library for real-time Binance market data via WebSocket connections. This library provides an easy-to-use interface for subscribing to various Binance data streams including price updates, trades, candlesticks, and order book data.

## Features

- 🚀 **Real-time Data**: Connect to Binance WebSocket streams for live market data
- 📊 **Multiple Stream Types**: Support for klines, trades, tickers, order book depth, and more
- 🔧 **Easy to Use**: Simple API with callback-based event handling
- 🛡️ **Robust**: Built-in error handling and connection management
- 📝 **Well Documented**: Comprehensive examples and documentation
- 🔌 **Async/Await**: Modern Python async support for high-performance applications
- 📈 **Backtesting**: Test strategies on historical data with realistic transaction costs
- 💰 **Paper Trading**: Simulate trading with live market data without real money
- 📋 **Trade Logging**: Comprehensive logging and analysis of all trades

Eminoo

## Installation

1. Clone this repository:

```bash
git clone <repository-url>
cd binance-api
```

2. Install dependencies using uv (recommended):

```bash
uv sync
```

Or using pip:

```bash
pip install -r requirements.txt
```

## Quick Start

### Basic Usage

```python
import asyncio
from binance_websocket import BinanceWebSocketListener

async def main():
    # Create listener instance
    listener = BinanceWebSocketListener()

    # Define callback for price updates
    async def price_callback(data):
        ticker = data['data']
        print(f"{ticker['s']}: ${ticker['c']}")

    # Add callback and connect
    listener.add_callback('btcusdt@ticker', price_callback)
    await listener.connect(['btcusdt@ticker'])

# Run the listener
asyncio.run(main())
```

### Run the Simple Example

```bash
uv run simple_listener.py
```

This will start monitoring BTC/USDT price updates in real-time.

## Available Streams

### 1. Kline/Candlestick Data

```python
# Get 1-minute kline stream for BTC/USDT
stream = BinanceWebSocketListener.get_kline_stream('btcusdt', '1m')

# Available intervals: 1m, 3m, 5m, 15m, 30m, 1h, 2h, 4h, 6h, 8h, 12h, 1d, 3d, 1w, 1M
```

### 2. Trade Data

```python
# Get real-time trade stream
stream = BinanceWebSocketListener.get_trade_stream('btcusdt')
```

### 3. Ticker Data

```python
# Get 24hr ticker statistics
stream = BinanceWebSocketListener.get_ticker_stream('btcusdt')
```

### 4. Order Book Depth

```python
# Get order book depth updates (5, 10, or 20 levels)
stream = BinanceWebSocketListener.get_depth_stream('btcusdt', 20)
```

### 5. All Market Tickers

```python
# Get all market tickers
stream = BinanceWebSocketListener.get_all_tickers_stream()
```

## Examples

### Multiple Symbol Monitoring

```python
async def monitor_multiple_symbols():
    listener = BinanceWebSocketListener()

    symbols = ['btcusdt', 'ethusdt', 'adausdt']
    streams = []

    for symbol in symbols:
        streams.extend([
            BinanceWebSocketListener.get_ticker_stream(symbol),
            BinanceWebSocketListener.get_kline_stream(symbol, '5m')
        ])

    # Add callbacks for each stream type
    listener.add_callback('btcusdt@ticker', ticker_callback)
    listener.add_callback('btcusdt@kline_5m', kline_callback)
    # ... add more callbacks

    await listener.connect(streams)
```

### Custom Data Processing

```python
async def custom_kline_handler(data):
    kline = data['data']['k']

    # Calculate price change
    open_price = float(kline['o'])
    close_price = float(kline['c'])
    price_change = ((close_price - open_price) / open_price) * 100

    # Alert on significant movements
    if abs(price_change) > 2.0:
        print(f"🚨 ALERT: {kline['s']} has {price_change:.2f}% change!")

    print(f"Kline: {kline['s']} | Change: {price_change:.2f}%")

# Add the custom callback
listener.add_callback('btcusdt@kline_1m', custom_kline_handler)
```

## API Reference

### BinanceWebSocketListener Class

#### Constructor

```python
BinanceWebSocketListener(api_key=None, api_secret=None)
```

#### Methods

- `connect(stream_names, use_testnet=False)`: Connect to specified streams
- `disconnect()`: Close the WebSocket connection
- `add_callback(stream_name, callback)`: Register a callback for a stream
- `is_connected`: Property indicating connection status

#### Static Methods

- `get_kline_stream(symbol, interval)`: Generate kline stream name
- `get_trade_stream(symbol)`: Generate trade stream name
- `get_ticker_stream(symbol)`: Generate ticker stream name
- `get_depth_stream(symbol, levels)`: Generate depth stream name
- `get_all_tickers_stream()`: Generate all tickers stream name

## Environment Variables

Create a `.env` file for API credentials (optional for public streams):

```env
BINANCE_API_KEY=your_api_key_here
BINANCE_API_SECRET=your_api_secret_here
```

## Error Handling

The library includes comprehensive error handling:

- Connection failures are logged and can be caught
- JSON parsing errors are handled gracefully
- WebSocket disconnections are detected and logged
- All errors are logged with timestamps

## Performance Considerations

- Use appropriate callback functions to avoid blocking the main event loop
- Consider using multiple listeners for different types of data
- Monitor memory usage when processing large amounts of data
- Use appropriate logging levels in production

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Trading Strategy Development

This repository now includes tools for developing, backtesting, and paper trading trading strategies:

### Quick Start

1. **Fetch Historical Data**: Use `historical_data.py` to get historical market data
2. **Create a Strategy**: Inherit from `BaseStrategy` and implement your logic
3. **Backtest**: Use `backtest_engine.py` to test on historical data
4. **Paper Trade**: Use `paper_trader.py` to test with live data (no real money)

See `QUICK_START_BACKTESTING.md` for detailed instructions and `BACKTESTING_GUIDELINES.md` for best practices.

### Example Usage

```python
# Backtest a strategy
from historical_data import HistoricalDataFetcher
from backtest_engine import BacktestEngine
from strategies.example_strategy import MovingAverageCrossoverStrategy

fetcher = HistoricalDataFetcher()
data = fetcher.fetch_klines('BTCUSDT', '1h', ...)

strategy = MovingAverageCrossoverStrategy('BTCUSDT', 10, 30)
engine = BacktestEngine(strategy, data)
results = engine.run()
print(engine.get_results_summary())
```

## Disclaimer

This library is for educational and development purposes. Please ensure compliance with Binance's terms of service and API usage limits. The authors are not responsible for any financial losses or trading decisions made using this library.

**Important**: Always paper trade first before using real money. Backtesting does not guarantee future performance.
