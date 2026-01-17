#!/usr/bin/env python3
"""
Test script for the DailyTradingLimitStrategy (now with weekly limits)
"""

import pandas as pd
from datetime import datetime, timedelta
from historical_data import HistoricalDataFetcher
from backtest_engine import BacktestEngine
from strategies.example_strategy import DailyTradingLimitStrategy


def main():
    """Test the DailyTradingLimitStrategy with weekly limits"""
    
    # Initialize data fetcher
    fetcher = HistoricalDataFetcher()
    
    # Fetch historical data (1 week of 1-minute candles)
    print("📊 Fetching historical data...")
    end_date = datetime.now()
    start_date = end_date - timedelta(days=7)  # Last 1 week
    
    data = fetcher.fetch_klines(
        symbol='BTCUSDT',
        interval='1m',  # 1-minute candles
        start_date=start_date,
        end_date=end_date
    )
    
    print(f"✅ Fetched {len(data)} candles")
    print(f"   Period: {data.index[0]} to {data.index[-1]}\n")
    
    # Create strategy: Weekly trading limit (max 3 trades per week) with MA
    # For 1-minute data, adjust MA period accordingly
    strategy = DailyTradingLimitStrategy(
        symbol='BTCUSDT',
        ma_period=720,  # 720 minutes = 12 hours moving average (for 1m data)
        max_trades_per_week=3,  # Maximum 3 trades per week
        initial_capital=10000.0,
    )
    
    # Create backtest engine
    engine = BacktestEngine(
        strategy=strategy,
        data=data,
        initial_capital=10000.0
    )
    
    # Run backtest
    print("🚀 Running backtest with WeeklyTradingLimitStrategy (max 3 trades/week)...\n")
    results = engine.run()
    
    # Print results
    print(engine.get_results_summary())
    
    # Analyze weekly trading frequency
    if results['trades']:
        trades_df = pd.DataFrame(results['trades'])
        trades_df['entry_time'] = pd.to_datetime(trades_df['entry_time'])
        trades_df['exit_time'] = pd.to_datetime(trades_df['exit_time'])
        
        # Calculate week identifiers for entry and exit
        def get_week_key(timestamp):
            if pd.isna(timestamp):
                return None
            ts = pd.to_datetime(timestamp)
            year, week, _ = ts.isocalendar()
            return f"{year}-W{week:02d}"
        
        trades_df['entry_week'] = trades_df['entry_time'].apply(get_week_key)
        trades_df['exit_week'] = trades_df['exit_time'].apply(get_week_key)
        
        # Count trades per week (count both entry and exit as separate trade actions)
        all_weeks = []
        for _, trade in trades_df.iterrows():
            if trade['entry_week']:
                all_weeks.append(trade['entry_week'])
            if trade['exit_week']:
                all_weeks.append(trade['exit_week'])
        
        weeks_series = pd.Series(all_weeks)
        trades_per_week = weeks_series.value_counts().sort_index()
        
        print(f"\n📈 Weekly Trading Frequency Analysis:")
        print(f"   Total trade actions (entries + exits): {len(all_weeks)}")
        print(f"   Completed trades: {len(trades_df)}")
        print(f"   Weeks with trades: {len(trades_per_week)}")
        print(f"   Max trades in a single week: {trades_per_week.max()}")
        print(f"   Average trades per week (on trading weeks): {trades_per_week.mean():.2f}")
        
        # Verify no week has more than 3 trades
        if trades_per_week.max() > 3:
            print(f"\n⚠️  WARNING: Some weeks have more than 3 trades!")
            print(f"   Weeks with >3 trades:")
            for week, count in trades_per_week[trades_per_week > 3].items():
                print(f"      {week}: {count} trades")
        else:
            print(f"\n✅ SUCCESS: No week has more than 3 trades!")
            print(f"   Weeks with exactly 3 trades: {len(trades_per_week[trades_per_week == 3])}")
        
        # Show weekly breakdown
        print(f"\n📊 Weekly Trade Breakdown (first 10 weeks):")
        for week, count in list(trades_per_week.head(10).items()):
            print(f"   {week}: {count} trade(s)")
        
        # Save trades to CSV
        trades_df.to_csv('weekly_strategy_trades.csv', index=False)
        print(f"\n💾 Saved {len(trades_df)} trades to weekly_strategy_trades.csv")
    else:
        print("\n⚠️  No trades were executed")


if __name__ == "__main__":
    main()
