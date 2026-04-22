#!/usr/bin/env python3
"""
MIGRATION EXAMPLE: Asian Range Scalper
=======================================

This file demonstrates how to migrate from yfinance to OpenBB.

BEFORE (yfinance):
------------------
import yfinance as yf

def fetch_forex_data(symbol: str, start_date: str, end_date: str, interval: str = '15m') -> pd.DataFrame:
    df = yf.download(yf_symbol, start=start_date, end=end_date, interval=interval, progress=False)
    return df

AFTER (OpenBB):
--------------
from data_providers.openbb_provider import get_openbb_provider

def fetch_forex_data(symbol: str, start_date: str, end_date: str, interval: str = '15m') -> pd.DataFrame:
    provider = get_openbb_provider()
    df = provider.get_ohlcv(symbol, 'forex', interval, provider='yfinance')
    return df

Key Benefits:
- Unified interface across 100+ data sources
- Automatic failover between providers
- Better error handling
- Consistent data format
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta, time
import pytz
from dataclasses import dataclass
from typing import List, Tuple, Optional
import warnings
warnings.filterwarnings('ignore')

# NEW: Import OpenBB provider instead of yfinance
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from data_providers.openbb_provider import get_openbb_provider

# ============================================================================
# CONFIGURATION
# ============================================================================

@dataclass
class TradingConfig:
    """Trading configuration parameters"""
    # Session times (EST/EDT)
    ASIAN_SESSION_START_EST = 19  # 7 PM EST
    ASIAN_SESSION_END_EST = 4     # 4 AM EST (next day)
    
    # Trading parameters
    TIMEFRAME = '15m'
    BB_PERIOD = 20
    BB_STD = 2.0
    
    # Risk management
    STOP_LOSS_PCT = 0.0015  # 0.15% stop loss
    TAKE_PROFIT_PCT = 0.002  # 0.20% take profit
    
    # Position sizing
    POSITION_SIZE = 100000  # 100K units (standard lot)
    
    # Costs
    SPREAD_MIN = 0.0001
    SPREAD_MAX = 0.0002
    COMMISSION_PER_100K = 3.50  # USD
    SLIPPAGE = 0.00005
    
    # Range parameters
    MIN_RANGE_PIPS = 10  # Minimum range to trade
    MAX_RANGE_PIPS = 80  # Maximum range to trade


# ============================================================================
# DATA FETCHING (MIGRATED TO OPENBB)
# ============================================================================

def fetch_forex_data_openbb(symbol: str, start_date: str, end_date: str, interval: str = '15m') -> pd.DataFrame:
    """
    Fetch forex data using OpenBB (migrated from yfinance)
    
    Args:
        symbol: Forex pair (e.g., 'USDJPY=X', 'AUDUSD=X')
        start_date: Start date (YYYY-MM-DD)
        end_date: End date (YYYY-MM-DD)
        interval: Data interval
    
    Returns:
        DataFrame with OHLCV data
    """
    print(f"Fetching {symbol} data from {start_date} to {end_date} using OpenBB...")
    
    try:
        # NEW: Use OpenBB provider instead of yfinance
        provider = get_openbb_provider()
        
        # Convert dates to datetime objects
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        
        # Fetch data using OpenBB
        df = provider.get_ohlcv(
            symbol=symbol,
            asset_type='forex',
            interval=interval,
            start_date=start_dt,
            end_date=end_dt,
            provider='yfinance'  # Can be changed to other providers
        )
        
        if df.empty:
            print(f"Warning: No data returned for {symbol}")
            return pd.DataFrame()
        
        # Ensure standard column names (OpenBB returns lowercase)
        df.columns = [col.capitalize() if col.lower() in ['open', 'high', 'low', 'close', 'volume'] 
                      else col for col in df.columns]
        
        df.dropna(inplace=True)
        print(f"Fetched {len(df)} rows for {symbol} using OpenBB")
        return df
        
    except Exception as e:
        print(f"Error fetching data for {symbol}: {e}")
        return pd.DataFrame()


def fetch_forex_data_multi_provider(symbol: str, start_date: str, end_date: str, interval: str = '15m') -> pd.DataFrame:
    """
    Fetch forex data with automatic failover between providers
    
    NEW FEATURE: Try multiple providers automatically
    """
    print(f"Fetching {symbol} data with multi-provider failover...")
    
    try:
        provider = get_openbb_provider()
        
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        
        # Try multiple providers in order
        providers = ['yfinance', 'polygon', 'fmp']
        
        for prov in providers:
            try:
                df = provider.get_ohlcv(
                    symbol=symbol,
                    asset_type='forex',
                    interval=interval,
                    start_date=start_dt,
                    end_date=end_dt,
                    provider=prov
                )
                
                if not df.empty:
                    print(f"Successfully fetched data from {prov}")
                    
                    # Standardize column names
                    df.columns = [col.capitalize() if col.lower() in ['open', 'high', 'low', 'close', 'volume'] 
                                  else col for col in df.columns]
                    df.dropna(inplace=True)
                    return df
                    
            except Exception as e:
                print(f"Provider {prov} failed: {e}")
                continue
        
        print(f"All providers failed for {symbol}")
        return pd.DataFrame()
        
    except Exception as e:
        print(f"Error in multi-provider fetch: {e}")
        return pd.DataFrame()


# ============================================================================
# COMPARISON FUNCTION
# ============================================================================

def compare_yfinance_vs_openbb(symbol: str = "USDJPY=X", days: int = 30):
    """
    Compare data quality between yfinance and OpenBB
    
    NEW: This function shows the benefits of OpenBB
    """
    print("=" * 60)
    print("COMPARISON: yfinance vs OpenBB")
    print("=" * 60)
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days)
    
    # Test yfinance
    print("\n1. Testing yfinance...")
    try:
        import yfinance as yf
        df_yf = yf.download(symbol, start=start_date.strftime("%Y-%m-%d"), 
                           end=end_date.strftime("%Y-%m-%d"), interval='1h', progress=False)
        print(f"   yfinance: {len(df_yf)} rows")
    except Exception as e:
        print(f"   yfinance failed: {e}")
        df_yf = pd.DataFrame()
    
    # Test OpenBB
    print("\n2. Testing OpenBB...")
    try:
        df_openbb = fetch_forex_data_openbb(
            symbol, 
            start_date.strftime("%Y-%m-%d"),
            end_date.strftime("%Y-%m-%d"),
            interval='1h'
        )
        print(f"   OpenBB: {len(df_openbb)} rows")
    except Exception as e:
        print(f"   OpenBB failed: {e}")
        df_openbb = pd.DataFrame()
    
    # Compare
    print("\n3. Comparison Results:")
    if not df_yf.empty and not df_openbb.empty:
        print(f"   Both providers returned data")
        print(f"   yfinance rows: {len(df_yf)}")
        print(f"   OpenBB rows: {len(df_openbb)}")
        
        # Check data quality
        yf_nan = df_yf.isna().sum().sum()
        openbb_nan = df_openbb.isna().sum().sum()
        print(f"   yfinance NaN values: {yf_nan}")
        print(f"   OpenBB NaN values: {openbb_nan}")
        
    elif not df_openbb.empty:
        print("   OpenBB succeeded where yfinance failed!")
    elif not df_yf.empty:
        print("   yfinance succeeded where OpenBB failed")
    else:
        print("   Both failed")
    
    print("\n" + "=" * 60)


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    print("OpenBB Migration Example - Asian Range Scalper")
    print("=" * 60)
    
    # Run comparison
    compare_yfinance_vs_openbb("USDJPY=X", days=7)
    
    # Test the migrated function
    print("\nTesting migrated fetch function...")
    end_date = datetime.now()
    start_date = end_date - timedelta(days=7)
    
    df = fetch_forex_data_openbb(
        "USDJPY=X",
        start_date.strftime("%Y-%m-%d"),
        end_date.strftime("%Y-%m-%d"),
        interval='1h'
    )
    
    if not df.empty:
        print(f"\n[OK] Migration successful! Fetched {len(df)} rows")
        print(f"\nData preview:")
        print(df.head())
    else:
        print("\n[FAIL] Migration test failed")
    
    print("\n" + "=" * 60)
    print("Migration example completed!")
    print("Next steps:")
    print("1. Replace yfinance imports with OpenBB provider")
    print("2. Update data fetching functions")
    print("3. Test with your existing strategies")
    print("4. Enjoy unified data access across 100+ sources!")
