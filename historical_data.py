"""
Historical data fetcher for Binance market data
Used for backtesting trading strategies
"""

import time
import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
import pandas as pd
from binance.client import Client
from binance.exceptions import BinanceAPIException
import os
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class HistoricalDataFetcher:
    """
    Fetches historical kline/candlestick data from Binance for backtesting
    """
    
    def __init__(self, api_key: Optional[str] = None, api_secret: Optional[str] = None, testnet: bool = False):
        """
        Initialize the historical data fetcher
        
        Args:
            api_key: Binance API key (optional for public data)
            api_secret: Binance API secret (optional for public data)
            testnet: Whether to use testnet (default: False)
        """
        self.api_key = api_key or os.getenv('BINANCE_API_KEY')
        self.api_secret = api_secret or os.getenv('BINANCE_API_SECRET')
        self.testnet = testnet
        
        # Initialize Binance client
        if self.api_key and self.api_secret:
            self.client = Client(
                api_key=self.api_key,
                api_secret=self.api_secret,
                testnet=testnet
            )
        else:
            # Public data doesn't require API keys
            self.client = Client(testnet=testnet)
    
    def fetch_klines(
        self,
        symbol: str,
        interval: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 1000
    ) -> pd.DataFrame:
        """
        Fetch historical kline/candlestick data
        
        Args:
            symbol: Trading pair symbol (e.g., 'BTCUSDT')
            interval: Kline interval (1m, 3m, 5m, 15m, 30m, 1h, 2h, 4h, 6h, 8h, 12h, 1d, 3d, 1w, 1M)
            start_date: Start date for data (default: 30 days ago)
            end_date: End date for data (default: now)
            limit: Maximum number of klines per request (max 1000)
        
        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume, etc.
        """
        if start_date is None:
            start_date = datetime.now() - timedelta(days=30)
        if end_date is None:
            end_date = datetime.now()
        
        logger.info(f"Fetching {symbol} {interval} data from {start_date} to {end_date}")
        
        all_klines = []
        current_start = start_date
        
        try:
            while current_start < end_date:
                # Fetch a batch of klines
                klines = self.client.get_historical_klines(
                    symbol=symbol,
                    interval=interval,
                    start_str=current_start.strftime('%d %b %Y %H:%M:%S'),
                    end_str=end_date.strftime('%d %b %Y %H:%M:%S'),
                    limit=limit
                )
                
                if not klines:
                    break
                
                all_klines.extend(klines)
                
                # Update start time for next batch
                last_timestamp = klines[-1][0]
                current_start = datetime.fromtimestamp(last_timestamp / 1000) + timedelta(seconds=1)
                
                # Avoid rate limiting
                time.sleep(0.1)
            
            # Convert to DataFrame
            df = pd.DataFrame(all_klines, columns=[
                'timestamp', 'open', 'high', 'low', 'close', 'volume',
                'close_time', 'quote_asset_volume', 'number_of_trades',
                'taker_buy_base_asset_volume', 'taker_buy_quote_asset_volume', 'ignore'
            ])
            
            # Convert data types
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df['open'] = df['open'].astype(float)
            df['high'] = df['high'].astype(float)
            df['low'] = df['low'].astype(float)
            df['close'] = df['close'].astype(float)
            df['volume'] = df['volume'].astype(float)
            
            # Set timestamp as index
            df.set_index('timestamp', inplace=True)
            
            # Drop unnecessary columns
            df = df[['open', 'high', 'low', 'close', 'volume']]
            
            logger.info(f"Fetched {len(df)} klines for {symbol}")
            return df
            
        except BinanceAPIException as e:
            logger.error(f"Binance API error: {e}")
            raise
        except Exception as e:
            logger.error(f"Error fetching historical data: {e}")
            raise
    
    def save_to_csv(self, df: pd.DataFrame, filepath: str):
        """Save DataFrame to CSV file"""
        df.to_csv(filepath)
        logger.info(f"Saved data to {filepath}")
    
    def load_from_csv(self, filepath: str) -> pd.DataFrame:
        """Load DataFrame from CSV file"""
        df = pd.read_csv(filepath, index_col='timestamp', parse_dates=True)
        logger.info(f"Loaded {len(df)} rows from {filepath}")
        return df


def main():
    """Example usage"""
    fetcher = HistoricalDataFetcher()
    
    # Fetch 3 months of 1-hour data for BTC/USDT
    end_date = datetime.now()
    start_date = end_date - timedelta(days=90)
    
    df = fetcher.fetch_klines(
        symbol='BTCUSDT',
        interval='1h',
        start_date=start_date,
        end_date=end_date
    )
    
    print(f"\nFetched {len(df)} candles")
    print(df.head())
    print(df.tail())
    
    # Save to CSV
    fetcher.save_to_csv(df, 'data/btcusdt_1h_90days.csv')


if __name__ == "__main__":
    main()

