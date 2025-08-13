#!/usr/bin/env python3
"""
Advanced Binance WebSocket listener example
Demonstrates monitoring multiple symbols and stream types
"""

import asyncio
import json
from datetime import datetime
from binance_websocket import BinanceWebSocketListener

class AdvancedBinanceMonitor:
    def __init__(self):
        self.listener = BinanceWebSocketListener()
        self.price_history = {}
        self.volume_alerts = {}
        
    async def start_monitoring(self):
        """Start monitoring multiple symbols and stream types"""
        
        # Define symbols to monitor
        symbols = ['btcusdt', 'ethusdt', 'adausdt']
        
        # Build streams for each symbol
        streams = []
        for symbol in symbols:
            streams.extend([
                BinanceWebSocketListener.get_ticker_stream(symbol),
                BinanceWebSocketListener.get_kline_stream(symbol, '1m'),
                BinanceWebSocketListener.get_trade_stream(symbol)
            ])
        
        # Add callbacks for each stream type
        self._setup_callbacks(symbols)
        
        try:
            print("🚀 Starting Advanced Binance Monitor...")
            print(f"📊 Monitoring {len(symbols)} symbols with multiple stream types")
            print("Press Ctrl+C to stop\n")
            
            await self.listener.connect(streams)
            
        except KeyboardInterrupt:
            print("\n⏹️  Stopping monitor...")
        except Exception as e:
            print(f"❌ Error: {e}")
        finally:
            await self.listener.disconnect()
            print("✅ Monitor stopped")
    
    def _setup_callbacks(self, symbols):
        """Setup callbacks for different stream types"""
        
        # Ticker callback for price monitoring
        async def ticker_callback(data):
            symbol = data['s']
            price = float(data['c'])
            change_24h = float(data['P'])
            volume_24h = float(data['v'])
            
            # Store price history
            if symbol not in self.price_history:
                self.price_history[symbol] = []
            
            self.price_history[symbol].append({
                'timestamp': datetime.now(),
                'price': price,
                'change': change_24h
            })
            
            # Keep only last 10 entries
            if len(self.price_history[symbol]) > 10:
                self.price_history[symbol].pop(0)
            
            # Price alert for significant changes
            if abs(change_24h) > 3.0:
                print(f"🚨 ALERT: {symbol} has {change_24h:.2f}% 24h change!")
            
            # Volume alert
            if volume_24h > 50000:  # High volume threshold
                if symbol not in self.volume_alerts or \
                   (datetime.now() - self.volume_alerts[symbol]).seconds > 300:  # 5 min cooldown
                    print(f"📈 HIGH VOLUME: {symbol} - {volume_24h:.2f}")
                    self.volume_alerts[symbol] = datetime.now()
            
            print(f"💰 {symbol}: ${price:,.2f} | 24h: {change_24h:+.2f}% | Vol: {volume_24h:,.2f}")
        
        # Kline callback for candlestick analysis
        async def kline_callback(data):
            kline = data['k']
            symbol = kline['s']
            interval = kline['i']
            open_price = float(kline['o'])
            close_price = float(kline['c'])
            high_price = float(kline['h'])
            low_price = float(kline['l'])
            volume = float(kline['v'])
            
            # Calculate price change for this kline
            price_change = ((close_price - open_price) / open_price) * 100
            
            # Detect significant price movements
            if abs(price_change) > 1.0:  # 1% change in 1 minute
                print(f"📊 {symbol} {interval}: {price_change:+.2f}% | O: {open_price:.2f} C: {close_price:.2f}")
            
            # Volume spike detection
            if volume > 1000:  # High volume threshold
                print(f"📈 {symbol} {interval}: High volume {volume:.2f}")
        
        # Trade callback for real-time trade monitoring
        async def trade_callback(data):
            symbol = data['s']
            price = float(data['p'])
            quantity = float(data['q'])
            is_buyer_maker = data['m']
            trade_time = datetime.fromtimestamp(data['T'] / 1000)
            
            # Large trade detection
            if quantity > 10:  # Large trade threshold
                trade_type = "SELL" if is_buyer_maker else "BUY"
                print(f"🔄 {symbol} {trade_type}: {quantity:.4f} @ ${price:,.2f}")
        
        # Register callbacks for each symbol
        for symbol in symbols:
            self.listener.add_callback(f'{symbol}@ticker', ticker_callback)
            self.listener.add_callback(f'{symbol}@kline_1m', kline_callback)
            self.listener.add_callback(f'{symbol}@trade', trade_callback)
    
    def get_price_summary(self):
        """Get a summary of price movements"""
        print("\n📊 Price Summary:")
        print("=" * 50)
        
        for symbol, history in self.price_history.items():
            if history:
                latest = history[-1]
                earliest = history[0]
                price_change = ((latest['price'] - earliest['price']) / earliest['price']) * 100
                
                print(f"{symbol}: ${earliest['price']:,.2f} → ${latest['price']:,.2f} ({price_change:+.2f}%)")

async def main():
    monitor = AdvancedBinanceMonitor()
    await monitor.start_monitoring()
    
    # Print summary when done
    monitor.get_price_summary()

if __name__ == "__main__":
    asyncio.run(main()) 