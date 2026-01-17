#!/usr/bin/env python3
"""
Analyze backtest trades to identify patterns and optimize strategy parameters
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from historical_data import HistoricalDataFetcher
from backtest_engine import BacktestEngine
from strategies.example_strategy import VolumePriceActionStrategy


def analyze_candlestick_at_entry(data: pd.DataFrame, entry_time: pd.Timestamp, bar_idx: int):
    """Analyze candlestick characteristics at entry point"""
    if bar_idx < 1 or bar_idx >= len(data):
        return None
    
    bar = data.iloc[bar_idx]
    prev_bar = data.iloc[bar_idx - 1]
    
    open_price = bar['open']
    high = bar['high']
    low = bar['low']
    close = bar['close']
    
    # Calculate body and wick sizes
    body = abs(close - open_price)
    upper_wick = high - max(open_price, close)
    lower_wick = min(open_price, close) - low
    total_range = high - low
    
    if total_range == 0:
        return None
    
    body_pct = body / total_range
    is_green = close > open_price
    
    return {
        'body_pct': body_pct,
        'is_green': is_green,
        'upper_wick_pct': upper_wick / total_range,
        'lower_wick_pct': lower_wick / total_range,
    }


def analyze_volume_at_entry(data: pd.DataFrame, entry_time: pd.Timestamp, bar_idx: int, volume_ma_period: int = 20):
    """Analyze volume characteristics at entry point"""
    if bar_idx < volume_ma_period:
        return None
    
    volumes = data['volume'].iloc[:bar_idx+1]
    volume_ma = volumes.rolling(window=volume_ma_period).mean().iloc[-1]
    current_volume = data.iloc[bar_idx]['volume']
    
    # Volume spike ratio
    volume_ratio = current_volume / volume_ma if volume_ma > 0 else 0
    
    # Volume trend (last 5 vs previous 5)
    if len(volumes) >= 10:
        recent_volumes = volumes.iloc[-5:]
        earlier_volumes = volumes.iloc[-10:-5]
        volume_trend = (recent_volumes.mean() / earlier_volumes.mean()) if earlier_volumes.mean() > 0 else 1.0
    else:
        volume_trend = 1.0
    
    return {
        'volume_ratio': volume_ratio,
        'volume_ma': volume_ma,
        'current_volume': current_volume,
        'volume_trend': volume_trend,
    }


def analyze_trade_patterns(trades_df: pd.DataFrame, historical_data: pd.DataFrame):
    """Analyze patterns in winning vs losing trades"""
    
    analysis_results = []
    
    for idx, trade in trades_df.iterrows():
        entry_time = pd.to_datetime(trade['entry_time'])
        exit_time = pd.to_datetime(trade['exit_time'])
        pnl = trade['pnl']
        is_winner = pnl > 0
        
        # Find entry bar index - find the closest bar to entry time
        entry_bar_idx = None
        min_diff = float('inf')
        for i, ts in enumerate(historical_data.index):
            diff = abs((ts - entry_time).total_seconds())
            if diff < min_diff:
                min_diff = diff
                entry_bar_idx = i
        
        if entry_bar_idx is None or min_diff > 3600:  # More than 1 hour difference
            continue
        
        # Analyze candlestick at entry
        candlestick_info = analyze_candlestick_at_entry(historical_data, entry_time, entry_bar_idx)
        
        # Analyze volume at entry
        volume_info = analyze_volume_at_entry(historical_data, entry_time, entry_bar_idx, volume_ma_period=20)
        
        if candlestick_info and volume_info:
            analysis_results.append({
                'trade_idx': idx,
                'is_winner': is_winner,
                'pnl': pnl,
                'duration_bars': trade['duration_bars'],
                'return_pct': trade['return_pct'],
                'body_pct': candlestick_info['body_pct'],
                'volume_ratio': volume_info['volume_ratio'],
                'volume_trend': volume_info['volume_trend'],
            })
    
    return pd.DataFrame(analysis_results)


def main():
    """Analyze backtest trades and provide optimization recommendations"""
    
    print("📊 Analyzing backtest trades to identify patterns...\n")
    
    # Fetch the same historical data used in backtest
    fetcher = HistoricalDataFetcher()
    end_date = datetime.now()
    start_date = end_date - timedelta(days=7)
    
    historical_data = fetcher.fetch_klines(
        symbol='BTCUSDT',
        interval='1m',
        start_date=start_date,
        end_date=end_date
    )
    
    # Load trades from CSV
    try:
        trades_df = pd.read_csv('volume_strategy_trades.csv')
    except FileNotFoundError:
        print("❌ Error: volume_strategy_trades.csv not found!")
        print("   Please run test_volume_strategy.py first to generate trade data.")
        return
    
    trades_df['entry_time'] = pd.to_datetime(trades_df['entry_time'])
    trades_df['exit_time'] = pd.to_datetime(trades_df['exit_time'])
    
    print(f"✅ Loaded {len(trades_df)} trades from backtest\n")
    
    # Analyze patterns
    patterns_df = analyze_trade_patterns(trades_df, historical_data)
    
    if len(patterns_df) == 0:
        print("⚠️  No patterns could be analyzed")
        return
    
    # Separate winners and losers
    winners = patterns_df[patterns_df['is_winner'] == True]
    losers = patterns_df[patterns_df['is_winner'] == False]
    
    print("=" * 70)
    print("PATTERN ANALYSIS: Winners vs Losers")
    print("=" * 70)
    
    print(f"\n📈 WINNERS ({len(winners)} trades):")
    if len(winners) > 0:
        print(f"   Average P&L: ${winners['pnl'].mean():.2f}")
        print(f"   Average duration: {winners['duration_bars'].mean():.1f} bars ({winners['duration_bars'].mean()/60:.1f} hours)")
        print(f"   Average body_pct: {winners['body_pct'].mean():.3f}")
        print(f"   Median body_pct: {winners['body_pct'].median():.3f}")
        print(f"   Average volume_ratio: {winners['volume_ratio'].mean():.3f}x")
        print(f"   Median volume_ratio: {winners['volume_ratio'].median():.3f}x")
        print(f"   Min volume_ratio: {winners['volume_ratio'].min():.3f}x")
        print(f"   Max volume_ratio: {winners['volume_ratio'].max():.3f}x")
        print(f"   Average volume_trend: {winners['volume_trend'].mean():.3f}x")
        
        print(f"\n   Winner details:")
        for idx, row in winners.iterrows():
            print(f"      Trade {int(row['trade_idx'])+1}: P&L=${row['pnl']:.2f}, "
                  f"body={row['body_pct']:.2f}, vol={row['volume_ratio']:.2f}x, "
                  f"duration={row['duration_bars']} bars")
    
    print(f"\n📉 LOSERS ({len(losers)} trades):")
    if len(losers) > 0:
        print(f"   Average P&L: ${losers['pnl'].mean():.2f}")
        print(f"   Average duration: {losers['duration_bars'].mean():.1f} bars ({losers['duration_bars'].mean()/60:.1f} hours)")
        print(f"   Average body_pct: {losers['body_pct'].mean():.3f}")
        print(f"   Median body_pct: {losers['body_pct'].median():.3f}")
        print(f"   Average volume_ratio: {losers['volume_ratio'].mean():.3f}x")
        print(f"   Median volume_ratio: {losers['volume_ratio'].median():.3f}x")
        print(f"   Min volume_ratio: {losers['volume_ratio'].min():.3f}x")
        print(f"   Max volume_ratio: {losers['volume_ratio'].max():.3f}x")
        print(f"   Average volume_trend: {losers['volume_trend'].mean():.3f}x")
        
        print(f"\n   Loser details:")
        for idx, row in losers.iterrows():
            print(f"      Trade {int(row['trade_idx'])+1}: P&L=${row['pnl']:.2f}, "
                  f"body={row['body_pct']:.2f}, vol={row['volume_ratio']:.2f}x, "
                  f"duration={row['duration_bars']} bars")
    
    print("\n" + "=" * 70)
    print("OPTIMIZATION RECOMMENDATIONS")
    print("=" * 70)
    
    # Volume multiplier recommendations
    if len(winners) > 0 and len(losers) > 0:
        winner_vol_min = winners['volume_ratio'].min()
        winner_vol_median = winners['volume_ratio'].median()
        loser_vol_max = losers['volume_ratio'].max()
        
        print(f"\n💡 Volume Multiplier:")
        print(f"   Current: 1.3x minimum, 3.0x maximum")
        if winner_vol_min > 0:
            print(f"   ✅ Winners had min volume: {winner_vol_min:.2f}x (suggest min: {max(1.2, winner_vol_min * 0.9):.2f}x)")
        if loser_vol_max > 0:
            print(f"   ⚠️  Losers had max volume: {loser_vol_max:.2f}x (suggest max: {min(3.5, loser_vol_max * 0.85):.2f}x)")
        if winner_vol_median > 0:
            print(f"   📊 Winner median: {winner_vol_median:.2f}x")
    
    # Body size recommendations
    if len(winners) > 0 and len(losers) > 0:
        winner_body_min = winners['body_pct'].min()
        winner_body_median = winners['body_pct'].median()
        loser_body_avg = losers['body_pct'].mean()
        
        print(f"\n💡 Candlestick Body Size (min_body_pct):")
        print(f"   Current: 0.5 (50%)")
        if winner_body_min > 0:
            print(f"   ✅ Winners had min body: {winner_body_min:.2f} (suggest min: {max(0.4, winner_body_min * 0.8):.2f})")
        if winner_body_median > 0:
            print(f"   📊 Winner median body: {winner_body_median:.2f}")
        if loser_body_avg > 0:
            print(f"   ⚠️  Losers avg body: {loser_body_avg:.2f}")
    
    # Stop loss recommendations
    if len(losers) > 0:
        loser_durations = losers['duration_bars']
        avg_loser_duration = loser_durations.mean()
        loser_returns = losers['return_pct'].abs()
        
        print(f"\n💡 Stop Loss:")
        print(f"   Current: 0.5% (0.005)")
        print(f"   ✅ Losers averaged: {loser_returns.mean()*100:.2f}% loss")
        print(f"   ⏱️  Losers reversed quickly (avg: {avg_loser_duration:.1f} bars = {avg_loser_duration/60:.1f} hours)")
    
    # Take profit recommendations
    if len(winners) > 0:
        winner_returns = winners['return_pct']
        winner_durations = winners['duration_bars']
        
        print(f"\n💡 Take Profit:")
        print(f"   Current: 1% (0.01)")
        print(f"   ✅ Winners averaged: {winner_returns.mean()*100:.2f}% return")
        print(f"   ⏱️  Winners held longer (avg: {winner_durations.mean():.1f} bars = {winner_durations.mean()/60:.1f} hours)")
        print(f"   💰 Best winner: {winner_returns.max()*100:.2f}% return")
    
    print("\n" + "=" * 70)
    print("SUMMARY STATISTICS")
    print("=" * 70)
    print(f"\nTotal trades: {len(patterns_df)}")
    print(f"Winners: {len(winners)} ({len(winners)/len(patterns_df)*100:.1f}%)")
    print(f"Losers: {len(losers)} ({len(losers)/len(patterns_df)*100:.1f}%)")
    if len(winners) > 0 and len(losers) > 0:
        profit_factor = abs(winners['pnl'].sum() / losers['pnl'].sum())
        print(f"Profit factor: {profit_factor:.2f}")
    
    # Save analysis to CSV
    patterns_df.to_csv('trade_patterns_analysis.csv', index=False)
    print(f"\n💾 Saved detailed analysis to trade_patterns_analysis.csv")


if __name__ == "__main__":
    main()
