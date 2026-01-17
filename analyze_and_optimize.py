#!/usr/bin/env python3
"""
Analyze backtest results and optimize strategy parameters
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from historical_data import HistoricalDataFetcher
from backtest_engine import BacktestEngine
from strategies.example_strategy import VolumePriceActionStrategy


def analyze_trades(data: pd.DataFrame, trades_df: pd.DataFrame) -> dict:
    """Analyze trade patterns to identify what works"""
    
    analysis = {
        'winning_trades': [],
        'losing_trades': [],
        'patterns': {}
    }
    
    for idx, trade in trades_df.iterrows():
        entry_time = pd.to_datetime(trade['entry_time'])
        exit_time = pd.to_datetime(trade['exit_time'])
        pnl = trade['pnl']
        
        # Get data around the trade
        entry_idx = data.index.get_indexer([entry_time], method='nearest')[0]
        exit_idx = data.index.get_indexer([exit_time], method='nearest')[0]
        
        if entry_idx < 0 or exit_idx < 0:
            continue
        
        # Get bars around entry (lookback window)
        lookback = min(20, entry_idx)
        entry_window = data.iloc[entry_idx - lookback:entry_idx + 1]
        
        # Calculate metrics at entry
        entry_bar = data.iloc[entry_idx]
        entry_volume = entry_bar['volume']
        entry_volumes = entry_window['volume']
        volume_ma = entry_volumes.rolling(window=20).mean().iloc[-1] if len(entry_volumes) >= 20 else entry_volumes.mean()
        
        entry_prices = entry_window['close']
        price_ma = entry_prices.rolling(window=50).mean().iloc[-1] if len(entry_prices) >= 50 else entry_prices.mean()
        
        volume_spike = entry_volume / volume_ma if volume_ma > 0 else 1.0
        price_vs_ma = entry_bar['close'] / price_ma if price_ma > 0 else 1.0
        
        # Volume trend (last 5 vs previous 5)
        if len(entry_volumes) >= 10:
            recent_vol = entry_volumes.iloc[-5:].mean()
            earlier_vol = entry_volumes.iloc[-10:-5].mean() if len(entry_volumes) >= 10 else entry_volumes.iloc[:5].mean()
            volume_trend = recent_vol / earlier_vol if earlier_vol > 0 else 1.0
        else:
            volume_trend = 1.0
        
        # Candlestick pattern analysis
        if entry_idx > 0:
            prev_bar = data.iloc[entry_idx - 1]
            current_bar = entry_bar
            
            body_size = abs(current_bar['close'] - current_bar['open'])
            total_range = current_bar['high'] - current_bar['low']
            body_pct = body_size / total_range if total_range > 0 else 0
            
            is_green = current_bar['close'] > current_bar['open']
            is_prev_red = prev_bar['close'] < prev_bar['open']
            
            # Pattern indicators
            bullish_engulfing = (is_green and is_prev_red and 
                                current_bar['open'] < prev_bar['close'] and 
                                current_bar['close'] > prev_bar['open'])
            
            large_body = body_pct >= 0.6
        else:
            bullish_engulfing = False
            large_body = False
            body_pct = 0
        
        trade_info = {
            'pnl': pnl,
            'volume_spike': volume_spike,
            'price_vs_ma': price_vs_ma,
            'volume_trend': volume_trend,
            'body_pct': body_pct,
            'bullish_engulfing': bullish_engulfing,
            'large_body': large_body,
            'entry_price': entry_bar['close'],
            'exit_price': data.iloc[exit_idx]['close'],
            'duration_bars': exit_idx - entry_idx,
        }
        
        if pnl > 0:
            analysis['winning_trades'].append(trade_info)
        else:
            analysis['losing_trades'].append(trade_info)
    
    return analysis


def optimize_parameters(analysis: dict) -> dict:
    """Optimize parameters based on trade analysis"""
    
    winners = analysis['winning_trades']
    losers = analysis['losing_trades']
    
    if not winners or not losers:
        print("⚠️  Not enough data to optimize. Using defaults.")
        return {
            'volume_multiplier': 1.5,
            'volume_ma_period': 20,
            'price_ma_period': 50,
            'min_body_pct': 0.3,
            'stop_loss_pct': 0.01,
            'take_profit_pct': 0.02,
        }
    
    # Analyze winning vs losing patterns
    winner_vol_spikes = [t['volume_spike'] for t in winners]
    loser_vol_spikes = [t['volume_spike'] for t in losers]
    
    winner_vol_trends = [t['volume_trend'] for t in winners]
    loser_vol_trends = [t['volume_trend'] for t in losers]
    
    winner_body_pcts = [t['body_pct'] for t in winners]
    loser_body_pcts = [t['body_pct'] for t in losers]
    
    winner_price_vs_ma = [t['price_vs_ma'] for t in winners]
    loser_price_vs_ma = [t['price_vs_ma'] for t in losers]
    
    # Find optimal volume multiplier (higher threshold if winners have higher spikes)
    avg_winner_vol = np.mean(winner_vol_spikes) if winner_vol_spikes else 1.5
    avg_loser_vol = np.mean(loser_vol_spikes) if loser_vol_spikes else 1.5
    optimal_vol_multiplier = max(1.3, min(2.5, avg_winner_vol * 0.9))  # Slightly conservative
    
    # Find optimal take profit (analyze actual winners)
    winner_returns = [abs(t['exit_price'] - t['entry_price']) / t['entry_price'] for t in winners]
    optimal_take_profit = np.percentile(winner_returns, 75) if winner_returns else 0.02  # 75th percentile
    
    # Find optimal stop loss (analyze actual losers)
    loser_returns = [abs(t['exit_price'] - t['entry_price']) / t['entry_price'] for t in losers]
    optimal_stop_loss = np.percentile(loser_returns, 75) if loser_returns else 0.01  # 75th percentile
    
    # Body size requirement (winners tend to have larger bodies)
    avg_winner_body = np.mean(winner_body_pcts) if winner_body_pcts else 0.3
    optimal_min_body = max(0.2, min(0.5, avg_winner_body * 0.8))
    
    # Price vs MA requirement (winners tend to be closer to or above MA)
    avg_winner_ma = np.mean(winner_price_vs_ma) if winner_price_vs_ma else 0.98
    optimal_ma_threshold = max(0.95, min(1.02, avg_winner_ma * 0.99))
    
    return {
        'volume_multiplier': round(optimal_vol_multiplier, 2),
        'volume_ma_period': 20,  # Keep standard
        'price_ma_period': 50,   # Keep standard
        'min_body_pct': round(optimal_min_body, 2),
        'stop_loss_pct': round(optimal_stop_loss, 3),
        'take_profit_pct': round(optimal_take_profit, 3),
        'ma_threshold': round(optimal_ma_threshold, 3),
    }


def run_optimization():
    """Run optimization process"""
    
    print("🔍 Analyzing backtest results and optimizing strategy parameters...\n")
    
    # Initialize data fetcher
    fetcher = HistoricalDataFetcher()
    
    # Fetch data (1 week of 1-minute candles)
    print("📊 Fetching historical data...")
    end_date = datetime.now()
    start_date = end_date - timedelta(days=7)
    
    data = fetcher.fetch_klines(
        symbol='BTCUSDT',
        interval='1m',
        start_date=start_date,
        end_date=end_date
    )
    
    print(f"✅ Fetched {len(data)} candles\n")
    
    # Run initial backtest with default parameters
    print("📈 Running backtest with default parameters...")
    strategy_default = VolumePriceActionStrategy(
        symbol='BTCUSDT',
        volume_ma_period=20,
        volume_multiplier=1.5,
        price_ma_period=50,
        min_body_pct=0.3,
        max_trades_per_week=3,
        stop_loss_pct=0.01,
        take_profit_pct=0.02,
        initial_capital=10000.0,
    )
    
    engine_default = BacktestEngine(strategy=strategy_default, data=data, initial_capital=10000.0)
    results_default = engine_default.run()
    
    if not results_default['trades']:
        print("⚠️  No trades found. Cannot optimize.")
        return
    
    trades_df = pd.DataFrame(results_default['trades'])
    
    print(f"✅ Executed {len(trades_df)} trades with default parameters")
    print(f"   Total Return: {results_default['metrics']['total_return']:.2f}%")
    print(f"   Win Rate: {results_default['metrics'].get('win_rate', 0):.2f}%\n")
    
    # Analyze trades
    print("🔍 Analyzing trade patterns...")
    analysis = analyze_trades(data, trades_df)
    
    winners = analysis['winning_trades']
    losers = analysis['losing_trades']
    
    if winners:
        print(f"\n📊 Winning Trade Patterns ({len(winners)} trades):")
        print(f"   Avg Volume Spike: {np.mean([t['volume_spike'] for t in winners]):.2f}x")
        print(f"   Avg Volume Trend: {np.mean([t['volume_trend'] for t in winners]):.2f}x")
        print(f"   Avg Body Size: {np.mean([t['body_pct'] for t in winners]):.2f}")
        print(f"   Avg Price vs MA: {np.mean([t['price_vs_ma'] for t in winners]):.3f}")
        print(f"   Avg P&L: ${np.mean([t['pnl'] for t in winners]):.2f}")
    
    if losers:
        print(f"\n📉 Losing Trade Patterns ({len(losers)} trades):")
        print(f"   Avg Volume Spike: {np.mean([t['volume_spike'] for t in losers]):.2f}x")
        print(f"   Avg Volume Trend: {np.mean([t['volume_trend'] for t in losers]):.2f}x")
        print(f"   Avg Body Size: {np.mean([t['body_pct'] for t in losers]):.2f}")
        print(f"   Avg Price vs MA: {np.mean([t['price_vs_ma'] for t in losers]):.3f}")
        print(f"   Avg P&L: ${np.mean([t['pnl'] for t in losers]):.2f}")
    
    # Optimize parameters
    print("\n🎯 Optimizing parameters based on analysis...")
    optimal_params = optimize_parameters(analysis)
    
    print(f"\n✅ Recommended Optimal Parameters:")
    print(f"   Volume Multiplier: {optimal_params['volume_multiplier']}x")
    print(f"   Min Body Size: {optimal_params['min_body_pct']*100:.0f}%")
    print(f"   Stop Loss: {optimal_params['stop_loss_pct']*100:.2f}%")
    print(f"   Take Profit: {optimal_params['take_profit_pct']*100:.2f}%")
    
    # Test optimized parameters
    print(f"\n🚀 Testing optimized parameters...")
    strategy_optimized = VolumePriceActionStrategy(
        symbol='BTCUSDT',
        volume_ma_period=optimal_params['volume_ma_period'],
        volume_multiplier=optimal_params['volume_multiplier'],
        price_ma_period=optimal_params['price_ma_period'],
        min_body_pct=optimal_params['min_body_pct'],
        max_trades_per_week=3,
        stop_loss_pct=optimal_params['stop_loss_pct'],
        take_profit_pct=optimal_params['take_profit_pct'],
        initial_capital=10000.0,
    )
    
    engine_optimized = BacktestEngine(strategy=strategy_optimized, data=data, initial_capital=10000.0)
    results_optimized = engine_optimized.run()
    
    print(f"\n📊 Comparison:")
    print(f"   {'Metric':<25} {'Default':<15} {'Optimized':<15} {'Change'}")
    print(f"   {'-'*70}")
    
    default_return = results_default['metrics']['total_return']
    optimized_return = results_optimized['metrics']['total_return']
    change = optimized_return - default_return
    
    default_winrate = results_default['metrics'].get('win_rate', 0)
    optimized_winrate = results_optimized['metrics'].get('win_rate', 0)
    winrate_change = optimized_winrate - default_winrate
    
    default_trades = len(results_default['trades'])
    optimized_trades = len(results_optimized['trades'])
    
    print(f"   {'Total Return (%)':<25} {default_return:>12.2f}%   {optimized_return:>12.2f}%   {change:>+.2f}%")
    print(f"   {'Win Rate (%)':<25} {default_winrate:>12.2f}%   {optimized_winrate:>12.2f}%   {winrate_change:>+.2f}%")
    print(f"   {'Total Trades':<25} {default_trades:>15}   {optimized_trades:>15}")
    
    # Save optimized parameters
    print(f"\n💾 Saving optimized parameters...")
    with open('optimized_strategy_params.txt', 'w') as f:
        f.write("Optimized Strategy Parameters\n")
        f.write("=" * 50 + "\n\n")
        for key, value in optimal_params.items():
            f.write(f"{key}: {value}\n")
    
    print(f"✅ Optimized parameters saved to optimized_strategy_params.txt")
    
    return optimal_params


if __name__ == "__main__":
    optimal_params = run_optimization()
