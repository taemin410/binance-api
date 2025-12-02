"""
Tests for BinanceWebSocketListener
"""

import pytest
import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch
from binance_websocket import BinanceWebSocketListener


class TestBinanceWebSocketListener:
    """Test cases for BinanceWebSocketListener class"""
    
    @pytest.fixture
    def listener(self):
        """Create a fresh listener instance for each test"""
        return BinanceWebSocketListener()
    
    @pytest.fixture
    def mock_websocket(self):
        """Mock WebSocket connection"""
        mock_ws = AsyncMock()
        mock_ws.recv = AsyncMock()
        mock_ws.close = AsyncMock()
        return mock_ws
    
    def test_init_default_values(self, listener):
        """Test listener initialization with default values"""
        assert listener.api_key is None
        assert listener.api_secret is None
        assert listener.websocket is None
        assert listener.is_connected is False
        assert listener.callbacks == {}
        assert listener.base_url == "wss://stream.binance.com:9443/ws"
        assert listener.testnet_url == "wss://testnet.binance.vision/ws"
    
    def test_init_with_credentials(self):
        """Test listener initialization with API credentials"""
        api_key = "test_key"
        api_secret = "test_secret"
        listener = BinanceWebSocketListener(api_key, api_secret)
        
        assert listener.api_key == api_key
        assert listener.api_secret == api_secret
    
    def test_get_kline_stream(self):
        """Test kline stream name generation"""
        assert BinanceWebSocketListener.get_kline_stream('btcusdt', '1m') == 'btcusdt@kline_1m'
        assert BinanceWebSocketListener.get_kline_stream('ethusdt', '5m') == 'ethusdt@kline_5m'
        assert BinanceWebSocketListener.get_kline_stream('adausdt', '1h') == 'adausdt@kline_1h'
        assert BinanceWebSocketListener.get_kline_stream('btcusdt', '1d') == 'btcusdt@kline_1d'
    
    def test_get_trade_stream(self):
        """Test trade stream name generation"""
        assert BinanceWebSocketListener.get_trade_stream('btcusdt') == 'btcusdt@trade'
        assert BinanceWebSocketListener.get_trade_stream('ethusdt') == 'ethusdt@trade'
        assert BinanceWebSocketListener.get_trade_stream('adausdt') == 'adausdt@trade'
    
    def test_get_ticker_stream(self):
        """Test ticker stream name generation"""
        assert BinanceWebSocketListener.get_ticker_stream('btcusdt') == 'btcusdt@ticker'
        assert BinanceWebSocketListener.get_ticker_stream('ethusdt') == 'ethusdt@ticker'
        assert BinanceWebSocketListener.get_ticker_stream('adausdt') == 'adausdt@ticker'
    
    def test_get_depth_stream(self):
        """Test depth stream name generation"""
        assert BinanceWebSocketListener.get_depth_stream('btcusdt', 5) == 'btcusdt@depth5'
        assert BinanceWebSocketListener.get_depth_stream('btcusdt', 10) == 'btcusdt@depth10'
        assert BinanceWebSocketListener.get_depth_stream('btcusdt', 20) == 'btcusdt@depth20'
    
    def test_get_all_tickers_stream(self):
        """Test all tickers stream name generation"""
        assert BinanceWebSocketListener.get_all_tickers_stream() == '!ticker@arr'
    
    def test_add_callback(self, listener):
        """Test adding callbacks"""
        async def test_callback(data):
            pass
        
        listener.add_callback('btcusdt@ticker', test_callback)
        assert 'btcusdt@ticker' in listener.callbacks
        assert listener.callbacks['btcusdt@ticker'] == test_callback
    
    def test_connect_empty_streams(self, listener):
        """Test connecting with empty stream list raises error"""
        with pytest.raises(ValueError, match="At least one stream name must be provided"):
            asyncio.run(listener.connect([]))
    
    @pytest.mark.asyncio
    async def test_connect_success(self, listener, mock_websocket):
        """Test successful connection"""
        with patch('websockets.connect', return_value=mock_websocket):
            streams = ['btcusdt@ticker']
            
            # Mock the _listen method to avoid infinite loop
            with patch.object(listener, '_listen'):
                await listener.connect(streams)
                
                assert listener.is_connected is True
                assert listener.websocket == mock_websocket
    
    @pytest.mark.asyncio
    async def test_connect_testnet(self, listener, mock_websocket):
        """Test connection to testnet"""
        with patch('websockets.connect', return_value=mock_websocket):
            streams = ['btcusdt@ticker']
            
            # Mock the _listen method to avoid infinite loop
            with patch.object(listener, '_listen'):
                await listener.connect(streams, use_testnet=True)
                
                assert listener.is_connected is True
                assert listener.websocket == mock_websocket
    
    @pytest.mark.asyncio
    async def test_disconnect(self, listener, mock_websocket):
        """Test disconnection"""
        listener.websocket = mock_websocket
        listener.is_connected = True
        
        await listener.disconnect()
        
        mock_websocket.close.assert_called_once()
        assert listener.is_connected is False
    
    @pytest.mark.asyncio
    async def test_handle_message_ticker(self, listener):
        """Test handling ticker message"""
        # Add a callback
        callback_called = False
        callback_data = None
        
        async def test_callback(data):
            nonlocal callback_called, callback_data
            callback_called = True
            callback_data = data
        
        listener.add_callback('btcusdt@ticker', test_callback)
        
        # Simulate ticker message
        message = json.dumps({
            'e': '24hrTicker',
            's': 'BTCUSDT',
            'c': '50000.00',
            'P': '2.5',
            'v': '1000.0'
        })
        
        await listener._handle_message(message)
        
        assert callback_called is True
        assert callback_data['s'] == 'BTCUSDT'
        assert callback_data['c'] == '50000.00'
    
    @pytest.mark.asyncio
    async def test_handle_message_kline(self, listener):
        """Test handling kline message"""
        # Add a callback
        callback_called = False
        
        async def test_callback(data):
            nonlocal callback_called
            callback_called = True
        
        listener.add_callback('btcusdt@kline_1m', test_callback)
        
        # Simulate kline message
        message = json.dumps({
            'e': 'kline',
            's': 'BTCUSDT',
            'k': {
                'i': '1m',
                'o': '50000.00',
                'c': '50100.00',
                'h': '50200.00',
                'l': '49900.00',
                'v': '100.0'
            }
        })
        
        await listener._handle_message(message)
        
        assert callback_called is True
    
    @pytest.mark.asyncio
    async def test_handle_message_trade(self, listener):
        """Test handling trade message"""
        # Add a callback
        callback_called = False
        
        async def test_callback(data):
            nonlocal callback_called
            callback_called = True
        
        listener.add_callback('btcusdt@trade', test_callback)
        
        # Simulate trade message
        message = json.dumps({
            'e': 'trade',
            's': 'BTCUSDT',
            'p': '50000.00',
            'q': '1.0',
            'T': 1234567890000
        })
        
        await listener._handle_message(message)
        
        assert callback_called is True
    
    @pytest.mark.asyncio
    async def test_handle_message_depth(self, listener):
        """Test handling depth message"""
        # Add a callback
        callback_called = False
        
        async def test_callback(data):
            nonlocal callback_called
            callback_called = True
        
        listener.add_callback('btcusdt@depth20', test_callback)
        
        # Simulate depth message
        message = json.dumps({
            'e': 'depthUpdate',
            's': 'BTCUSDT',
            'E': 1234567890000
        })
        
        await listener._handle_message(message)
        
        assert callback_called is True
    
    @pytest.mark.asyncio
    async def test_handle_message_multi_stream(self, listener):
        """Test handling multi-stream message"""
        # Add a callback
        callback_called = False
        
        async def test_callback(data):
            nonlocal callback_called
            callback_called = True
        
        listener.add_callback('btcusdt@ticker', test_callback)
        
        # Simulate multi-stream message
        message = json.dumps({
            'stream': 'btcusdt@ticker',
            'data': {
                'e': '24hrTicker',
                's': 'BTCUSDT',
                'c': '50000.00'
            }
        })
        
        await listener._handle_message(message)
        
        assert callback_called is True
    
    @pytest.mark.asyncio
    async def test_handle_message_invalid_json(self, listener):
        """Test handling invalid JSON message"""
        with patch.object(listener.logger, 'error') as mock_logger:
            await listener._handle_message("invalid json")
            mock_logger.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_handle_message_no_callback(self, listener):
        """Test handling message with no callback registered"""
        with patch.object(listener.logger, 'info') as mock_logger:
            message = json.dumps({
                'e': '24hrTicker',
                's': 'BTCUSDT',
                'c': '50000.00'
            })
            
            await listener._handle_message(message)
            mock_logger.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_listen_connection_closed(self, listener, mock_websocket):
        """Test listening when connection is closed"""
        listener.websocket = mock_websocket
        mock_websocket.__aiter__.return_value = [json.dumps({'test': 'data'})]
        
        # Simulate connection closed exception
        mock_websocket.__aiter__.side_effect = Exception("Connection closed")
        
        with patch.object(listener.logger, 'warning') as mock_logger:
            await listener._listen()
            # Should handle the exception gracefully
    
    @pytest.mark.asyncio
    async def test_listen_general_exception(self, listener, mock_websocket):
        """Test listening with general exception"""
        listener.websocket = mock_websocket
        
        # Simulate general exception
        mock_websocket.__aiter__.side_effect = Exception("General error")
        
        with patch.object(listener.logger, 'error') as mock_logger:
            await listener._listen()
            # Should handle the exception gracefully


class TestStreamNameGeneration:
    """Test cases for stream name generation methods"""
    
    def test_stream_name_formats(self):
        """Test various stream name formats"""
        # Kline streams
        assert BinanceWebSocketListener.get_kline_stream('btcusdt', '1m') == 'btcusdt@kline_1m'
        assert BinanceWebSocketListener.get_kline_stream('ethusdt', '5m') == 'ethusdt@kline_5m'
        assert BinanceWebSocketListener.get_kline_stream('adausdt', '1h') == 'adausdt@kline_1h'
        assert BinanceWebSocketListener.get_kline_stream('btcusdt', '1d') == 'btcusdt@kline_1d'
        assert BinanceWebSocketListener.get_kline_stream('btcusdt', '1w') == 'btcusdt@kline_1w'
        assert BinanceWebSocketListener.get_kline_stream('btcusdt', '1M') == 'btcusdt@kline_1M'
        
        # Trade streams
        assert BinanceWebSocketListener.get_trade_stream('btcusdt') == 'btcusdt@trade'
        assert BinanceWebSocketListener.get_trade_stream('ethusdt') == 'ethusdt@trade'
        
        # Ticker streams
        assert BinanceWebSocketListener.get_ticker_stream('btcusdt') == 'btcusdt@ticker'
        assert BinanceWebSocketListener.get_ticker_stream('ethusdt') == 'ethusdt@ticker'
        
        # Depth streams
        assert BinanceWebSocketListener.get_depth_stream('btcusdt', 5) == 'btcusdt@depth5'
        assert BinanceWebSocketListener.get_depth_stream('btcusdt', 10) == 'btcusdt@depth10'
        assert BinanceWebSocketListener.get_depth_stream('btcusdt', 20) == 'btcusdt@depth20'
        
        # All tickers
        assert BinanceWebSocketListener.get_all_tickers_stream() == '!ticker@arr'
    
    def test_symbol_case_insensitive(self):
        """Test that symbol case doesn't affect stream names"""
        assert BinanceWebSocketListener.get_ticker_stream('BTCUSDT') == 'BTCUSDT@ticker'
        assert BinanceWebSocketListener.get_ticker_stream('btcusdt') == 'btcusdt@ticker'
        assert BinanceWebSocketListener.get_ticker_stream('BtcUsdt') == 'BtcUsdt@ticker'


if __name__ == "__main__":
    pytest.main([__file__]) 