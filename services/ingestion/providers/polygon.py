"""
Polygon.io data provider implementation.

This module implements the Polygon.io API for fetching stock market data.
Polygon provides real-time and historical market data with generous rate limits.

API Documentation: https://polygon.io/docs/stocks
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

import pandas as pd

from .base import BaseProvider, ProviderError, DataNotFoundError

logger = logging.getLogger(__name__)

class PolygonProvider(BaseProvider):
    """Polygon.io data provider implementation."""
    
    def __init__(self, api_key: str, config: Dict[str, Any]):
        """Initialize Polygon provider."""
        super().__init__(api_key, config)
        
        # Polygon specific settings
        self.base_url = "https://api.polygon.io"
        
        # Interval mapping from standard to Polygon format
        self.interval_mapping = {
            '1min': {'multiplier': 1, 'timespan': 'minute'},
            '5min': {'multiplier': 5, 'timespan': 'minute'},
            '15min': {'multiplier': 15, 'timespan': 'minute'},
            '30min': {'multiplier': 30, 'timespan': 'minute'},
            '60min': {'multiplier': 1, 'timespan': 'hour'},
            '1hour': {'multiplier': 1, 'timespan': 'hour'},
            '1day': {'multiplier': 1, 'timespan': 'day'},
            'daily': {'multiplier': 1, 'timespan': 'day'},
            'weekly': {'multiplier': 1, 'timespan': 'week'},
            'monthly': {'multiplier': 1, 'timespan': 'month'}
        }
        
    def _map_interval(self, interval: str) -> Dict[str, Any]:
        """Map standard interval to Polygon format."""
        if interval not in self.interval_mapping:
            raise ValueError(f"Unsupported interval: {interval}")
        return self.interval_mapping[interval]
        
    def _parse_aggregates_data(self, data: Dict[str, Any]) -> pd.DataFrame:
        """Parse aggregates data from Polygon response."""
        if 'results' not in data or not data['results']:
            raise DataNotFoundError("No aggregates data found in response")
            
        results = data['results']
        
        # Convert to DataFrame
        records = []
        for bar in results:
            record = {
                'timestamp': pd.to_datetime(bar['t'], unit='ms', utc=True),
                'open': float(bar['o']),
                'high': float(bar['h']),
                'low': float(bar['l']),
                'close': float(bar['c']),
                'volume': int(bar['v']),
                'vwap': float(bar.get('vw', 0)),  # Volume weighted average price
                'transactions': int(bar.get('n', 0))  # Number of transactions
            }
            records.append(record)
            
        df = pd.DataFrame(records)
        
        if df.empty:
            raise DataNotFoundError("Empty aggregates data")
            
        # Set timestamp as index
        df.set_index('timestamp', inplace=True)
        df.index.name = 'timestamp'
        
        # Add adj_close (same as close for now)
        df['adj_close'] = df['close']
        
        # Sort by timestamp
        df = df.sort_index()
        
        return self._standardize_dataframe(df)
        
    async def get_historical_data(
        self, 
        symbol: str, 
        interval: str = '1day',
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 5000,
        **kwargs
    ) -> Optional[pd.DataFrame]:
        """
        Get historical OHLCV data from Polygon.
        
        Args:
            symbol: Stock symbol
            interval: Time interval
            start_date: Start date
            end_date: End date
            limit: Maximum number of results (max 50000)
            **kwargs: Additional parameters
            
        Returns:
            DataFrame with OHLCV data or None if no data
        """
        try:
            symbol = self._validate_symbol(symbol)
            interval_config = self._map_interval(interval)
            
            # Set default date range if not provided
            if end_date is None:
                end_date = datetime.utcnow()
            if start_date is None:
                # Default to 100 days ago for daily data, less for intraday
                days_back = 100 if interval_config['timespan'] == 'day' else 30
                start_date = end_date - timedelta(days=days_back)
                
            # Format dates for Polygon API
            start_str = start_date.strftime('%Y-%m-%d')
            end_str = end_date.strftime('%Y-%m-%d')
            
            # Build URL
            url = f"{self.base_url}/v2/aggs/ticker/{symbol}/range/{interval_config['multiplier']}/{interval_config['timespan']}/{start_str}/{end_str}"
            
            # Build parameters
            params = {
                'apikey': self.api_key,
                'adjusted': 'true',
                'sort': 'asc',
                'limit': min(limit, 50000)  # Polygon max limit
            }
            
            # Make request
            logger.info(f"Fetching {symbol} data from Polygon (interval: {interval}, {start_str} to {end_str})")
            data = await self._make_request(url, params)
            
            # Check for errors
            if data.get('status') == 'ERROR':
                error_msg = data.get('error', 'Unknown error')
                raise ProviderError(f"Polygon error: {error_msg}")
                
            if data.get('status') != 'OK':
                logger.warning(f"Polygon returned status: {data.get('status')}")
                return None
                
            # Check if we have results
            if data.get('resultsCount', 0) == 0:
                logger.warning(f"No data available for {symbol}")
                return None
                
            # Parse data
            df = self._parse_aggregates_data(data)
            
            logger.info(f"Retrieved {len(df)} records for {symbol}")
            return df
            
        except Exception as e:
            logger.error(f"Error fetching Polygon data for {symbol}: {e}")
            raise ProviderError(f"Failed to fetch data for {symbol}: {e}")
            
    async def get_real_time_data(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Get real-time quote data from Polygon.
        
        Args:
            symbol: Stock symbol
            
        Returns:
            Dictionary with real-time data or None
        """
        try:
            symbol = self._validate_symbol(symbol)
            
            # Get last quote
            url = f"{self.base_url}/v2/last/nbbo/{symbol}"
            params = {'apikey': self.api_key}
            
            logger.info(f"Fetching real-time data for {symbol} from Polygon")
            data = await self._make_request(url, params)
            
            # Check for errors
            if data.get('status') == 'ERROR':
                error_msg = data.get('error', 'Unknown error')
                raise ProviderError(f"Polygon error: {error_msg}")
                
            if data.get('status') != 'OK' or 'results' not in data:
                logger.warning("No real-time data available")
                return None
                
            results = data['results']
            
            # Also get previous close
            prev_close_url = f"{self.base_url}/v2/aggs/ticker/{symbol}/prev"
            prev_data = await self._make_request(prev_close_url, params)
            
            prev_close = 0
            if prev_data.get('status') == 'OK' and prev_data.get('results'):
                prev_close = float(prev_data['results'][0]['c'])
                
            # Standardize the response
            current_price = (float(results.get('bid', 0)) + float(results.get('ask', 0))) / 2
            change = current_price - prev_close if prev_close > 0 else 0
            change_percent = (change / prev_close * 100) if prev_close > 0 else 0
            
            result = {
                'symbol': symbol,
                'timestamp': datetime.utcnow(),
                'price': current_price,
                'bid': float(results.get('bid', 0)),
                'ask': float(results.get('ask', 0)),
                'bid_size': int(results.get('bid_size', 0)),
                'ask_size': int(results.get('ask_size', 0)),
                'previous_close': prev_close,
                'change': change,
                'change_percent': f"{change_percent:.2f}%",
                'last_updated': pd.to_datetime(results.get('updated'), unit='ns', utc=True)
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Error fetching real-time data for {symbol}: {e}")
            return None
            
    async def get_company_details(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Get company details from Polygon.
        
        Args:
            symbol: Stock symbol
            
        Returns:
            Dictionary with company data or None
        """
        try:
            symbol = self._validate_symbol(symbol)
            
            url = f"{self.base_url}/v3/reference/tickers/{symbol}"
            params = {'apikey': self.api_key}
            
            logger.info(f"Fetching company details for {symbol} from Polygon")
            data = await self._make_request(url, params)
            
            # Check for errors
            if data.get('status') == 'ERROR':
                error_msg = data.get('error', 'Unknown error')
                raise ProviderError(f"Polygon error: {error_msg}")
                
            if data.get('status') != 'OK' or 'results' not in data:
                return None
                
            results = data['results']
            
            # Return relevant company information
            return {
                'symbol': results.get('ticker'),
                'name': results.get('name'),
                'description': results.get('description'),
                'market': results.get('market'),
                'locale': results.get('locale'),
                'primary_exchange': results.get('primary_exchange'),
                'type': results.get('type'),
                'currency_name': results.get('currency_name'),
                'cik': results.get('cik'),
                'composite_figi': results.get('composite_figi'),
                'share_class_figi': results.get('share_class_figi'),
                'market_cap': results.get('market_cap'),
                'phone_number': results.get('phone_number'),
                'address': results.get('address', {}),
                'homepage_url': results.get('homepage_url'),
                'total_employees': results.get('total_employees'),
                'list_date': results.get('list_date'),
                'branding': results.get('branding', {}),
                'sic_code': results.get('sic_code'),
                'sic_description': results.get('sic_description')
            }
            
        except Exception as e:
            logger.error(f"Error fetching company details for {symbol}: {e}")
            return None
            
    async def get_market_status(self) -> Optional[Dict[str, Any]]:
        """
        Get current market status from Polygon.
        
        Returns:
            Dictionary with market status or None
        """
        try:
            url = f"{self.base_url}/v1/marketstatus/now"
            params = {'apikey': self.api_key}
            
            logger.info("Fetching market status from Polygon")
            data = await self._make_request(url, params)
            
            # Check for errors
            if data.get('status') == 'ERROR':
                error_msg = data.get('error', 'Unknown error')
                raise ProviderError(f"Polygon error: {error_msg}")
                
            if data.get('status') != 'OK':
                return None
                
            return {
                'market': data.get('market'),
                'server_time': data.get('serverTime'),
                'exchanges': data.get('exchanges', {}),
                'currencies': data.get('currencies', {})
            }
            
        except Exception as e:
            logger.error(f"Error fetching market status: {e}")
            return None
            
    async def search_tickers(self, search: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Search for tickers using keywords.
        
        Args:
            search: Search keywords
            limit: Maximum number of results
            
        Returns:
            List of matching tickers with metadata
        """
        try:
            url = f"{self.base_url}/v3/reference/tickers"
            params = {
                'apikey': self.api_key,
                'search': search,
                'active': 'true',
                'limit': min(limit, 1000),
                'sort': 'ticker'
            }
            
            logger.info(f"Searching tickers for: {search}")
            data = await self._make_request(url, params)
            
            # Check for errors
            if data.get('status') == 'ERROR':
                error_msg = data.get('error', 'Unknown error')
                raise ProviderError(f"Polygon error: {error_msg}")
                
            if data.get('status') != 'OK' or 'results' not in data:
                return []
                
            results = []
            for ticker in data['results']:
                results.append({
                    'symbol': ticker.get('ticker'),
                    'name': ticker.get('name'),
                    'market': ticker.get('market'),
                    'locale': ticker.get('locale'),
                    'primary_exchange': ticker.get('primary_exchange'),
                    'type': ticker.get('type'),
                    'active': ticker.get('active'),
                    'currency_name': ticker.get('currency_name'),
                    'cik': ticker.get('cik'),
                    'composite_figi': ticker.get('composite_figi'),
                    'last_updated': ticker.get('last_updated_utc')
                })
                
            return results
            
        except Exception as e:
            logger.error(f"Error searching tickers: {e}")
            return []

