#!/usr/bin/env python3
"""
Test script for the VolumePriceActionStrategy
"""

import pandas as pd
from datetime import datetime, timedelta
from historical_data import HistoricalDataFetcher
from backtest_engine import BacktestEngine
from strategies.example_strategy import VolumePriceActionStrategy


def main():
    """Test the VolumePriceActionStrategy"""
    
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
    
    # Create strategy: Volume and price action with weekly limit
    strategy = VolumePriceActionStrategy(
        symbol='BTCUSDT',
        volume_ma_period=20,        # 20-period volume MA
        volume_multiplier=1.5,      # 1.5x average volume for spike
        price_ma_period=50,         # 50-period price MA
        min_body_pct=0.3,           # Minimum 30% body for patterns
        max_trades_per_week=3,      # Maximum 3 trades per week
        stop_loss_pct=0.01,         # 1% stop loss
        take_profit_pct=0.02,       # 2% take profit
        initial_capital=10000.0,
    )
    
    # Create backtest engine
    engine = BacktestEngine(
        strategy=strategy,
        data=data,
        initial_capital=10000.0
    )
    
    # Run backtest
    print("🚀 Running backtest with VolumePriceActionStrategy...\n")
    print("   Strategy features:")
    print("   - Candlestick pattern recognition (bullish/bearish)")
    print("   - Volume spike detection (1.5x average)")
    print("   - Volume trend analysis")
    print("   - Weekly trading limit (max 3 trades/week)")
    print("   - Stop loss: 1%, Take profit: 2%\n")
    
    results = engine.run()
    
    # Print results
    print(engine.get_results_summary())
    
    # Analyze weekly trading frequency
    if results['trades']:
        trades_df = pd.DataFrame(results['trades'])
        trades_df['entry_time'] = pd.to_datetime(trades_df['entry_time'])
        trades_df['exit_time'] = pd.to_datetime(trades_df['exit_time'])
        
        # Calculate week identifiers
        def get_week_key(timestamp):
            if pd.isna(timestamp):
                return None
            ts = pd.to_datetime(timestamp)
            year, week, _ = ts.isocalendar()
            return f"{year}-W{week:02d}"
        
        trades_df['entry_week'] = trades_df['entry_time'].apply(get_week_key)
        trades_df['exit_week'] = trades_df['exit_time'].apply(get_week_key)
        
        # Count trades per week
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
        
        # Verify weekly limit
        if trades_per_week.max() > 3:
            print(f"\n⚠️  WARNING: Some weeks have more than 3 trades!")
            for week, count in trades_per_week[trades_per_week > 3].items():
                print(f"      {week}: {count} trades")
        else:
            print(f"\n✅ SUCCESS: No week has more than 3 trades!")
            print(f"   Weeks with exactly 3 trades: {len(trades_per_week[trades_per_week == 3])}")
        
        # Show trade details
        print(f"\n📊 Trade Details:")
        for idx, trade in trades_df.iterrows():
            entry_reason = trade.get('entry_reason', 'N/A')
            exit_reason = trade.get('exit_reason', 'N/A')
            pnl = trade.get('pnl', 0)
            print(f"   Trade {idx+1}: Entry={trade['entry_time']}, Exit={trade['exit_time']}, P&L=${pnl:.2f}")
            print(f"      Entry reason: {entry_reason}, Exit reason: {exit_reason}")
        
        # Save trades to CSV
        trades_df.to_csv('volume_strategy_trades.csv', index=False)
        print(f"\n💾 Saved {len(trades_df)} trades to volume_strategy_trades.csv")
    else:
        print("\n⚠️  No trades were executed")


if __name__ == "__main__":
    main()
