"""
Alpha Vantage data provider implementation.

This module implements the Alpha Vantage API for fetching stock market data.
Alpha Vantage provides free and premium tiers with different rate limits.

API Documentation: https://www.alphavantage.co/documentation/
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

import pandas as pd

from .base import BaseProvider, ProviderError, DataNotFoundError

logger = logging.getLogger(__name__)

class AlphaVantageProvider(BaseProvider):
    """Alpha Vantage data provider implementation."""
    
    def __init__(self, api_key: str, config: Dict[str, Any]):
        """Initialize Alpha Vantage provider."""
        super().__init__(api_key, config)
        
        # Alpha Vantage specific settings
        self.base_url = "https://www.alphavantage.co/query"
        
        # Interval mapping from standard to Alpha Vantage format
        self.interval_mapping = {
            '1min': '1min',
            '5min': '5min',
            '15min': '15min',
            '30min': '30min',
            '60min': '60min',
            '1hour': '60min',
            '1day': 'daily',
            'daily': 'daily',
            'weekly': 'weekly',
            'monthly': 'monthly'
        }
        
    def _map_interval(self, interval: str) -> str:
        """Map standard interval to Alpha Vantage format."""
        if interval not in self.interval_mapping:
            raise ValueError(f"Unsupported interval: {interval}")
        return self.interval_mapping[interval]
        
    def _get_function_name(self, interval: str) -> str:
        """Get Alpha Vantage function name for interval."""
        av_interval = self._map_interval(interval)
        
        if av_interval in ['1min', '5min', '15min', '30min', '60min']:
            return 'TIME_SERIES_INTRADAY'
        elif av_interval == 'daily':
            return 'TIME_SERIES_DAILY_ADJUSTED'
        elif av_interval == 'weekly':
            return 'TIME_SERIES_WEEKLY_ADJUSTED'
        elif av_interval == 'monthly':
            return 'TIME_SERIES_MONTHLY_ADJUSTED'
        else:
            raise ValueError(f"Unknown interval: {av_interval}")
            
    def _parse_time_series_data(self, data: Dict[str, Any], function: str) -> pd.DataFrame:
        """Parse time series data from Alpha Vantage response."""
        # Find the time series key
        time_series_key = None
        for key in data.keys():
            if 'Time Series' in key or 'Weekly' in key or 'Monthly' in key:
                time_series_key = key
                break
                
        if not time_series_key:
            raise DataNotFoundError("No time series data found in response")
            
        time_series = data[time_series_key]
        
        if not time_series:
            raise DataNotFoundError("Empty time series data")
            
        # Convert to DataFrame
        df = pd.DataFrame.from_dict(time_series, orient='index')
        
        # Standardize column names
        column_mapping = {}
        for col in df.columns:
            col_lower = col.lower()
            if 'open' in col_lower:
                column_mapping[col] = 'open'
            elif 'high' in col_lower:
                column_mapping[col] = 'high'
            elif 'low' in col_lower:
                column_mapping[col] = 'low'
            elif 'close' in col_lower and 'adjusted' not in col_lower:
                column_mapping[col] = 'close'
            elif 'adjusted close' in col_lower or 'adjusted_close' in col_lower:
                column_mapping[col] = 'adj_close'
            elif 'volume' in col_lower:
                column_mapping[col] = 'volume'
            elif 'dividend' in col_lower:
                column_mapping[col] = 'dividend_amount'
            elif 'split' in col_lower:
                column_mapping[col] = 'split_coefficient'
                
        df = df.rename(columns=column_mapping)
        
        # Ensure we have required columns
        required_columns = ['open', 'high', 'low', 'close', 'volume']
        missing_columns = [col for col in required_columns if col not in df.columns]
        
        if missing_columns:
            raise ProviderError(f"Missing required columns: {missing_columns}")
            
        # Convert index to datetime
        df.index = pd.to_datetime(df.index)
        df.index.name = 'timestamp'
        
        # Convert columns to numeric
        numeric_columns = ['open', 'high', 'low', 'close', 'volume']
        if 'adj_close' in df.columns:
            numeric_columns.append('adj_close')
        if 'dividend_amount' in df.columns:
            numeric_columns.append('dividend_amount')
        if 'split_coefficient' in df.columns:
            numeric_columns.append('split_coefficient')
            
        for col in numeric_columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
            
        # Fill adj_close if not present
        if 'adj_close' not in df.columns:
            df['adj_close'] = df['close']
            
        # Fill dividend and split if not present
        if 'dividend_amount' not in df.columns:
            df['dividend_amount'] = 0.0
        if 'split_coefficient' not in df.columns:
            df['split_coefficient'] = 1.0
            
        # Sort by timestamp (most recent first from Alpha Vantage)
        df = df.sort_index()
        
        return self._standardize_dataframe(df)
        
    async def get_historical_data(
        self, 
        symbol: str, 
        interval: str = '1day',
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        outputsize: str = 'compact',
        **kwargs
    ) -> Optional[pd.DataFrame]:
        """
        Get historical OHLCV data from Alpha Vantage.
        
        Args:
            symbol: Stock symbol
            interval: Time interval
            start_date: Start date (not used by Alpha Vantage directly)
            end_date: End date (not used by Alpha Vantage directly)
            outputsize: 'compact' (100 data points) or 'full' (20+ years)
            **kwargs: Additional parameters
            
        Returns:
            DataFrame with OHLCV data or None if no data
        """
        try:
            symbol = self._validate_symbol(symbol)
            av_interval = self._map_interval(interval)
            function = self._get_function_name(interval)
            
            # Build parameters
            params = {
                'function': function,
                'symbol': symbol,
                'apikey': self.api_key,
                'outputsize': outputsize,
                'datatype': 'json'
            }
            
            # Add interval for intraday data
            if function == 'TIME_SERIES_INTRADAY':
                params['interval'] = av_interval
                
            # Make request
            logger.info(f"Fetching {symbol} data from Alpha Vantage (interval: {interval})")
            data = await self._make_request(self.base_url, params)
            
            # Check for errors
            if 'Error Message' in data:
                raise ProviderError(f"Alpha Vantage error: {data['Error Message']}")
                
            if 'Note' in data:
                # Rate limit or other notice
                logger.warning(f"Alpha Vantage notice: {data['Note']}")
                return None
                
            if 'Information' in data:
                # Usually rate limit message
                logger.warning(f"Alpha Vantage info: {data['Information']}")
                return None
                
            # Parse data
            df = self._parse_time_series_data(data, function)
            
            # Filter by date range if specified
            if start_date or end_date:
                if start_date:
                    df = df[df.index >= start_date]
                if end_date:
                    df = df[df.index <= end_date]
                    
            logger.info(f"Retrieved {len(df)} records for {symbol}")
            return df
            
        except Exception as e:
            logger.error(f"Error fetching Alpha Vantage data for {symbol}: {e}")
            raise ProviderError(f"Failed to fetch data for {symbol}: {e}")
            
    async def get_real_time_data(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Get real-time quote data from Alpha Vantage.
        
        Args:
            symbol: Stock symbol
            
        Returns:
            Dictionary with real-time data or None
        """
        try:
            symbol = self._validate_symbol(symbol)
            
            params = {
                'function': 'GLOBAL_QUOTE',
                'symbol': symbol,
                'apikey': self.api_key,
                'datatype': 'json'
            }
            
            logger.info(f"Fetching real-time data for {symbol} from Alpha Vantage")
            data = await self._make_request(self.base_url, params)
            
            # Check for errors
            if 'Error Message' in data:
                raise ProviderError(f"Alpha Vantage error: {data['Error Message']}")
                
            if 'Note' in data or 'Information' in data:
                logger.warning("Alpha Vantage rate limit or notice received")
                return None
                
            # Parse global quote
            if 'Global Quote' not in data:
                raise DataNotFoundError("No global quote data found")
                
            quote = data['Global Quote']
            
            # Standardize the response
            result = {
                'symbol': symbol,
                'timestamp': datetime.utcnow(),
                'price': float(quote.get('05. price', 0)),
                'open': float(quote.get('02. open', 0)),
                'high': float(quote.get('03. high', 0)),
                'low': float(quote.get('04. low', 0)),
                'previous_close': float(quote.get('08. previous close', 0)),
                'change': float(quote.get('09. change', 0)),
                'change_percent': quote.get('10. change percent', '0%').replace('%', ''),
                'volume': int(quote.get('06. volume', 0)),
                'latest_trading_day': quote.get('07. latest trading day', '')
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Error fetching real-time data for {symbol}: {e}")
            return None
            
    async def get_company_overview(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Get company overview data from Alpha Vantage.
        
        Args:
            symbol: Stock symbol
            
        Returns:
            Dictionary with company data or None
        """
        try:
            symbol = self._validate_symbol(symbol)
            
            params = {
                'function': 'OVERVIEW',
                'symbol': symbol,
                'apikey': self.api_key
            }
            
            logger.info(f"Fetching company overview for {symbol} from Alpha Vantage")
            data = await self._make_request(self.base_url, params)
            
            # Check for errors
            if 'Error Message' in data:
                raise ProviderError(f"Alpha Vantage error: {data['Error Message']}")
                
            if not data or 'Symbol' not in data:
                return None
                
            # Return relevant company information
            return {
                'symbol': data.get('Symbol'),
                'name': data.get('Name'),
                'description': data.get('Description'),
                'exchange': data.get('Exchange'),
                'currency': data.get('Currency'),
                'country': data.get('Country'),
                'sector': data.get('Sector'),
                'industry': data.get('Industry'),
                'market_cap': data.get('MarketCapitalization'),
                'pe_ratio': data.get('PERatio'),
                'peg_ratio': data.get('PEGRatio'),
                'book_value': data.get('BookValue'),
                'dividend_per_share': data.get('DividendPerShare'),
                'dividend_yield': data.get('DividendYield'),
                'eps': data.get('EPS'),
                'revenue_per_share': data.get('RevenuePerShareTTM'),
                'profit_margin': data.get('ProfitMargin'),
                'operating_margin': data.get('OperatingMarginTTM'),
                'return_on_assets': data.get('ReturnOnAssetsTTM'),
                'return_on_equity': data.get('ReturnOnEquityTTM'),
                'revenue': data.get('RevenueTTM'),
                'gross_profit': data.get('GrossProfitTTM'),
                'diluted_eps': data.get('DilutedEPSTTM'),
                'quarterly_earnings_growth': data.get('QuarterlyEarningsGrowthYOY'),
                'quarterly_revenue_growth': data.get('QuarterlyRevenueGrowthYOY'),
                'analyst_target_price': data.get('AnalystTargetPrice'),
                'trailing_pe': data.get('TrailingPE'),
                'forward_pe': data.get('ForwardPE'),
                'price_to_sales': data.get('PriceToSalesRatioTTM'),
                'price_to_book': data.get('PriceToBookRatio'),
                'ev_to_revenue': data.get('EVToRevenue'),
                'ev_to_ebitda': data.get('EVToEBITDA'),
                'beta': data.get('Beta'),
                '52_week_high': data.get('52WeekHigh'),
                '52_week_low': data.get('52WeekLow'),
                '50_day_ma': data.get('50DayMovingAverage'),
                '200_day_ma': data.get('200DayMovingAverage'),
                'shares_outstanding': data.get('SharesOutstanding'),
                'dividend_date': data.get('DividendDate'),
                'ex_dividend_date': data.get('ExDividendDate')
            }
            
        except Exception as e:
            logger.error(f"Error fetching company overview for {symbol}: {e}")
            return None
            
    async def search_symbols(self, keywords: str) -> List[Dict[str, Any]]:
        """
        Search for symbols using keywords.
        
        Args:
            keywords: Search keywords
            
        Returns:
            List of matching symbols with metadata
        """
        try:
            params = {
                'function': 'SYMBOL_SEARCH',
                'keywords': keywords,
                'apikey': self.api_key,
                'datatype': 'json'
            }
            
            logger.info(f"Searching symbols for keywords: {keywords}")
            data = await self._make_request(self.base_url, params)
            
            # Check for errors
            if 'Error Message' in data:
                raise ProviderError(f"Alpha Vantage error: {data['Error Message']}")
                
            if 'bestMatches' not in data:
                return []
                
            results = []
            for match in data['bestMatches']:
                results.append({
                    'symbol': match.get('1. symbol'),
                    'name': match.get('2. name'),
                    'type': match.get('3. type'),
                    'region': match.get('4. region'),
                    'market_open': match.get('5. marketOpen'),
                    'market_close': match.get('6. marketClose'),
                    'timezone': match.get('7. timezone'),
                    'currency': match.get('8. currency'),
                    'match_score': float(match.get('9. matchScore', 0))
                })
                
            return results
            
        except Exception as e:
            logger.error(f"Error searching symbols: {e}")
            return []

