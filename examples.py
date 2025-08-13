#!/usr/bin/env python3
"""
Example usage of the Binance WebSocket listener
"""

import asyncio
import json
from binance_websocket import BinanceWebSocketListener

async def kline_callback(data):
    """Callback for kline/candlestick data"""
    kline = data['data']['k']
    print(f"Kline: {kline['s']} | Open: {kline['o']} | Close: {kline['c']} | Volume: {kline['v']}")

async def trade_callback(data):
    """Callback for trade data"""
    trade = data['data']
    print(f"Trade: {trade['s']} | Price: {trade['p']} | Quantity: {trade['q']} | Time: {trade['T']}")

async def ticker_callback(data):
    """Callback for ticker data"""
    ticker = data['data']
    print(f"Ticker: {ticker['s']} | Price: {ticker['c']} | 24h Change: {ticker['P']}%")

async def depth_callback(data):
    """Callback for order book depth data"""
    depth = data['data']
    print(f"Depth Update: {depth['s']} | Event Time: {depth['E']}")

async def all_tickers_callback(data):
    """Callback for all market tickers"""
    tickers = data['data']
    # Print first 5 tickers to avoid spam
    for ticker in tickers[:5]:
        print(f"Market: {ticker['s']} | Price: {ticker['c']} | 24h Change: {ticker['P']}%")

async def example_basic_usage():
    """Basic usage example with BTC/USDT streams"""
    listener = BinanceWebSocketListener()
    
    # Define streams to listen to
    streams = [
        BinanceWebSocketListener.get_kline_stream('btcusdt', '1m'),
        BinanceWebSocketListener.get_trade_stream('btcusdt'),
        BinanceWebSocketListener.get_ticker_stream('btcusdt')
    ]
    
    # Add callbacks
    listener.add_callback('btcusdt@kline_1m', kline_callback)
    listener.add_callback('btcusdt@trade', trade_callback)
    listener.add_callback('btcusdt@ticker', ticker_callback)
    
    try:
        print("Connecting to Binance WebSocket...")
        await listener.connect(streams)
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        await listener.disconnect()

async def example_multiple_symbols():
    """Example with multiple trading pairs"""
    listener = BinanceWebSocketListener()
    
    # Listen to multiple symbols
    symbols = ['btcusdt', 'ethusdt', 'adausdt']
    streams = []
    
    for symbol in symbols:
        streams.extend([
            BinanceWebSocketListener.get_kline_stream(symbol, '5m'),
            BinanceWebSocketListener.get_ticker_stream(symbol)
        ])
    
    # Add callbacks for each symbol
    for symbol in symbols:
        listener.add_callback(f'{symbol}@kline_5m', kline_callback)
        listener.add_callback(f'{symbol}@ticker', ticker_callback)
    
    try:
        print("Connecting to multiple symbol streams...")
        await listener.connect(streams)
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        await listener.disconnect()

async def example_order_book_depth():
    """Example with order book depth data"""
    listener = BinanceWebSocketListener()
    
    streams = [
        BinanceWebSocketListener.get_depth_stream('btcusdt', 20),
        BinanceWebSocketListener.get_depth_stream('ethusdt', 10)
    ]
    
    # Add depth callbacks
    listener.add_callback('btcusdt@depth20', depth_callback)
    listener.add_callback('ethusdt@depth10', depth_callback)
    
    try:
        print("Connecting to order book depth streams...")
        await listener.connect(streams)
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        await listener.disconnect()

async def example_all_markets():
    """Example with all market tickers"""
    listener = BinanceWebSocketListener()
    
    streams = [BinanceWebSocketListener.get_all_tickers_stream()]
    listener.add_callback('!ticker@arr', all_tickers_callback)
    
    try:
        print("Connecting to all market tickers stream...")
        await listener.connect(streams)
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        await listener.disconnect()

async def example_custom_callback():
    """Example with custom callback logic"""
    listener = BinanceWebSocketListener()
    
    async def custom_kline_handler(data):
        """Custom handler that processes kline data"""
        kline = data['data']['k']
        
        # Calculate price change
        open_price = float(kline['o'])
        close_price = float(kline['c'])
        price_change = ((close_price - open_price) / open_price) * 100
        
        # Alert on significant price movements
        if abs(price_change) > 2.0:  # 2% change
            print(f"🚨 ALERT: {kline['s']} has {price_change:.2f}% change!")
            print(f"   Open: {open_price}, Close: {close_price}")
        
        # Log all klines
        print(f"Kline: {kline['s']} | Change: {price_change:.2f}% | Volume: {kline['v']}")
    
    streams = [BinanceWebSocketListener.get_kline_stream('btcusdt', '1m')]
    listener.add_callback('btcusdt@kline_1m', custom_kline_handler)
    
    try:
        print("Connecting with custom callback...")
        await listener.connect(streams)
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        await listener.disconnect()

if __name__ == "__main__":
    print("Binance WebSocket Examples")
    print("=" * 40)
    print("1. Basic Usage (BTC/USDT)")
    print("2. Multiple Symbols")
    print("3. Order Book Depth")
    print("4. All Markets")
    print("5. Custom Callback")
    print("=" * 40)
    
    try:
        choice = input("Select an example (1-5): ").strip()
        
        examples = {
            '1': example_basic_usage,
            '2': example_multiple_symbols,
            '3': example_order_book_depth,
            '4': example_all_markets,
            '5': example_custom_callback
        }
        
        if choice in examples:
            asyncio.run(examples[choice]())
        else:
            print("Invalid choice. Running basic example...")
            asyncio.run(example_basic_usage())
            
    except KeyboardInterrupt:
        print("\nExiting...")
    except Exception as e:
        print(f"Error: {e}") 