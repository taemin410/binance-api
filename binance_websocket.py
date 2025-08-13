import asyncio
import json
import logging
from typing import Dict, List, Optional, Callable
import websockets
import ssl
from datetime import datetime
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class BinanceWebSocketListener:
    """
    A comprehensive Binance WebSocket listener for real-time market data
    """
    
    def __init__(self, api_key: Optional[str] = None, api_secret: Optional[str] = None):
        """
        Initialize the Binance WebSocket listener
        
        Args:
            api_key: Binance API key (optional for public streams)
            api_secret: Binance API secret (optional for public streams)
        """
        self.api_key = api_key or os.getenv('BINANCE_API_KEY')
        self.api_secret = api_secret or os.getenv('BINANCE_API_SECRET')
        self.base_url = "wss://stream.binance.com:9443/ws"
        self.testnet_url = "wss://testnet.binance.vision/ws"
        self.websocket = None
        self.is_connected = False
        self.callbacks = {}
        
        # Setup logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)
        
    async def connect(self, stream_names: List[str], use_testnet: bool = False):
        """
        Connect to Binance WebSocket streams
        
        Args:
            stream_names: List of stream names to subscribe to
            use_testnet: Whether to use testnet (default: False)
        """
        if not stream_names:
            raise ValueError("At least one stream name must be provided")
        
        # Build the WebSocket URL
        streams = '/'.join(stream_names)
        url = f"{self.testnet_url if use_testnet else self.base_url}/{streams}"
        
        self.logger.info(f"Connecting to: {url}")
        
        try:
            # Create SSL context
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE
            
            # Connect with SSL context
            self.websocket = await websockets.connect(
                url,
                ssl=ssl_context,
                ping_interval=20,
                ping_timeout=20
            )
            self.is_connected = True
            self.logger.info("Successfully connected to Binance WebSocket")
            
            # Start listening for messages
            await self._listen()
            
        except Exception as e:
            self.logger.error(f"Failed to connect: {e}")
            self.is_connected = False
            raise
    
    async def _listen(self):
        """Listen for incoming WebSocket messages"""
        try:
            async for message in self.websocket:
                await self._handle_message(message)
        except websockets.exceptions.ConnectionClosed:
            self.logger.warning("WebSocket connection closed")
            self.is_connected = False
        except Exception as e:
            self.logger.error(f"Error in message listener: {e}")
            self.is_connected = False
    
    async def _handle_message(self, message: str):
        """Handle incoming WebSocket message"""
        try:
            data = json.loads(message)
            
            # Extract stream name from the message
            # For single stream subscriptions, the stream name is not in the message
            # We need to determine it from the message type and symbol
            stream_name = None
            
            if 'stream' in data:
                # Multi-stream subscription
                stream_name = data.get('stream')
            else:
                # Single stream subscription - determine from message type
                if 'e' in data:  # Event type
                    event_type = data['e']
                    symbol = data.get('s', '').lower()
                    
                    if event_type == '24hrTicker':
                        stream_name = f"{symbol}@ticker"
                    elif event_type == 'trade':
                        stream_name = f"{symbol}@trade"
                    elif event_type == 'kline':
                        interval = data.get('k', {}).get('i', '1m')
                        stream_name = f"{symbol}@kline_{interval}"
                    elif event_type == 'depthUpdate':
                        levels = 20  # Default depth level
                        stream_name = f"{symbol}@depth{levels}"
            
            # Call registered callback if exists
            if stream_name and stream_name in self.callbacks:
                await self.callbacks[stream_name](data)
            else:
                # Default handling
                if stream_name:
                    self.logger.info(f"Received message from {stream_name}: {data}")
                else:
                    self.logger.info(f"Received message: {data}")
                
        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse JSON message: {e}")
        except Exception as e:
            self.logger.error(f"Error handling message: {e}")
    
    def add_callback(self, stream_name: str, callback: Callable):
        """
        Add a callback function for a specific stream
        
        Args:
            stream_name: Name of the stream to listen to
            callback: Async function to call when message is received
        """
        self.callbacks[stream_name] = callback
        self.logger.info(f"Added callback for stream: {stream_name}")
    
    async def disconnect(self):
        """Disconnect from the WebSocket"""
        if self.websocket:
            await self.websocket.close()
            self.is_connected = False
            self.logger.info("Disconnected from Binance WebSocket")
    
    @staticmethod
    def get_kline_stream(symbol: str, interval: str = '1m') -> str:
        """
        Get kline/candlestick stream name
        
        Args:
            symbol: Trading pair symbol (e.g., 'btcusdt')
            interval: Kline interval (1m, 3m, 5m, 15m, 30m, 1h, 2h, 4h, 6h, 8h, 12h, 1d, 3d, 1w, 1M)
        
        Returns:
            Stream name for kline data
        """
        return f"{symbol}@kline_{interval}"
    
    @staticmethod
    def get_trade_stream(symbol: str) -> str:
        """
        Get trade stream name
        
        Args:
            symbol: Trading pair symbol (e.g., 'btcusdt')
        
        Returns:
            Stream name for trade data
        """
        return f"{symbol}@trade"
    
    @staticmethod
    def get_ticker_stream(symbol: str) -> str:
        """
        Get ticker stream name
        
        Args:
            symbol: Trading pair symbol (e.g., 'btcusdt')
        
        Returns:
            Stream name for ticker data
        """
        return f"{symbol}@ticker"
    
    @staticmethod
    def get_depth_stream(symbol: str, levels: int = 20) -> str:
        """
        Get order book depth stream name
        
        Args:
            symbol: Trading pair symbol (e.g., 'btcusdt')
            levels: Depth levels (5, 10, 20)
        
        Returns:
            Stream name for depth data
        """
        return f"{symbol}@depth{levels}"
    
    @staticmethod
    def get_all_tickers_stream() -> str:
        """
        Get all market tickers stream name
        
        Returns:
            Stream name for all tickers
        """
        return "!ticker@arr" 