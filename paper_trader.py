"""
Paper trading simulator
Executes strategies in real-time using live market data without real money
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
import pandas as pd
from strategies.base_strategy import BaseStrategy, Signal, Position
from binance_websocket import BinanceWebSocketListener

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TradeLogger:
    """Logs all trades to a file for analysis"""
    
    def __init__(self, log_file: str = "trades.log"):
        """
        Initialize trade logger
        
        Args:
            log_file: Path to log file
        """
        self.log_file = log_file
        self.trades: List[Dict[str, Any]] = []
    
    def log_trade(self, trade: Dict[str, Any]):
        """
        Log a trade
        
        Args:
            trade: Trade dictionary with all trade details
        """
        self.trades.append(trade)
        
        # Write to file
        with open(self.log_file, 'a') as f:
            timestamp = datetime.now().isoformat()
            f.write(f"{timestamp} | {trade}\n")
        
        logger.info(f"Trade logged: {trade['side']} {trade['symbol']} @ ${trade['entry_price']:.2f}")
    
    def get_trades(self) -> List[Dict[str, Any]]:
        """Get all logged trades"""
        return self.trades


class PaperTrader:
    """
    Paper trading simulator
    Executes strategies using live market data without real money
    """
    
    def __init__(
        self,
        strategy: BaseStrategy,
        initial_capital: float = 10000.0,
        log_file: str = "paper_trades.log"
    ):
        """
        Initialize paper trader
        
        Args:
            strategy: Strategy instance to trade
            initial_capital: Starting capital
            log_file: Path to trade log file
        """
        self.strategy = strategy
        self.initial_capital = initial_capital
        self.capital = initial_capital
        self.position: Optional[Position] = None
        
        # Trade logging
        self.logger = TradeLogger(log_file)
        
        # Market data
        self.current_price: Optional[float] = None
        self.price_history: List[Dict[str, Any]] = []
        
        # WebSocket listener
        self.ws_listener: Optional[BinanceWebSocketListener] = None
    
    async def start(self, symbol: str, use_testnet: bool = False):
        """
        Start paper trading with live market data
        
        Args:
            symbol: Trading pair symbol (e.g., 'btcusdt')
            use_testnet: Whether to use testnet
        """
        logger.info(f"Starting paper trading for {self.strategy.name}")
        logger.info(f"Symbol: {symbol.upper()}")
        logger.info(f"Initial capital: ${self.initial_capital:,.2f}")
        
        # Create WebSocket listener
        self.ws_listener = BinanceWebSocketListener()
        
        # Subscribe to ticker stream for price updates
        ticker_stream = BinanceWebSocketListener.get_ticker_stream(symbol)
        self.ws_listener.add_callback(ticker_stream, self._on_price_update)
        
        # Also subscribe to kline stream for strategy signals
        kline_stream = BinanceWebSocketListener.get_kline_stream(symbol, '1m')
        self.ws_listener.add_callback(kline_stream, self._on_kline_update)
        
        # Connect to streams
        streams = [ticker_stream, kline_stream]
        
        try:
            await self.ws_listener.connect(streams, use_testnet=use_testnet)
        except Exception as e:
            logger.error(f"Failed to start paper trading: {e}")
            raise
    
    async def _on_price_update(self, data: Dict[str, Any]):
        """Handle price updates from ticker stream"""
        if 'c' in data:  # Current price
            self.current_price = float(data['c'])
            self.price_history.append({
                'timestamp': datetime.now(),
                'price': self.current_price
            })
    
    async def _on_kline_update(self, data: Dict[str, Any]):
        """Handle kline updates for strategy signals"""
        try:
            if 'k' in data:
                kline = data['k']
                
                # Check if kline is closed (only trade on closed candles)
                if not kline.get('x', False):  # x = is_closed
                    return
                
                # Create bar data
                bar = pd.Series({
                    'open': float(kline['o']),
                    'high': float(kline['h']),
                    'low': float(kline['l']),
                    'close': float(kline['c']),
                    'volume': float(kline['v'])
                })
                
                # Update strategy state (simplified - in real implementation, 
                # you'd maintain a DataFrame of historical data)
                # For now, we'll just get the signal
                signal = self.strategy.on_bar(bar, pd.DataFrame([bar]))
                
                # Execute signal
                await self._execute_signal(signal, bar)
        
        except Exception as e:
            logger.error(f"Error processing kline update: {e}")
    
    async def _execute_signal(self, signal: Signal, bar: pd.Series):
        """Execute a trading signal"""
        if signal == Signal.BUY:
            if self.position is None or not self.position.is_open():
                await self._open_long_position(bar)
        
        elif signal == Signal.SELL or signal == Signal.CLOSE:
            if self.position and self.position.is_open():
                await self._close_position(bar, f"Strategy {signal.value} signal")
    
    async def _open_long_position(self, bar: pd.Series):
        """Open a long position"""
        entry_price = bar['close'] * (1 + self.strategy.slippage)
        
        # Calculate position size
        position_size = self.strategy.calculate_position_size(entry_price)
        
        if position_size <= 0:
            return
        
        # Calculate cost
        cost = entry_price * position_size
        fees = cost * self.strategy.fee_rate
        total_cost = cost + fees
        
        if total_cost > self.capital:
            # Adjust position size
            position_size = (self.capital * 0.99) / (entry_price * (1 + self.strategy.fee_rate))
            cost = entry_price * position_size
            fees = cost * self.strategy.fee_rate
            total_cost = cost + fees
        
        # Update capital
        self.capital -= total_cost
        
        # Create position
        self.position = Position(
            symbol=self.strategy.symbol,
            side='LONG',
            entry_price=entry_price,
            quantity=position_size,
            timestamp=pd.Timestamp.now(),
            entry_reason=f"Paper trade: {self.strategy.name}"
        )
        
        logger.info(f"📈 Opened LONG: {position_size:.6f} @ ${entry_price:.2f}")
    
    async def _close_position(self, bar: pd.Series, reason: str):
        """Close the current position"""
        if not self.position or not self.position.is_open():
            return
        
        exit_price = bar['close'] * (1 - self.strategy.slippage)
        
        # Calculate proceeds
        proceeds = exit_price * self.position.quantity
        fees = proceeds * self.strategy.fee_rate
        net_proceeds = proceeds - fees
        
        # Update capital
        self.capital += net_proceeds
        
        # Calculate P&L
        pnl = self.position.calculate_pnl(exit_price, self.strategy.fee_rate)
        return_pct = (pnl / (self.position.entry_price * self.position.quantity)) * 100
        
        # Record trade
        trade = {
            'timestamp': datetime.now().isoformat(),
            'entry_time': self.position.timestamp.isoformat(),
            'exit_time': pd.Timestamp.now().isoformat(),
            'symbol': self.position.symbol,
            'side': self.position.side,
            'entry_price': self.position.entry_price,
            'exit_price': exit_price,
            'quantity': self.position.quantity,
            'entry_fees': self.position.entry_price * self.position.quantity * self.strategy.fee_rate,
            'exit_fees': fees,
            'pnl': pnl,
            'return_pct': return_pct,
            'entry_reason': self.position.entry_reason,
            'exit_reason': reason,
            'capital_before': self.capital - net_proceeds,
            'capital_after': self.capital
        }
        
        # Log trade
        self.logger.log_trade(trade)
        
        logger.info(f"📉 Closed position: P&L = ${pnl:.2f} ({return_pct:.2f}%)")
        logger.info(f"💰 Current capital: ${self.capital:,.2f}")
        
        # Clear position
        self.position = None
    
    def get_status(self) -> Dict[str, Any]:
        """Get current trading status"""
        equity = self.capital
        
        if self.position and self.position.is_open() and self.current_price:
            position_value = self.current_price * self.position.quantity
            position_pnl = self.position.calculate_pnl(self.current_price, self.strategy.fee_rate)
            equity += position_value + position_pnl
        else:
            position_value = 0
            position_pnl = 0
        
        return {
            'strategy': self.strategy.name,
            'symbol': self.strategy.symbol,
            'capital': self.capital,
            'equity': equity,
            'total_return': ((equity - self.initial_capital) / self.initial_capital) * 100,
            'position': {
                'side': self.position.side if self.position and self.position.is_open() else None,
                'entry_price': self.position.entry_price if self.position and self.position.is_open() else None,
                'quantity': self.position.quantity if self.position and self.position.is_open() else None,
                'current_pnl': position_pnl if self.position and self.position.is_open() else 0
            } if self.position and self.position.is_open() else None,
            'total_trades': len(self.logger.get_trades())
        }
    
    async def stop(self):
        """Stop paper trading"""
        if self.position and self.position.is_open():
            # Close open position
            if self.current_price:
                bar = pd.Series({
                    'open': self.current_price,
                    'high': self.current_price,
                    'low': self.current_price,
                    'close': self.current_price,
                    'volume': 0
                })
                await self._close_position(bar, "Paper trading stopped")
        
        if self.ws_listener:
            await self.ws_listener.disconnect()
        
        logger.info("Paper trading stopped")

