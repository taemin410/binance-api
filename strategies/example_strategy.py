"""
Example trading strategies.

- MovingAverageCrossoverStrategy: simple MA crossover example
- RSIMeanReversionStrategy: custom 1-minute pyramiding + hedge strategy
- SlippageResilientBreakoutStrategy: breakout trend-following design to trade
  less often and aim for moves large enough to overcome slippage and fees.
- SimpleMovingAverageTrendStrategy: very simple 1-MA trend follower
  (long when price is above MA, flat when below).
- MinimalTradesTrendStrategy: slow MA trend with a band + cooldown to
  minimize the number of trades.
"""

from typing import Optional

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
        close_prices = data["close"]
        fast_ma = close_prices.rolling(window=self.fast_period).mean().iloc[-1]
        slow_ma = close_prices.rolling(window=self.slow_period).mean().iloc[-1]
        
        # Check for crossover
        if self.previous_fast_ma is not None and self.previous_slow_ma is not None:
            # Golden cross: fast MA crosses above slow MA
            if (self.previous_fast_ma <= self.previous_slow_ma and 
                fast_ma > slow_ma):
                self.previous_fast_ma = fast_ma
                self.previous_slow_ma = slow_ma
                return Signal.BUY
            
            # Death cross: fast MA crosses below slow MA
            if (self.previous_fast_ma >= self.previous_slow_ma and 
                fast_ma < slow_ma):
                self.previous_fast_ma = fast_ma
                self.previous_slow_ma = slow_ma
                return Signal.SELL
        
        # Update previous values
        self.previous_fast_ma = fast_ma
        self.previous_slow_ma = slow_ma
        
        # Hold by default
        return Signal.HOLD


class RSIMeanReversionStrategy(BaseStrategy):
    """
    RSI mean-reversion strategy.

    Idea:
    - Go LONG when market is oversold (RSI <= oversold level).
    - Exit LONG when market is overbought (RSI >= overbought level).

    This uses standard 14-period RSI on closing prices.
    """

    def __init__(
        self,
        symbol: str,
        rsi_period: int = 14,
        oversold: float = 30.0,
        overbought: float = 70.0,
        initial_capital: float = 10000.0,
    ):
        """
        Initialize the RSI mean-reversion strategy.

        Args:
            symbol: Trading pair symbol, e.g. 'BTCUSDT'
            rsi_period: Lookback period for RSI
            oversold: RSI threshold to enter long
            overbought: RSI threshold to exit long
            initial_capital: Starting capital
        """
        super().__init__(
            name=f"RSI_MeanReversion_{rsi_period}_{int(oversold)}_{int(overbought)}",
            symbol=symbol,
            initial_capital=initial_capital,
        )
        # These RSI attributes are no longer used by the custom pyramiding logic,
        # but kept for compatibility if you still want to use RSI elsewhere.
        self.rsi_period = rsi_period
        self.oversold = oversold
        self.overbought = overbought

        # State for the custom behaviour:
        #  - track consecutive up/down closes
        #  - ensure the initial 20% buy happens only once
        self.up_count = 0
        self.down_count = 0
        self.last_close = None
        self.initial_order_placed = False

    def calculate_position_size(
        self,
        price: float,
        risk_percent: float = 0.02,
        stop_loss_price: Optional[float] = None
    ) -> float:
        """
        Override position sizing:
        - First buy: use 20% of initial capital.
        - Add-on buys: use 50% of the *current invested notional*.
        """
        # No open position (initial entry): use 20% of initial capital
        if self.position is None or not self.position.is_open():
            notional = self.initial_capital * 0.20
        else:
            # Add 50% of the already invested notional
            notional = self.invested_notional * 0.50

        if notional <= 0:
            return 0.0

        position_size = notional / price

        # Respect available capital (leave a small buffer)
        max_position = (self.capital * 0.95) / price if self.capital > 0 else 0.0
        return max(0.0, min(position_size, max_position))

    def on_bar(self, bar: pd.Series, data: pd.DataFrame) -> Signal:
        """
        Custom 1-minute behaviour:

        - At start: use 20% of initial capital to buy (once).
        - If price goes up 3 minutes consecutively:
            * If a short hedge is open: close the hedge.
            * Else: BUY (add 50% of invested capital).
        - If price goes down 3 minutes consecutively:
            * Open a separate 1x SHORT hedge (without closing the long).
        """
        close = bar["close"]

        # Handle first bar
        if self.last_close is None:
            self.last_close = close
            # Place the initial 20% buy on the very first bar
            if not self.initial_order_placed:
                self.initial_order_placed = True
                return Signal.BUY
            return Signal.HOLD

        # Update up/down counters
        if close > self.last_close:
            self.up_count += 1
            self.down_count = 0
        elif close < self.last_close:
            self.down_count += 1
            self.up_count = 0
        else:
            # Flat tick resets both
            self.up_count = 0
            self.down_count = 0

        self.last_close = close

        has_position = self.position is not None and self.position.is_open()
        has_hedge = getattr(self, "hedge_position", None) is not None and getattr(
            self, "hedge_position"
        ).is_open()

        # If we somehow still don't have the initial long, ensure we open it once
        if not has_position and not self.initial_order_placed:
            self.initial_order_placed = True
            return Signal.BUY

        # Rule 1: 3 consecutive up minutes
        if has_position and self.up_count >= 3:
            self.up_count = 0
            # If a hedge exists, first close the hedge (protection no longer needed)
            if has_hedge:
                return Signal.HEDGE_CLOSE
            # Otherwise add 50% more long exposure
            return Signal.BUY

        # Rule 2: 3 consecutive down minutes -> open a 1x short hedge (do not close the long)
        if has_position and self.down_count >= 3:
            self.down_count = 0
            if not has_hedge:
                return Signal.HEDGE_SHORT

        # Otherwise, HOLD
        return Signal.HOLD


class SlippageResilientBreakoutStrategy(BaseStrategy):
    """
    Breakout trend-following strategy designed to trade infrequently and seek
    larger moves (relative to slippage and fees).

    Logic on 1-minute bars:
    - Entry:
        * No open position.
        * Price closes above the highest high of the last `lookback_bars`
          by at least `breakout_pct`.
        * Also obeys a cool-down period since the last exit.
    - Exit (while long):
        * Price falls to or below entry_price * (1 - stop_pct)  -> stop loss.
        * Price rises to or above entry_price * (1 + take_profit_pct) -> take profit.
    """

    def __init__(
        self,
        symbol: str,
        lookback_bars: int = 360,        # e.g. last 6h on 1m data
        breakout_pct: float = 0.003,     # 0.3% above prior high
        stop_pct: float = 0.01,          # 1% stop
        take_profit_pct: float = 0.03,   # 3% take profit
        cooldown_bars: int = 60,         # wait at least 60 bars (~1h) after exit
        initial_capital: float = 10000.0,
    ):
        super().__init__(
            name=(
                f"SlippageBreakout_lb{lookback_bars}_"
                f"bo{int(breakout_pct*10000)}bp_"
                f"sl{int(stop_pct*100)}_tp{int(take_profit_pct*100)}"
            ),
            symbol=symbol,
            initial_capital=initial_capital,
        )
        self.lookback_bars = lookback_bars
        self.breakout_pct = breakout_pct
        self.stop_pct = stop_pct
        self.take_profit_pct = take_profit_pct
        self.cooldown_bars = cooldown_bars

        # Number of bars since last position was fully closed
        self.bars_since_exit = cooldown_bars

    def calculate_position_size(
        self,
        price: float,
        risk_percent: float = 0.02,
        stop_loss_price: Optional[float] = None,
    ) -> float:
        """
        Position sizing tuned to the configured stop distance.

        Risk `risk_percent` of current capital per trade, using the configured
        percentage stop (stop_pct). This keeps position sizes moderate so that
        slippage + fees are small relative to the expected move.
        """
        # Effective stop distance in price terms
        stop_loss_price = price * (1 - self.stop_pct)
        risk_amount = self.capital * risk_percent
        price_diff = price - stop_loss_price

        if price_diff <= 0 or risk_amount <= 0:
            return 0.0

        size = risk_amount / price_diff

        # Do not exceed 30% of capital in notional exposure
        max_notional = self.capital * 0.30
        max_size = max_notional / price if price > 0 else 0.0

        return max(0.0, min(size, max_size))

    def on_bar(self, bar: pd.Series, data: pd.DataFrame) -> Signal:
        """
        Breakout / stop / take-profit logic.
        """
        close = float(bar["close"])

        # Update cool-down tracker
        if self.position is None or not self.position.is_open():
            self.bars_since_exit += 1
        else:
            self.bars_since_exit = 0

        # Need enough history for breakout calculation
        if len(data) < self.lookback_bars + 1:
            return Signal.HOLD

        has_position = self.position is not None and self.position.is_open()

        # Exit logic if we have a position
        if has_position:
            entry_price = float(self.position.entry_price)
            # Hard stop
            if close <= entry_price * (1 - self.stop_pct):
                self.close_fraction = 1.0
                return Signal.SELL
            # Take profit
            if close >= entry_price * (1 + self.take_profit_pct):
                self.close_fraction = 1.0
                return Signal.SELL
            return Signal.HOLD

        # No open position: entry logic with cool-down
        if self.bars_since_exit < self.cooldown_bars:
            return Signal.HOLD

        recent_high = float(data["high"].iloc[-self.lookback_bars:-1].max())
        breakout_level = recent_high * (1 + self.breakout_pct)

        if recent_high > 0 and close > breakout_level:
            # reset cool-down (will be held at 0 while position is open)
            self.bars_since_exit = 0
            return Signal.BUY

        return Signal.HOLD


class SimpleMovingAverageTrendStrategy(BaseStrategy):
    """
    Very simple trend-following strategy on 1-minute bars:

    - Long when close > MA(period)
    - Flat when close < MA(period)

    No pyramiding, no hedging, no partial closes. This is intentionally
    minimal to make behaviour easy to understand and reason about.
    """

    def __init__(
        self,
        symbol: str,
        ma_period: int = 200,
        initial_capital: float = 10000.0,
    ):
        super().__init__(
            name=f"SimpleMATrend_{ma_period}",
            symbol=symbol,
            initial_capital=initial_capital,
        )
        self.ma_period = ma_period

    def on_bar(self, bar: pd.Series, data: pd.DataFrame) -> Signal:
        # Need enough data to compute MA
        if len(data) < self.ma_period:
            return Signal.HOLD

        close = data["close"]
        ma = close.rolling(window=self.ma_period).mean().iloc[-1]
        price = close.iloc[-1]

        has_position = self.position is not None and self.position.is_open()

        # If no position and price > MA -> go long
        if not has_position and price > ma:
            return Signal.BUY

        # If in a long and price < MA -> close the long
        if has_position and price < ma:
            self.close_fraction = 1.0
            return Signal.SELL

        return Signal.HOLD


class MinimalTradesTrendStrategy(BaseStrategy):
    """
    Slow trend-following strategy explicitly designed to minimize number of trades.

    - Uses a long moving average (ma_period).
    - Only enters when price is clearly above MA by a band (band_pct).
    - Only exits when price is clearly below MA by the band.
    - Enforces a cooldown in bars after each full exit before re-entering.
    """

    def __init__(
        self,
        symbol: str,
        ma_period: int = 1000,          # long MA on 1m data (~16–17 hours)
        band_pct: float = 0.01,         # 1% band around MA to avoid flip-flopping
        cooldown_bars: int = 720,       # wait ~12 hours after exit before re-entry
        initial_capital: float = 10000.0,
    ):
        super().__init__(
            name=f"MinimalTradesTrend_ma{ma_period}_band{int(band_pct*100)}",
            symbol=symbol,
            initial_capital=initial_capital,
        )
        self.ma_period = ma_period
        self.band_pct = band_pct
        self.cooldown_bars = cooldown_bars
        self.bars_since_exit = cooldown_bars

    def on_bar(self, bar: pd.Series, data: pd.DataFrame) -> Signal:
        # Need enough data for MA
        if len(data) < self.ma_period:
            return Signal.HOLD

        close_series = data["close"]
        ma = close_series.rolling(window=self.ma_period).mean().iloc[-1]
        price = close_series.iloc[-1]

        has_position = self.position is not None and self.position.is_open()

        # Track time since last flat state
        if has_position:
            self.bars_since_exit = 0
        else:
            self.bars_since_exit += 1

        upper_band = ma * (1 + self.band_pct)
        lower_band = ma * (1 - self.band_pct)

        # Exit condition: only close when price is clearly below lower band
        if has_position and price < lower_band:
            self.close_fraction = 1.0
            return Signal.SELL

        # Entry condition: only enter when no position, cooldown satisfied and price above upper band
        if (not has_position) and (self.bars_since_exit >= self.cooldown_bars) and (price > upper_band):
            self.bars_since_exit = 0
            return Signal.BUY

        return Signal.HOLD


class DailyTradingLimitStrategy(BaseStrategy):
    """
    Low-frequency macro strategy that trades at most 3 times per week.
    
    Uses a trend-following approach with weekly trading limits:
    - Long when price is above a long-term moving average
    - Exit when price falls below the moving average
    - Maximum 3 trades per calendar week (Monday-Sunday)
    - Designed for macro/trend-following approach with low trading frequency
    """
    
    def __init__(
        self,
        symbol: str,
        ma_period: int = 50,              # Moving average period (adjust based on data frequency)
        max_trades_per_week: int = 3,     # Maximum trades per week
        initial_capital: float = 10000.0,
    ):
        super().__init__(
            name=f"WeeklyTradingLimit_ma{ma_period}_max{max_trades_per_week}",
            symbol=symbol,
            initial_capital=initial_capital,
        )
        self.ma_period = ma_period
        self.max_trades_per_week = max_trades_per_week
        self.trades_per_week = {}  # Track trades per week: {week_key: count}
        
    def reset(self):
        """Reset strategy state"""
        super().reset()
        self.trades_per_week = {}
    
    def _get_week_key(self, timestamp: pd.Timestamp) -> str:
        """
        Get week identifier from timestamp (YYYY-WW format).
        Uses ISO week (Monday is the first day of the week).
        """
        if isinstance(timestamp, pd.Timestamp):
            year, week, _ = timestamp.isocalendar()
            return f"{year}-W{week:02d}"
        # Fallback for string timestamps
        ts = pd.to_datetime(timestamp)
        year, week, _ = ts.isocalendar()
        return f"{year}-W{week:02d}"
    
    def _get_trades_this_week(self, current_timestamp: pd.Timestamp) -> int:
        """Get the number of trades already executed this week"""
        week_key = self._get_week_key(current_timestamp)
        return self.trades_per_week.get(week_key, 0)
    
    def _can_trade_this_week(self, current_timestamp: pd.Timestamp) -> bool:
        """Check if we can trade this week (less than max_trades_per_week)"""
        trades_this_week = self._get_trades_this_week(current_timestamp)
        return trades_this_week < self.max_trades_per_week
    
    def _record_trade(self, timestamp: pd.Timestamp):
        """Record a trade for this week"""
        week_key = self._get_week_key(timestamp)
        self.trades_per_week[week_key] = self.trades_per_week.get(week_key, 0) + 1
    
    def on_bar(self, bar: pd.Series, data: pd.DataFrame) -> Signal:
        """
        Weekly trading limit strategy logic.
        
        Strategy:
        - Long when price > MA (trend up)
        - Exit when price < MA (trend down)
        - Maximum 3 trades per calendar week
        """
        # Need enough data for MA
        if len(data) < self.ma_period:
            return Signal.HOLD
        
        # Get current timestamp from the data index
        current_timestamp = data.index[-1]
        
        # Get price and MA
        close_series = data["close"]
        ma = close_series.rolling(window=self.ma_period).mean().iloc[-1]
        price = close_series.iloc[-1]
        
        has_position = self.position is not None and self.position.is_open()
        
        # Check if we can trade this week
        can_trade = self._can_trade_this_week(current_timestamp)
        
        # Entry logic: Go long when price is above MA (and we haven't exceeded weekly limit)
        if not has_position and price > ma and can_trade:
            self._record_trade(current_timestamp)
            return Signal.BUY
        
        # Exit logic: Close position when price falls below MA (and we haven't exceeded weekly limit)
        if has_position and price < ma and can_trade:
            self._record_trade(current_timestamp)
            self.close_fraction = 1.0
            return Signal.SELL
        
        # Hold if we've exceeded weekly limit or conditions aren't met
        return Signal.HOLD


class VolumePriceActionStrategy(BaseStrategy):
    """
    Low-frequency strategy based on price action patterns and volume demand.
    
    Uses volume as a leading indicator combined with candlestick patterns:
    - Analyzes candlestick shapes (bullish/bearish patterns)
    - Volume spike detection (volume above average)
    - Volume trend analysis (increasing demand)
    - Only trades on strong confirmations to minimize frequency
    - Enforces weekly trading limit (max 3 trades per week)
    
    Entry signals:
    - Bullish candlestick pattern (e.g., hammer, bullish engulfing)
    - Volume spike (current volume > volume_ma * volume_multiplier)
    - Volume trend confirmation (recent volume increasing)
    - Price action confirmation
    
    Exit signals:
    - Bearish candlestick pattern
    - Volume exhaustion (decreasing volume on down moves)
    - Stop loss or take profit levels
    """
    
    def __init__(
        self,
        symbol: str,
        volume_ma_period: int = 20,        # Volume moving average period
        volume_multiplier: float = 1.3,     # Volume spike threshold (optimized: winners had 1.52x)
        volume_multiplier_max: float = 3.0, # Max volume spike to avoid (optimized: losers had 5.20x fake breakouts)
        price_ma_period: int = 50,          # Price MA for trend confirmation
        min_body_pct: float = 0.6,          # Minimum body size (optimized: winners had 1.0, raised from 0.5)
        max_trades_per_week: int = 3,       # Maximum trades per week
        stop_loss_pct: float = 0.005,       # 0.5% stop loss (optimized: losers reversed quickly in 0.2 hours)
        take_profit_pct: float = 0.015,     # 1.5% take profit (optimized: winners held 18.2h for 37.48% return)
        initial_capital: float = 10000.0,
    ):
        super().__init__(
            name=f"VolumePriceAction_vma{volume_ma_period}_vm{volume_multiplier}_max{max_trades_per_week}",
            symbol=symbol,
            initial_capital=initial_capital,
        )
        self.volume_ma_period = volume_ma_period
        self.volume_multiplier = volume_multiplier
        self.volume_multiplier_max = volume_multiplier_max  # Avoid very high spikes (fake breakouts)
        self.price_ma_period = price_ma_period
        self.min_body_pct = min_body_pct
        self.max_trades_per_week = max_trades_per_week
        self.stop_loss_pct = stop_loss_pct
        self.take_profit_pct = take_profit_pct
        self.trades_per_week = {}  # Track trades per week
        
    def reset(self):
        """Reset strategy state"""
        super().reset()
        self.trades_per_week = {}
    
    def _get_week_key(self, timestamp: pd.Timestamp) -> str:
        """Get week identifier from timestamp (YYYY-WW format)"""
        if isinstance(timestamp, pd.Timestamp):
            year, week, _ = timestamp.isocalendar()
            return f"{year}-W{week:02d}"
        ts = pd.to_datetime(timestamp)
        year, week, _ = ts.isocalendar()
        return f"{year}-W{week:02d}"
    
    def _get_trades_this_week(self, current_timestamp: pd.Timestamp) -> int:
        """Get the number of trades already executed this week"""
        week_key = self._get_week_key(current_timestamp)
        return self.trades_per_week.get(week_key, 0)
    
    def _can_trade_this_week(self, current_timestamp: pd.Timestamp) -> bool:
        """Check if we can trade this week (less than max_trades_per_week)"""
        trades_this_week = self._get_trades_this_week(current_timestamp)
        return trades_this_week < self.max_trades_per_week
    
    def _record_trade(self, timestamp: pd.Timestamp):
        """Record a trade for this week"""
        week_key = self._get_week_key(timestamp)
        self.trades_per_week[week_key] = self.trades_per_week.get(week_key, 0) + 1
    
    def _detect_bullish_pattern(self, bar: pd.Series, prev_bar: pd.Series) -> bool:
        """
        Detect bullish candlestick patterns
        
        Patterns:
        - Bullish engulfing: current candle engulfs previous bearish candle
        - Hammer: small body, long lower wick
        - Strong bullish: large green body, small wicks
        """
        open_price = bar['open']
        high = bar['high']
        low = bar['low']
        close = bar['close']
        prev_open = prev_bar['open']
        prev_close = prev_bar['close']
        
        # Calculate body and wick sizes
        body = abs(close - open_price)
        upper_wick = high - max(open_price, close)
        lower_wick = min(open_price, close) - low
        total_range = high - low
        
        if total_range == 0:
            return False
        
        body_pct = body / total_range
        is_green = close > open_price
        
        # Bullish engulfing: current green candle engulfs previous red candle
        # Only accept if body meets minimum threshold
        if is_green and prev_close < prev_open:
            if open_price < prev_close and close > prev_open and body_pct >= self.min_body_pct:
                return True
        
        # Hammer: small body at top, long lower wick (at least 2x body)
        # Only accept if body meets minimum threshold
        if is_green and body_pct >= self.min_body_pct and body_pct < 0.3 and lower_wick >= 2 * body and upper_wick < body:
            return True
        
        # Strong bullish: large green body (at least min_body_pct of range), small wicks
        if is_green and body_pct >= max(0.6, self.min_body_pct) and upper_wick < body * 0.3 and lower_wick < body * 0.3:
            return True
        
        return False
    
    def _detect_bearish_pattern(self, bar: pd.Series, prev_bar: pd.Series) -> bool:
        """
        Detect bearish candlestick patterns
        
        Patterns:
        - Bearish engulfing: current candle engulfs previous bullish candle
        - Shooting star: small body, long upper wick
        - Strong bearish: large red body, small wicks
        """
        open_price = bar['open']
        high = bar['high']
        low = bar['low']
        close = bar['close']
        prev_open = prev_bar['open']
        prev_close = prev_bar['close']
        
        # Calculate body and wick sizes
        body = abs(close - open_price)
        upper_wick = high - max(open_price, close)
        lower_wick = min(open_price, close) - low
        total_range = high - low
        
        if total_range == 0:
            return False
        
        body_pct = body / total_range
        is_red = close < open_price
        
        # Bearish engulfing: current red candle engulfs previous green candle
        # Only accept if body meets minimum threshold
        if is_red and prev_close > prev_open:
            if open_price > prev_close and close < prev_open and body_pct >= self.min_body_pct:
                return True
        
        # Shooting star: small body at bottom, long upper wick (at least 2x body)
        # Only accept if body meets minimum threshold
        if is_red and body_pct >= self.min_body_pct and body_pct < 0.3 and upper_wick >= 2 * body and lower_wick < body:
            return True
        
        # Strong bearish: large red body (at least min_body_pct of range), small wicks
        if is_red and body_pct >= max(0.6, self.min_body_pct) and upper_wick < body * 0.3 and lower_wick < body * 0.3:
            return True
        
        return False
    
    def _check_volume_spike(self, current_volume: float, volume_ma: float) -> bool:
        """Check if current volume is a spike above average (but not too high - avoid fake breakouts)"""
        if volume_ma == 0:
            return False
        volume_ratio = current_volume / volume_ma
        # Require volume spike but filter out extreme spikes (fake breakouts)
        return (volume_ratio >= self.volume_multiplier and 
                volume_ratio <= self.volume_multiplier_max)
    
    def _check_volume_trend(self, volumes: pd.Series, lookback: int = 5) -> bool:
        """Check if volume is increasing (demand building)"""
        if len(volumes) < lookback + 1:
            return False
        recent_volumes = volumes.iloc[-lookback:]
        earlier_volumes = volumes.iloc[-lookback*2:-lookback] if len(volumes) >= lookback*2 else volumes.iloc[:-lookback]
        
        if len(earlier_volumes) == 0:
            return False
        
        recent_avg = recent_volumes.mean()
        earlier_avg = earlier_volumes.mean()
        
        return recent_avg > earlier_avg * 1.1  # 10% increase
    
    def on_bar(self, bar: pd.Series, data: pd.DataFrame) -> Signal:
        """
        Volume and price action strategy logic
        """
        # Need enough data for indicators
        if len(data) < max(self.volume_ma_period, self.price_ma_period, 2):
            return Signal.HOLD
        
        current_timestamp = data.index[-1]
        has_position = self.position is not None and self.position.is_open()
        
        # Check weekly trading limit
        can_trade = self._can_trade_this_week(current_timestamp)
        
        # Calculate volume indicators
        volumes = data['volume']
        volume_ma = volumes.rolling(window=self.volume_ma_period).mean().iloc[-1]
        current_volume = bar['volume']
        volume_spike = self._check_volume_spike(current_volume, volume_ma)
        volume_trend_up = self._check_volume_trend(volumes, lookback=5)
        
        # Calculate price MA for trend confirmation
        closes = data['close']
        price_ma = closes.rolling(window=self.price_ma_period).mean().iloc[-1]
        current_price = bar['close']
        
        # Get previous bar for pattern detection
        prev_bar = data.iloc[-2]
        
        # Exit logic: Check stop loss, take profit, or bearish patterns
        if has_position:
            entry_price = self.position.entry_price
            
            # Stop loss
            if current_price <= entry_price * (1 - self.stop_loss_pct):
                self._record_trade(current_timestamp)
                self.close_fraction = 1.0
                return Signal.SELL
            
            # Take profit
            if current_price >= entry_price * (1 + self.take_profit_pct):
                self._record_trade(current_timestamp)
                self.close_fraction = 1.0
                return Signal.SELL
            
            # Bearish pattern with volume confirmation
            if can_trade and self._detect_bearish_pattern(bar, prev_bar):
                if volume_spike or (current_price < price_ma):
                    self._record_trade(current_timestamp)
                    self.close_fraction = 1.0
                    return Signal.SELL
        
        # Entry logic: Bullish pattern with volume confirmation
        if not has_position and can_trade:
            # Check for bullish pattern
            bullish_pattern = self._detect_bullish_pattern(bar, prev_bar)
            
            if bullish_pattern:
                # Require volume spike or volume trend confirmation
                if volume_spike or volume_trend_up:
                    # Additional confirmation: price should be near or above MA
                    if current_price >= price_ma * 0.98:  # Allow slight below MA
                        self._record_trade(current_timestamp)
                        return Signal.BUY
        
        return Signal.HOLD


