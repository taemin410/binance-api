#!/usr/bin/env python3
"""
Example script to run paper trading
"""

import asyncio
from strategies.example_strategy import MovingAverageCrossoverStrategy
from paper_trader import PaperTrader


async def main():
    """Run paper trading example"""
    
    # Create strategy
    strategy = MovingAverageCrossoverStrategy(
        symbol='BTCUSDT',
        fast_period=10,
        slow_period=30,
        initial_capital=10000.0
    )
    
    # Create paper trader
    trader = PaperTrader(
        strategy=strategy,
        initial_capital=10000.0,
        log_file="paper_trades.log"
    )
    
    try:
        print("🚀 Starting paper trading...")
        print("📊 Monitoring BTC/USDT")
        print("Press Ctrl+C to stop\n")
        
        # Start paper trading
        await trader.start('btcusdt', use_testnet=False)
        
        # Print status periodically
        while True:
            await asyncio.sleep(60)  # Print status every minute
            status = trader.get_status()
            print(f"\n💰 Status Update:")
            print(f"   Capital: ${status['capital']:,.2f}")
            print(f"   Equity: ${status['equity']:,.2f}")
            print(f"   Return: {status['total_return']:.2f}%")
            print(f"   Trades: {status['total_trades']}")
            if status['position']:
                print(f"   Position: {status['position']['side']} @ ${status['position']['entry_price']:.2f}")
                print(f"   P&L: ${status['position']['current_pnl']:.2f}")
    
    except KeyboardInterrupt:
        print("\n⏹️  Stopping paper trading...")
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        await trader.stop()
        print("✅ Paper trading stopped")
        
        # Print final status
        status = trader.get_status()
        print(f"\n📊 Final Results:")
        print(f"   Initial Capital: ${trader.initial_capital:,.2f}")
        print(f"   Final Capital: ${status['capital']:,.2f}")
        print(f"   Total Return: {status['total_return']:.2f}%")
        print(f"   Total Trades: {status['total_trades']}")
        print(f"\n💾 Trades logged to paper_trades.log")


if __name__ == "__main__":
    asyncio.run(main())

