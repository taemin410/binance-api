"""
Pytest configuration and common fixtures
"""

import pytest
import asyncio
import os
from unittest.mock import AsyncMock, patch


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_websocket():
    """Mock WebSocket connection for testing"""
    mock_ws = AsyncMock()
    mock_ws.recv = AsyncMock()
    mock_ws.close = AsyncMock()
    mock_ws.__aiter__ = AsyncMock()
    return mock_ws


@pytest.fixture
def sample_ticker_data():
    """Sample ticker data for testing"""
    return {
        'e': '24hrTicker',
        'E': 1234567890000,
        's': 'BTCUSDT',
        'p': '1573.81000000',
        'P': '1.318',
        'w': '120229.43245989',
        'x': '119376.12000000',
        'c': '120949.92000000',
        'Q': '1.16452000',
        'b': '120949.92000000',
        'B': '1.61894000',
        'a': '120949.93000000',
        'A': '5.27091000',
        'o': '119376.11000000',
        'h': '122200.00000000',
        'l': '118920.92000000',
        'v': '18912.85910000',
        'q': '2273882315.78687680',
        'O': 1755010402013,
        'C': 1755096802013,
        'F': 5151072512,
        'L': 5154144878,
        'n': 3072367
    }


@pytest.fixture
def sample_kline_data():
    """Sample kline data for testing"""
    return {
        'e': 'kline',
        'E': 1234567890000,
        's': 'BTCUSDT',
        'k': {
            't': 1234567890000,
            'T': 1234567895999,
            's': 'BTCUSDT',
            'i': '1m',
            'f': 1000,
            'L': 1001,
            'o': '50000.00',
            'c': '50100.00',
            'h': '50200.00',
            'l': '49900.00',
            'v': '100.0',
            'n': 2,
            'x': False,
            'q': '5005000.00',
            'V': '50.0',
            'Q': '2502500.00'
        }
    }


@pytest.fixture
def sample_trade_data():
    """Sample trade data for testing"""
    return {
        'e': 'trade',
        'E': 1234567890000,
        's': 'BTCUSDT',
        't': 1000,
        'p': '50000.00',
        'q': '1.0',
        'b': 1001,
        'a': 1002,
        'T': 1234567890000,
        'm': False,
        'M': True
    }


@pytest.fixture
def sample_depth_data():
    """Sample depth data for testing"""
    return {
        'e': 'depthUpdate',
        'E': 1234567890000,
        's': 'BTCUSDT',
        'U': 1000,
        'u': 1001,
        'b': [
            ['50000.00', '1.0'],
            ['49999.00', '2.0']
        ],
        'a': [
            ['50001.00', '1.5'],
            ['50002.00', '2.5']
        ]
    }


@pytest.fixture
def mock_ssl_context():
    """Mock SSL context for testing"""
    with patch('ssl.create_default_context') as mock_ssl:
        mock_context = mock_ssl.return_value
        mock_context.check_hostname = False
        mock_context.verify_mode = 0  # ssl.CERT_NONE
        yield mock_context


@pytest.fixture(autouse=True)
def setup_test_env():
    """Setup test environment variables"""
    # Clear any existing environment variables
    if 'BINANCE_API_KEY' in os.environ:
        del os.environ['BINANCE_API_KEY']
    if 'BINANCE_API_SECRET' in os.environ:
        del os.environ['BINANCE_API_SECRET']
    
    yield
    
    # Cleanup after tests
    if 'BINANCE_API_KEY' in os.environ:
        del os.environ['BINANCE_API_KEY']
    if 'BINANCE_API_SECRET' in os.environ:
        del os.environ['BINANCE_API_SECRET'] 