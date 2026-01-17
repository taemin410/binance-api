#!/usr/bin/env python3
"""
Example script to run a backtest
"""

import pandas as pd
from historical_data import HistoricalDataFetcher
from backtest_engine import BacktestEngine
from strategies.example_strategy import MinimalTradesTrendStrategy


def main():
    """Run a backtest example"""
    
    # Initialize data fetcher
    fetcher = HistoricalDataFetcher()
    
    # Fetch historical data (30 days of 1-minute candles)
    print("📊 Fetching historical data...")
    from datetime import datetime, timedelta
    end_date = datetime.now()
    start_date = end_date - timedelta(days=30)
    
    data = fetcher.fetch_klines(
        symbol='BTCUSDT',
        interval='1m',
        start_date=start_date,
        end_date=end_date
    )
    
    print(f"✅ Fetched {len(data)} candles")
    print(f"   Period: {data.index[0]} to {data.index[-1]}\n")
    
    # Create strategy: slow MA + band + cooldown to minimize trades
    strategy = MinimalTradesTrendStrategy(
        symbol='BTCUSDT',
        ma_period=1000,           # long MA on 1m data (~16–17h)
        band_pct=0.01,            # require ~1% move beyond MA
        cooldown_bars=720,        # wait ~12h after an exit before re-entering
        initial_capital=10000.0,
    )
    
    # Create backtest engine
    engine = BacktestEngine(
        strategy=strategy,
        data=data,
        initial_capital=10000.0
    )
    
    # Run backtest
    print("🚀 Running backtest...\n")
    results = engine.run()
    
    # Print results
    print(engine.get_results_summary())
    
    # Optionally save trades to CSV
    if results['trades']:
        trades_df = pd.DataFrame(results['trades'])
        trades_df.to_csv('backtest_trades.csv', index=False)
        print(f"\n💾 Saved {len(trades_df)} trades to backtest_trades.csv")
    
    # Optionally save equity curve
    if results['equity_curve']:
        equity_df = pd.DataFrame(results['equity_curve'])
        equity_df.set_index('timestamp', inplace=True)
        equity_df.to_csv('equity_curve.csv')
        print(f"💾 Saved equity curve to equity_curve.csv")


if __name__ == "__main__":
    main()

