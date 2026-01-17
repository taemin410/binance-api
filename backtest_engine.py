"""
Backtesting engine for trading strategies
Simulates strategy execution on historical data
"""

import pandas as pd
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
from strategies.base_strategy import BaseStrategy, Signal, Position

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BacktestEngine:
    """
    Engine for backtesting trading strategies on historical data
    """
    
    def __init__(
        self,
        strategy: BaseStrategy,
        data: pd.DataFrame,
        initial_capital: float = 10000.0
    ):
        """
        Initialize backtest engine
        
        Args:
            strategy: Strategy instance to backtest
            data: Historical price data (DataFrame with open, high, low, close, volume)
            initial_capital: Starting capital
        """
        self.strategy = strategy
        self.data = data.copy()
        self.initial_capital = initial_capital
        
        # Results
        self.trades: List[Dict[str, Any]] = []
        self.equity_curve: List[Dict[str, Any]] = []
        self.performance_metrics: Dict[str, Any] = {}
    
    def run(self) -> Dict[str, Any]:
        """
        Run the backtest
        
        Returns:
            Dictionary with backtest results and performance metrics
        """
        logger.info(f"Starting backtest for {self.strategy.name}")
        logger.info(f"Data period: {self.data.index[0]} to {self.data.index[-1]}")
        logger.info(f"Total bars: {len(self.data)}")
        
        # Reset strategy state
        self.strategy.reset()
        self.strategy.capital = self.initial_capital
        
        # Iterate through historical data
        for i in range(len(self.data)):
            current_bar = self.data.iloc[i]
            historical_data = self.data.iloc[:i+1]
            
            # Update strategy state
            self.strategy.update_state(current_bar, historical_data)
            
            # Get signal from strategy
            signal = self.strategy.get_current_signal()
            
            # Execute signal
            self._execute_signal(signal, current_bar, i)
            
            # Record equity
            self._record_equity(current_bar, i)
        
        # Close any open positions at the end
        if self.strategy.position and self.strategy.position.is_open():
            self._close_position(
                self.data.iloc[-1],
                "Backtest ended",
                len(self.data) - 1
            )
        
        # Calculate performance metrics
        self.performance_metrics = self._calculate_metrics()
        
        logger.info("Backtest completed")
        logger.info(f"Total trades: {len(self.trades)}")
        logger.info(f"Final capital: ${self.performance_metrics['final_capital']:.2f}")
        logger.info(f"Total return: {self.performance_metrics['total_return']:.2f}%")
        
        return {
            'trades': self.trades,
            'equity_curve': self.equity_curve,
            'metrics': self.performance_metrics
        }
    
    def _execute_signal(self, signal: Signal, bar: pd.Series, bar_index: int):
        """Execute a trading signal"""
        if signal == Signal.BUY:
            # If no open position, open a new long.
            if self.strategy.position is None or not self.strategy.position.is_open():
                self._open_long_position(bar, bar_index)
            # If a LONG is already open, allow pyramiding (add to position).
            elif self.strategy.position.side == 'LONG':
                self._add_to_long_position(bar, bar_index)
        
        elif signal == Signal.SELL:
            if self.strategy.position and self.strategy.position.is_open():
                if self.strategy.position.side == 'LONG':
                    # Allow partial closes using strategy.close_fraction
                    close_fraction = getattr(self.strategy, "close_fraction", 1.0)
                    self._close_position(bar, "Strategy signal", bar_index, close_fraction)
                    # Reset for next time
                    self.strategy.close_fraction = 1.0
        
        elif signal == Signal.CLOSE:
            if self.strategy.position and self.strategy.position.is_open():
                self._close_position(bar, "Strategy close signal", bar_index, 1.0)
        
        # Hedge-specific signals: manage a separate short hedge without touching the main long
        elif signal == Signal.HEDGE_SHORT:
            self._open_short_hedge(bar, bar_index)
        
        elif signal == Signal.HEDGE_CLOSE:
            self._close_hedge_position(bar, "Hedge close signal", bar_index)
    
    def _open_long_position(self, bar: pd.Series, bar_index: int):
        """Open a long position"""
        entry_price = bar['close'] * (1 + self.strategy.slippage)  # Add slippage
        
        # Calculate position size
        position_size = self.strategy.calculate_position_size(entry_price)
        
        if position_size <= 0:
            return
        
        # Calculate cost
        cost = entry_price * position_size
        fees = cost * self.strategy.fee_rate
        total_cost = cost + fees
        
        if total_cost > self.strategy.capital:
            # Adjust position size to fit available capital
            position_size = (self.strategy.capital * 0.99) / (entry_price * (1 + self.strategy.fee_rate))
            cost = entry_price * position_size
            fees = cost * self.strategy.fee_rate
            total_cost = cost + fees
        
        # Update capital
        self.strategy.capital -= total_cost
        
        # Create position
        self.strategy.position = Position(
            symbol=self.strategy.symbol,
            side='LONG',
            entry_price=entry_price,
            quantity=position_size,
            timestamp=bar.name,
            entry_reason=f"Strategy: {self.strategy.name}"
        )

        # Track invested notional on the strategy (for pyramiding / partial logic)
        self.strategy.invested_notional = entry_price * position_size
        
        logger.debug(f"Opened LONG position: {position_size:.6f} @ ${entry_price:.2f}")

    def _add_to_long_position(self, bar: pd.Series, bar_index: int):
        """Add to an existing long position (pyramiding)."""
        if not self.strategy.position or not self.strategy.position.is_open():
            return

        entry_price = bar['close'] * (1 + self.strategy.slippage)

        # Calculate additional position size using strategy's sizing logic
        additional_size = self.strategy.calculate_position_size(entry_price)

        if additional_size <= 0:
            return

        # Cost for the additional size
        cost = entry_price * additional_size
        fees = cost * self.strategy.fee_rate
        total_cost = cost + fees

        if total_cost > self.strategy.capital:
            # Adjust additional size to fit available capital
            additional_size = (self.strategy.capital * 0.99) / (entry_price * (1 + self.strategy.fee_rate))
            cost = entry_price * additional_size
            fees = cost * self.strategy.fee_rate
            total_cost = cost + fees

        if additional_size <= 0:
            return

        # Update capital
        self.strategy.capital -= total_cost

        # Update position: new weighted average entry price and quantity
        old_quantity = self.strategy.position.quantity
        old_entry_price = self.strategy.position.entry_price
        old_notional = old_entry_price * old_quantity
        new_notional = entry_price * additional_size

        total_quantity = old_quantity + additional_size
        if total_quantity <= 0:
            return

        weighted_entry_price = (old_notional + new_notional) / total_quantity

        self.strategy.position.entry_price = weighted_entry_price
        self.strategy.position.quantity = total_quantity

        # Update invested notional on the strategy
        self.strategy.invested_notional = weighted_entry_price * total_quantity

        logger.debug(
            f"Added to LONG position: +{additional_size:.6f} @ ${entry_price:.2f}, "
            f"new qty={total_quantity:.6f}, avg entry=${weighted_entry_price:.2f}"
        )
    
    def _close_position(self, bar: pd.Series, reason: str, bar_index: int, fraction: float = 1.0):
        """Close all or part of the current position.

        Args:
            bar: Current bar
            reason: Text reason for closing
            bar_index: Index of the bar in the data
            fraction: Fraction of the current position to close (0-1).
                      1.0 means full close, 0.5 means close half, etc.
        """
        if not self.strategy.position or not self.strategy.position.is_open():
            return

        # Clamp fraction to [0, 1]
        fraction = max(0.0, min(1.0, fraction))
        if fraction == 0.0:
            return

        exit_price = bar['close'] * (1 - self.strategy.slippage)  # Subtract slippage for exit
        
        # Determine quantity to close
        close_quantity = self.strategy.position.quantity * fraction
        remaining_quantity = self.strategy.position.quantity - close_quantity

        # Calculate proceeds for the closed part
        proceeds = exit_price * close_quantity
        fees = proceeds * self.strategy.fee_rate
        net_proceeds = proceeds - fees
        
        # Update capital
        self.strategy.capital += net_proceeds
        
        # Calculate P&L for the closed part (pro-rata of full-position PnL)
        full_pnl = self.strategy.position.calculate_pnl(exit_price, self.strategy.fee_rate)
        pnl = full_pnl * fraction
        
        # Record trade
        trade = {
            'entry_time': self.strategy.position.timestamp,
            'exit_time': bar.name,
            'symbol': self.strategy.position.symbol,
            'side': self.strategy.position.side,
            'entry_price': self.strategy.position.entry_price,
            'exit_price': exit_price,
            'quantity': close_quantity,
            'entry_fees': self.strategy.position.entry_price * close_quantity * self.strategy.fee_rate,
            'exit_fees': fees,
            'pnl': pnl,
            'return_pct': (pnl / (self.strategy.position.entry_price * close_quantity)) * 100
            if close_quantity > 0 else 0,
            'entry_reason': self.strategy.position.entry_reason,
            'exit_reason': reason,
            'duration_bars': bar_index - self.data.index.get_loc(self.strategy.position.timestamp)
        }
        
        self.trades.append(trade)
        self.strategy.trades.append(trade)
        
        # Update invested notional and position
        self.strategy.invested_notional *= (1 - fraction)

        if remaining_quantity <= 0 or fraction >= 0.999:
            # Full close
            self.strategy.position.exit_price = exit_price
            self.strategy.position.exit_timestamp = bar.name
            self.strategy.position.exit_reason = reason
            logger.debug(f"Closed position: P&L = ${pnl:.2f} ({trade['return_pct']:.2f}%)")
            self.strategy.position = None
            self.strategy.invested_notional = 0.0
        else:
            # Partial close: keep position open with reduced quantity
            self.strategy.position.quantity = remaining_quantity
            logger.debug(
                f"Partially closed position ({fraction*100:.1f}%): "
                f"closed_qty={close_quantity:.6f}, remaining_qty={remaining_quantity:.6f}, "
                f"P&L on closed={pnl:.2f}"
            )

    def _open_short_hedge(self, bar: pd.Series, bar_index: int):
        """
        Open a separate 1x short hedge sized to the current invested notional.
        This does NOT close the main long position.
        """
        # Require an existing long exposure to hedge
        if self.strategy.invested_notional <= 0:
            return

        # Do not open multiple hedges at once
        if getattr(self.strategy, "hedge_position", None) and self.strategy.hedge_position.is_open():
            return

        entry_price = bar["close"] * (1 - self.strategy.slippage)  # Short sell slightly below mid

        notional = self.strategy.invested_notional  # 1x hedge against current spot exposure
        quantity = notional / entry_price
        if quantity <= 0:
            return

        proceeds = entry_price * quantity
        fees = proceeds * self.strategy.fee_rate
        net_proceeds = proceeds - fees

        # Short sale increases cash (you receive proceeds up front)
        self.strategy.capital += net_proceeds

        self.strategy.hedge_position = Position(
            symbol=self.strategy.symbol,
            side="SHORT",
            entry_price=entry_price,
            quantity=quantity,
            timestamp=bar.name,
            entry_reason=f"Hedge: {self.strategy.name}",
        )

        logger.debug(
            f"Opened SHORT hedge: {quantity:.6f} @ ${entry_price:.2f}, "
            f"notional={notional:.2f}"
        )

    def _close_hedge_position(self, bar: pd.Series, reason: str, bar_index: int):
        """Close the separate short hedge position (full close)."""
        hedge = getattr(self.strategy, "hedge_position", None)
        if not hedge or not hedge.is_open():
            return

        exit_price = bar["close"] * (1 + self.strategy.slippage)  # Buy back slightly above mid

        quantity = hedge.quantity
        if quantity <= 0:
            return

        cost = exit_price * quantity
        fees = cost * self.strategy.fee_rate
        total_cost = cost + fees

        # Buying back the short reduces cash
        self.strategy.capital -= total_cost

        # P&L for the hedge (price-only, fees tracked separately)
        pnl = hedge.calculate_pnl(exit_price, self.strategy.fee_rate)

        trade = {
            "entry_time": hedge.timestamp,
            "exit_time": bar.name,
            "symbol": hedge.symbol,
            "side": hedge.side,
            "entry_price": hedge.entry_price,
            "exit_price": exit_price,
            "quantity": quantity,
            "entry_fees": hedge.entry_price * quantity * self.strategy.fee_rate,
            "exit_fees": fees,
            "pnl": pnl,
            "return_pct": (pnl / (hedge.entry_price * quantity)) * 100 if quantity > 0 else 0,
            "entry_reason": hedge.entry_reason,
            "exit_reason": reason,
            "duration_bars": bar_index - self.data.index.get_loc(hedge.timestamp),
        }

        self.trades.append(trade)
        self.strategy.trades.append(trade)

        hedge.exit_price = exit_price
        hedge.exit_timestamp = bar.name
        hedge.exit_reason = reason

        logger.debug(
            f"Closed SHORT hedge: qty={quantity:.6f}, exit=${exit_price:.2f}, "
            f"P&L={pnl:.2f} ({trade['return_pct']:.2f}%)"
        )

        self.strategy.hedge_position = None
    
    def _record_equity(self, bar: pd.Series, bar_index: int):
        """Record current equity (capital + position value)"""
        equity = self.strategy.capital
        
        current_price = bar['close']
        position_value = 0.0
        hedge_value = 0.0

        # Main spot position (typically LONG)
        if self.strategy.position and self.strategy.position.is_open():
            position_value = current_price * self.strategy.position.quantity
            # Equity = cash + current spot position value
            equity += position_value

        # Separate short hedge position:
        # When short, you received cash at entry and will owe quantity * price to buy back.
        # Equity impact is therefore -current_price * quantity (mark-to-market liability).
        if getattr(self.strategy, "hedge_position", None) and self.strategy.hedge_position.is_open():
            hedge = self.strategy.hedge_position
            if hedge.side == "SHORT":
                hedge_value = -current_price * hedge.quantity
                equity += hedge_value

        self.equity_curve.append({
            'timestamp': bar.name,
            'equity': equity,
            'capital': self.strategy.capital,
            'position_value': position_value,
            'hedge_value': hedge_value,
        })
    
    def _calculate_metrics(self) -> Dict[str, Any]:
        """Calculate performance metrics"""
        if not self.equity_curve:
            return {}
        
        equity_df = pd.DataFrame(self.equity_curve)
        equity_df.set_index('timestamp', inplace=True)
        
        # Use the strategy's final capital (after all positions are closed)
        # so that it matches the realized P&L from trades (including fees).
        final_capital = self.strategy.capital
        net_pnl = final_capital - self.initial_capital
        total_return = (net_pnl / self.initial_capital) * 100
        
        # Calculate returns
        equity_df['returns'] = equity_df['equity'].pct_change()
        
        # Sharpe ratio (annualized, assuming 252 trading days)
        if equity_df['returns'].std() > 0:
            sharpe_ratio = (equity_df['returns'].mean() / equity_df['returns'].std()) * (252 ** 0.5)
        else:
            sharpe_ratio = 0
        
        # Maximum drawdown
        equity_df['cummax'] = equity_df['equity'].cummax()
        equity_df['drawdown'] = ((equity_df['equity'] - equity_df['cummax']) / equity_df['cummax']) * 100
        max_drawdown = equity_df['drawdown'].min()
        
        # Win rate
        if self.trades:
            winning_trades = [t for t in self.trades if t['pnl'] > 0]
            win_rate = (len(winning_trades) / len(self.trades)) * 100
            
            # Average win/loss
            wins = [t['pnl'] for t in self.trades if t['pnl'] > 0]
            losses = [t['pnl'] for t in self.trades if t['pnl'] < 0]
            
            avg_win = sum(wins) / len(wins) if wins else 0
            avg_loss = sum(losses) / len(losses) if losses else 0
            
            # Profit factor
            gross_profit = sum(wins) if wins else 0
            gross_loss = abs(sum(losses)) if losses else 0
            profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0
        else:
            win_rate = 0
            avg_win = 0
            avg_loss = 0
            profit_factor = 0
        
        # Average trade duration
        if self.trades:
            avg_duration = sum(t['duration_bars'] for t in self.trades) / len(self.trades)
        else:
            avg_duration = 0

        # Fee-aware P&L breakdown
        if self.trades:
            gross_pnl = sum(t['pnl'] for t in self.trades)
            total_fees = sum(t['entry_fees'] + t['exit_fees'] for t in self.trades)
        else:
            gross_pnl = 0
            total_fees = 0

        # Period returns based on equity curve (last N calendar days)
        def _period_return(days: int) -> float:
            if equity_df.empty:
                return 0.0
            end_ts = equity_df.index[-1]
            start_ts = end_ts - pd.Timedelta(days=days)
            sub = equity_df[equity_df.index >= start_ts]
            if len(sub) < 2:
                return 0.0
            start_equity = sub['equity'].iloc[0]
            end_equity = sub['equity'].iloc[-1]
            if start_equity <= 0:
                return 0.0
            return (end_equity - start_equity) / start_equity * 100

        return_1d = _period_return(1)
        return_1w = _period_return(7)
        return_2w = _period_return(14)
        return_30d = _period_return(30)
        
        return {
            'initial_capital': self.initial_capital,
            'final_capital': final_capital,
            'total_return': total_return,
            'total_trades': len(self.trades),
            'winning_trades': len([t for t in self.trades if t['pnl'] > 0]) if self.trades else 0,
            'losing_trades': len([t for t in self.trades if t['pnl'] < 0]) if self.trades else 0,
            'win_rate': win_rate,
            'sharpe_ratio': sharpe_ratio,
            'max_drawdown': max_drawdown,
            'profit_factor': profit_factor,
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'avg_trade_duration': avg_duration,
            # Net P&L fully reconciles with capital movement (includes fees)
            'total_pnl': net_pnl,
            # Additional detail for clarity
            'gross_pnl': gross_pnl,
            'total_fees': total_fees,
            # Period returns
            'return_1d': return_1d,
            'return_1w': return_1w,
            'return_2w': return_2w,
            'return_30d': return_30d,
        }
    
    def get_results_summary(self) -> str:
        """Get a formatted summary of backtest results"""
        if not self.performance_metrics:
            return "No results available. Run backtest first."
        
        m = self.performance_metrics
        
        summary = f"""
╔═══════════════════════════════════════════════════════════╗
║              BACKTEST RESULTS SUMMARY                      ║
╠═══════════════════════════════════════════════════════════╣
║ Strategy: {self.strategy.name:<45} ║
║ Symbol: {self.strategy.symbol:<47} ║
╠═══════════════════════════════════════════════════════════╣
║ PERFORMANCE METRICS                                        ║
╠═══════════════════════════════════════════════════════════╣
║ Initial Capital:     ${m['initial_capital']:>15,.2f}      ║
║ Final Capital:       ${m['final_capital']:>15,.2f}      ║
║ Total Return:        {m['total_return']:>15.2f}%      ║
║ Net P&L (after fees):${m['total_pnl']:>15,.2f}      ║
║ Gross P&L (price):   ${m['gross_pnl']:>15,.2f}      ║
║ Total Fees Paid:     ${m['total_fees']:>15,.2f}      ║
╠═══════════════════════════════════════════════════════════╣
║ PERIOD RETURNS (NET, AFTER FEES)                          ║
╠═══════════════════════════════════════════════════════════╣
║ Period        │    1 Day     │    1 Week    │   2 Weeks   │   30 Days   ║
║ Return (%)    │{m['return_1d']:>8.2f}%   │{m['return_1w']:>8.2f}%   │{m['return_2w']:>8.2f}%   │{m['return_30d']:>8.2f}%   ║
╠═══════════════════════════════════════════════════════════╣
║ TRADE STATISTICS                                          ║
╠═══════════════════════════════════════════════════════════╣
║ Total Trades:        {m['total_trades']:>15}          ║
║ Winning Trades:      {m['winning_trades']:>15}          ║
║ Losing Trades:       {m['losing_trades']:>15}          ║
║ Win Rate:            {m['win_rate']:>15.2f}%      ║
║ Profit Factor:       {m['profit_factor']:>15.2f}      ║
║ Avg Win:             ${m['avg_win']:>15,.2f}      ║
║ Avg Loss:            ${m['avg_loss']:>15,.2f}      ║
╠═══════════════════════════════════════════════════════════╣
║ RISK METRICS                                              ║
╠═══════════════════════════════════════════════════════════╣
║ Sharpe Ratio:        {m['sharpe_ratio']:>15.2f}      ║
║ Max Drawdown:        {m['max_drawdown']:>15.2f}%      ║
║ Avg Trade Duration:  {m['avg_trade_duration']:>15.1f} bars ║
╚═══════════════════════════════════════════════════════════╝
"""
        return summary

