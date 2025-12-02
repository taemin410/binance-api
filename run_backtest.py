#!/usr/bin/env python3
"""
Example script to run a backtest
"""

import pandas as pd
from historical_data import HistoricalDataFetcher
from backtest_engine import BacktestEngine
from strategies.example_strategy import MovingAverageCrossoverStrategy


def main():
    """Run a backtest example"""
    
    # Initialize data fetcher
    fetcher = HistoricalDataFetcher()
    
    # Fetch historical data (3 months of 1-hour candles)
    print("📊 Fetching historical data...")
    from datetime import datetime, timedelta
    end_date = datetime.now()
    start_date = end_date - timedelta(days=90)
    
    data = fetcher.fetch_klines(
        symbol='BTCUSDT',
        interval='1h',
        start_date=start_date,
        end_date=end_date
    )
    
    print(f"✅ Fetched {len(data)} candles")
    print(f"   Period: {data.index[0]} to {data.index[-1]}\n")
    
    # Create strategy
    strategy = MovingAverageCrossoverStrategy(
        symbol='BTCUSDT',
        fast_period=10,
        slow_period=30,
        initial_capital=10000.0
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

