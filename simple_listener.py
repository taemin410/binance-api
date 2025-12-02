#!/usr/bin/env python3
"""
Simple Binance WebSocket listener for quick testing
"""

import asyncio
from binance_websocket import BinanceWebSocketListener

async def simple_price_monitor():
    """Simple price monitoring for BTC/USDT"""
    
    # Create listener instance
    listener = BinanceWebSocketListener()
    
    # Define callback for price updates
    async def price_callback(data):
        # For ticker streams, the data is directly in the message
        # No 'data' wrapper like in multi-stream subscriptions
        symbol = data['s']
        price = data['c']
        change_24h = data['P']
        volume_24h = data['v']
        
        print(f"💰 {symbol}: ${price} | 24h: {change_24h}% | Vol: {volume_24h}")
    
    # Add callback for BTC/USDT ticker
    listener.add_callback('btcusdt@ticker', price_callback)
    listener.add_callback('ethusdt@ticker', price_callback)
    
    # Connect to BTC/USDT ticker stream
    streams = [BinanceWebSocketListener.get_ticker_stream('btcusdt'), BinanceWebSocketListener.get_ticker_stream('ethusdt')]
    
    try:
        print("🚀 Starting Binance WebSocket listener...")
        print("📊 Monitoring BTC/USDT price updates")
        print("Press Ctrl+C to stop\n")
        
        await listener.connect(streams)
        
    except KeyboardInterrupt:
        print("\n⏹️  Stopping listener...")
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        await listener.disconnect()
        print("✅ Listener stopped")

if __name__ == "__main__":
    asyncio.run(simple_price_monitor()) 
