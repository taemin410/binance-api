"""
Example trading strategy: Simple Moving Average Crossover
This is a basic example to demonstrate how to implement a strategy
"""

import pandas as pd
from strategies.base_strategy import BaseStrategy, Signal


class MovingAverageCrossoverStrategy(BaseStrategy):
    """
    Simple moving average crossover strategy
    
    Entry: Fast MA crosses above Slow MA (golden cross)
    Exit: Fast MA crosses below Slow MA (death cross)
    """
    
    def __init__(
        self,
        symbol: str,
        fast_period: int = 10,
        slow_period: int = 30,
        initial_capital: float = 10000.0
    ):
        """
        Initialize the strategy
        
        Args:
            symbol: Trading pair symbol
            fast_period: Fast moving average period
            slow_period: Slow moving average period
            initial_capital: Starting capital
        """
        super().__init__(
            name=f"MA_Crossover_{fast_period}_{slow_period}",
            symbol=symbol,
            initial_capital=initial_capital
        )
        self.fast_period = fast_period
        self.slow_period = slow_period
        self.previous_fast_ma = None
        self.previous_slow_ma = None
    
    def on_bar(self, bar: pd.Series, data: pd.DataFrame) -> Signal:
        """
        Strategy logic: Moving average crossover
        
        Args:
            bar: Current bar
            data: Historical data up to current bar
        
        Returns:
            Trading signal
        """
        # Need at least slow_period bars to calculate MAs
        if len(data) < self.slow_period:
            return Signal.HOLD
        
        # Calculate moving averages
        close_prices = data['close']
        fast_ma = close_prices.rolling(window=self.fast_period).mean().iloc[-1]
        slow_ma = close_prices.rolling(window=self.slow_period).mean().iloc[-1]
        
        # Check for crossover
        if self.previous_fast_ma is not None and self.previous_slow_ma is not None:
            # Golden cross: fast MA crosses above slow MA
            if (self.previous_fast_ma <= self.previous_slow_ma and 
                fast_ma > slow_ma):
                return Signal.BUY
            
            # Death cross: fast MA crosses below slow MA
            if (self.previous_fast_ma >= self.previous_slow_ma and 
                fast_ma < slow_ma):
                return Signal.SELL
        
        # Update previous values
        self.previous_fast_ma = fast_ma
        self.previous_slow_ma = slow_ma
        
        # Hold if we have a position, otherwise wait
        if self.position and self.position.is_open():
            return Signal.HOLD
        else:
            return Signal.HOLD

