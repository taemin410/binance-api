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
        current_price = bar['close']
        
        if signal == Signal.BUY:
            if self.strategy.position is None or not self.strategy.position.is_open():
                self._open_long_position(bar, bar_index)
        
        elif signal == Signal.SELL:
            if self.strategy.position and self.strategy.position.is_open():
                if self.strategy.position.side == 'LONG':
                    self._close_position(bar, "Strategy signal", bar_index)
        
        elif signal == Signal.CLOSE:
            if self.strategy.position and self.strategy.position.is_open():
                self._close_position(bar, "Strategy close signal", bar_index)
    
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
        
        logger.debug(f"Opened LONG position: {position_size:.6f} @ ${entry_price:.2f}")
    
    def _close_position(self, bar: pd.Series, reason: str, bar_index: int):
        """Close the current position"""
        if not self.strategy.position or not self.strategy.position.is_open():
            return
        
        exit_price = bar['close'] * (1 - self.strategy.slippage)  # Subtract slippage for exit
        
        # Calculate proceeds
        proceeds = exit_price * self.strategy.position.quantity
        fees = proceeds * self.strategy.fee_rate
        net_proceeds = proceeds - fees
        
        # Update capital
        self.strategy.capital += net_proceeds
        
        # Calculate P&L
        pnl = self.strategy.position.calculate_pnl(exit_price, self.strategy.fee_rate)
        
        # Record trade
        trade = {
            'entry_time': self.strategy.position.timestamp,
            'exit_time': bar.name,
            'symbol': self.strategy.position.symbol,
            'side': self.strategy.position.side,
            'entry_price': self.strategy.position.entry_price,
            'exit_price': exit_price,
            'quantity': self.strategy.position.quantity,
            'entry_fees': self.strategy.position.entry_price * self.strategy.position.quantity * self.strategy.fee_rate,
            'exit_fees': fees,
            'pnl': pnl,
            'return_pct': (pnl / (self.strategy.position.entry_price * self.strategy.position.quantity)) * 100,
            'entry_reason': self.strategy.position.entry_reason,
            'exit_reason': reason,
            'duration_bars': bar_index - self.data.index.get_loc(self.strategy.position.timestamp)
        }
        
        self.trades.append(trade)
        self.strategy.trades.append(trade)
        
        # Update position
        self.strategy.position.exit_price = exit_price
        self.strategy.position.exit_timestamp = bar.name
        self.strategy.position.exit_reason = reason
        
        logger.debug(f"Closed position: P&L = ${pnl:.2f} ({trade['return_pct']:.2f}%)")
        
        # Clear position
        self.strategy.position = None
    
    def _record_equity(self, bar: pd.Series, bar_index: int):
        """Record current equity (capital + position value)"""
        equity = self.strategy.capital
        
        if self.strategy.position and self.strategy.position.is_open():
            current_price = bar['close']
            position_value = current_price * self.strategy.position.quantity
            # While the position is open, equity is cash + current position value.
            # Fees are already deducted from capital at entry (and will be again at exit),
            # so we do not subtract them here to avoid double-counting.
            equity += position_value
        
        self.equity_curve.append({
            'timestamp': bar.name,
            'equity': equity,
            'capital': self.strategy.capital,
            'position_value': position_value if self.strategy.position and self.strategy.position.is_open() else 0
        })
    
    def _calculate_metrics(self) -> Dict[str, Any]:
        """Calculate performance metrics"""
        if not self.equity_curve:
            return {}
        
        equity_df = pd.DataFrame(self.equity_curve)
        equity_df.set_index('timestamp', inplace=True)
        
        # Use the strategy's final capital (after all positions are closed)
        # so that it matches the realized P&L from trades.
        final_capital = self.strategy.capital
        total_return = ((final_capital - self.initial_capital) / self.initial_capital) * 100
        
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
            'total_pnl': sum(t['pnl'] for t in self.trades) if self.trades else 0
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
║ Total P&L:           ${m['total_pnl']:>15,.2f}      ║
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

