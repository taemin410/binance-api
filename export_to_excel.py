#!/usr/bin/env python3
"""
Script to fetch Bitcoin historical data and export to Excel
Fetches last 120 days of data
"""

import pandas as pd
from datetime import datetime, timedelta
from historical_data import HistoricalDataFetcher


def main():
    """Fetch 120 days of Bitcoin data and export to Excel"""
    
    print("📊 Fetching 120 days of Bitcoin data...")
    
    # Initialize data fetcher
    fetcher = HistoricalDataFetcher()
    
    # Calculate date range (120 days)
    end_date = datetime.now()
    start_date = end_date - timedelta(days=120)
    
    # Fetch data - using 1h interval for better Excel file size
    # You can change to '1m' for minute data or '1d' for daily data
    print(f"   Period: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
    print(f"   Interval: 1h")
    
    data = fetcher.fetch_klines(
        symbol='BTCUSDT',
        interval='1h',  # 1-hour candles
        start_date=start_date,
        end_date=end_date
    )
    
    print(f"✅ Fetched {len(data)} candles")
    print(f"   Period: {data.index[0]} to {data.index[-1]}\n")
    
    # Prepare data for Excel export
    # Reset index to include timestamp as a column
    excel_data = data.reset_index()
    excel_data.columns = ['Timestamp', 'Open', 'High', 'Low', 'Close', 'Volume']
    
    # Format timestamp for better readability
    excel_data['Timestamp'] = excel_data['Timestamp'].dt.strftime('%Y-%m-%d %H:%M:%S')
    
    # Export to Excel
    excel_filename = 'bitcoin_data_120_days.xlsx'
    print(f"📝 Exporting to {excel_filename}...")
    
    with pd.ExcelWriter(excel_filename, engine='openpyxl') as writer:
        excel_data.to_excel(writer, sheet_name='BTCUSDT_1h', index=False)
        
        # Get the workbook and worksheet
        workbook = writer.book
        worksheet = writer.sheets['BTCUSDT_1h']
        
        # Auto-adjust column widths
        for column in worksheet.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            worksheet.column_dimensions[column_letter].width = adjusted_width
    
    print(f"✅ Successfully exported to {excel_filename}")
    print(f"   Total rows: {len(excel_data)}")
    print(f"   Columns: Timestamp, Open, High, Low, Close, Volume")


if __name__ == "__main__":
    main()
