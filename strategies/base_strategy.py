"""
Base strategy class that all trading strategies must inherit from
"""

from abc import ABC, abstractmethod
from typing import Dict, Optional, Any, List
from enum import Enum
import pandas as pd


class Signal(Enum):
    """Trading signals"""
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"
    CLOSE = "CLOSE"
    # Extra signals for hedging without closing the main long
    HEDGE_SHORT = "HEDGE_SHORT"   # open/maintain a separate short hedge
    HEDGE_CLOSE = "HEDGE_CLOSE"   # close the short hedge


class Position:
    """Represents an open trading position"""
    
    def __init__(
        self,
        symbol: str,
        side: str,  # 'LONG' or 'SHORT'
        entry_price: float,
        quantity: float,
        timestamp: pd.Timestamp,
        entry_reason: str = ""
    ):
        self.symbol = symbol
        self.side = side
        self.entry_price = entry_price
        self.quantity = quantity
        self.timestamp = timestamp
        self.entry_reason = entry_reason
        self.exit_price: Optional[float] = None
        self.exit_timestamp: Optional[pd.Timestamp] = None
        self.exit_reason: Optional[str] = None
    
    def calculate_pnl(self, current_price: float, fee_rate: float = 0.001) -> float:
        """
        Calculate profit/loss for this position
        
        Args:
            current_price: Current market price
            fee_rate: Trading fee rate (default 0.1% for Binance)
        
        Returns:
            P&L in quote currency (price difference only, fees are handled by the engine)
        """
        if self.side == 'LONG':
            return (current_price - self.entry_price) * self.quantity
        else:  # SHORT
            return (self.entry_price - current_price) * self.quantity
    
    def is_open(self) -> bool:
        """Check if position is still open"""
        return self.exit_price is None


class BaseStrategy(ABC):
    """
    Base class for all trading strategies
    
    All strategies must inherit from this class and implement the required methods
    """
    
    def __init__(
        self,
        name: str,
        symbol: str,
        initial_capital: float = 10000.0,
        fee_rate: float = 0.001,  # 0.1% per trade
        slippage: float = 0.0005  # 0.05% slippage
    ):
        """
        Initialize the strategy
        
        Args:
            name: Strategy name
            symbol: Trading pair symbol (e.g., 'BTCUSDT')
            initial_capital: Starting capital in quote currency
            fee_rate: Trading fee rate (default 0.1% for Binance)
            slippage: Expected slippage rate
        """
        self.name = name
        self.symbol = symbol
        self.initial_capital = initial_capital
        self.fee_rate = fee_rate
        self.slippage = slippage
        
        # State
        self.capital = initial_capital
        self.position: Optional[Position] = None
        self.trades: List[Dict[str, Any]] = []
        self.equity_curve: List[Dict[str, Any]] = []
        # Total notional currently invested in an open position (for pyramiding/partial logic)
        self.invested_notional: float = 0.0
        # Fraction of current position to close on next SELL signal (default: close all)
        self.close_fraction: float = 1.0
        
        # Strategy state (can be used by subclasses)
        self.data: Optional[pd.DataFrame] = None
        self.current_bar: Optional[pd.Series] = None
    
    @abstractmethod
    def on_bar(self, bar: pd.Series, data: pd.DataFrame) -> Signal:
        """
        Called for each bar/candle in the historical data
        
        Args:
            bar: Current bar data (Series with open, high, low, close, volume)
            data: Full historical DataFrame up to current bar
        
        Returns:
            Signal: BUY, SELL, HOLD, or CLOSE
        """
        pass
    
    def calculate_position_size(
        self,
        price: float,
        risk_percent: float = 0.02,
        stop_loss_price: Optional[float] = None
    ) -> float:
        """
        Calculate position size based on risk management
        
        Args:
            price: Entry price
            risk_percent: Percentage of capital to risk (default 2%)
            stop_loss_price: Stop loss price (if None, uses 2% of price)
        
        Returns:
            Position size in base currency
        """
        if stop_loss_price is None:
            stop_loss_price = price * 0.98  # Default 2% stop loss
        
        risk_amount = self.capital * risk_percent
        price_diff = abs(price - stop_loss_price)
        
        if price_diff == 0:
            return 0
        
        position_size = risk_amount / price_diff
        
        # Ensure we don't exceed available capital
        max_position = (self.capital * 0.95) / price  # Leave 5% buffer
        return min(position_size, max_position)
    
    def get_current_signal(self) -> Signal:
        """
        Get current trading signal based on strategy logic
        
        Returns:
            Current signal
        """
        if self.current_bar is None or self.data is None:
            return Signal.HOLD
        
        return self.on_bar(self.current_bar, self.data)
    
    def update_state(self, bar: pd.Series, data: pd.DataFrame):
        """Update strategy state with new bar"""
        self.current_bar = bar
        self.data = data
    
    def reset(self):
        """Reset strategy state (useful for backtesting)"""
        self.capital = self.initial_capital
        self.position = None
        self.trades = []
        self.equity_curve = []
        self.data = None
        self.current_bar = None
        self.invested_notional = 0.0
        self.close_fraction = 1.0

