"""
Finnhub data provider implementation.

This module implements the Finnhub API for fetching stock market data.
Finnhub provides free and premium tiers with real-time and historical data.

API Documentation: https://finnhub.io/docs/api
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

import pandas as pd

from .base import BaseProvider, ProviderError, DataNotFoundError

logger = logging.getLogger(__name__)

class FinnhubProvider(BaseProvider):
    """Finnhub data provider implementation."""
    
    def __init__(self, api_key: str, config: Dict[str, Any]):
        """Initialize Finnhub provider."""
        super().__init__(api_key, config)
        
        # Finnhub specific settings
        self.base_url = "https://finnhub.io/api/v1"
        
        # Interval mapping from standard to Finnhub format
        self.interval_mapping = {
            '1min': '1',
            '5min': '5',
            '15min': '15',
            '30min': '30',
            '60min': '60',
            '1hour': '60',
            '1day': 'D',
            'daily': 'D',
            'weekly': 'W',
            'monthly': 'M'
        }
        
    def _map_interval(self, interval: str) -> str:
        """Map standard interval to Finnhub format."""
        if interval not in self.interval_mapping:
            raise ValueError(f"Unsupported interval: {interval}")
        return self.interval_mapping[interval]
        
    def _parse_candle_data(self, data: Dict[str, Any]) -> pd.DataFrame:
        """Parse candle data from Finnhub response."""
        if data.get('s') != 'ok':
            if data.get('s') == 'no_data':
                raise DataNotFoundError("No candle data available")
            else:
                raise ProviderError(f"Finnhub error: {data.get('s')}")
                
        # Check if we have data
        required_fields = ['c', 'h', 'l', 'o', 't', 'v']
        for field in required_fields:
            if field not in data or not data[field]:
                raise DataNotFoundError("Incomplete candle data")
                
        # Convert to DataFrame
        records = []
        for i in range(len(data['t'])):
            record = {
                'timestamp': pd.to_datetime(data['t'][i], unit='s', utc=True),
                'open': float(data['o'][i]),
                'high': float(data['h'][i]),
                'low': float(data['l'][i]),
                'close': float(data['c'][i]),
                'volume': int(data['v'][i])
            }
            records.append(record)
            
        df = pd.DataFrame(records)
        
        if df.empty:
            raise DataNotFoundError("Empty candle data")
            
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
        **kwargs
    ) -> Optional[pd.DataFrame]:
        """
        Get historical OHLCV data from Finnhub.
        
        Args:
            symbol: Stock symbol
            interval: Time interval
            start_date: Start date
            end_date: End date
            **kwargs: Additional parameters
            
        Returns:
            DataFrame with OHLCV data or None if no data
        """
        try:
            symbol = self._validate_symbol(symbol)
            resolution = self._map_interval(interval)
            
            # Set default date range if not provided
            if end_date is None:
                end_date = datetime.utcnow()
            if start_date is None:
                # Default to 100 days ago for daily data, less for intraday
                days_back = 100 if resolution == 'D' else 30
                start_date = end_date - timedelta(days=days_back)
                
            # Convert to Unix timestamps
            start_timestamp = int(start_date.timestamp())
            end_timestamp = int(end_date.timestamp())
            
            # Build URL and parameters
            url = f"{self.base_url}/stock/candle"
            params = {
                'symbol': symbol,
                'resolution': resolution,
                'from': start_timestamp,
                'to': end_timestamp,
                'token': self.api_key
            }
            
            # Make request
            logger.info(f"Fetching {symbol} data from Finnhub (interval: {interval})")
            data = await self._make_request(url, params)
            
            # Parse data
            df = self._parse_candle_data(data)
            
            logger.info(f"Retrieved {len(df)} records for {symbol}")
            return df
            
        except Exception as e:
            logger.error(f"Error fetching Finnhub data for {symbol}: {e}")
            raise ProviderError(f"Failed to fetch data for {symbol}: {e}")
            
    async def get_real_time_data(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Get real-time quote data from Finnhub.
        
        Args:
            symbol: Stock symbol
            
        Returns:
            Dictionary with real-time data or None
        """
        try:
            symbol = self._validate_symbol(symbol)
            
            # Get current price
            url = f"{self.base_url}/quote"
            params = {
                'symbol': symbol,
                'token': self.api_key
            }
            
            logger.info(f"Fetching real-time data for {symbol} from Finnhub")
            data = await self._make_request(url, params)
            
            # Check if we have valid data
            if 'c' not in data or data['c'] == 0:
                logger.warning("No real-time data available")
                return None
                
            # Standardize the response
            result = {
                'symbol': symbol,
                'timestamp': datetime.utcnow(),
                'price': float(data['c']),  # Current price
                'open': float(data.get('o', 0)),  # Open price of the day
                'high': float(data.get('h', 0)),  # High price of the day
                'low': float(data.get('l', 0)),   # Low price of the day
                'previous_close': float(data.get('pc', 0)),  # Previous close
                'change': float(data.get('d', 0)),  # Change
                'change_percent': f"{float(data.get('dp', 0)):.2f}%",  # Percent change
                'last_updated': pd.to_datetime(data.get('t', 0), unit='s', utc=True)
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Error fetching real-time data for {symbol}: {e}")
            return None
            
    async def get_company_profile(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Get company profile from Finnhub.
        
        Args:
            symbol: Stock symbol
            
        Returns:
            Dictionary with company data or None
        """
        try:
            symbol = self._validate_symbol(symbol)
            
            url = f"{self.base_url}/stock/profile2"
            params = {
                'symbol': symbol,
                'token': self.api_key
            }
            
            logger.info(f"Fetching company profile for {symbol} from Finnhub")
            data = await self._make_request(url, params)
            
            # Check if we have data
            if not data or 'name' not in data:
                return None
                
            # Return relevant company information
            return {
                'symbol': symbol,
                'name': data.get('name'),
                'country': data.get('country'),
                'currency': data.get('currency'),
                'exchange': data.get('exchange'),
                'ipo': data.get('ipo'),
                'market_cap': data.get('marketCapitalization'),
                'outstanding_shares': data.get('shareOutstanding'),
                'industry': data.get('finnhubIndustry'),
                'logo': data.get('logo'),
                'phone': data.get('phone'),
                'weburl': data.get('weburl'),
                'ticker': data.get('ticker')
            }
            
        except Exception as e:
            logger.error(f"Error fetching company profile for {symbol}: {e}")
            return None
            
    async def get_basic_financials(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Get basic financial metrics from Finnhub.
        
        Args:
            symbol: Stock symbol
            
        Returns:
            Dictionary with financial data or None
        """
        try:
            symbol = self._validate_symbol(symbol)
            
            url = f"{self.base_url}/stock/metric"
            params = {
                'symbol': symbol,
                'metric': 'all',
                'token': self.api_key
            }
            
            logger.info(f"Fetching basic financials for {symbol} from Finnhub")
            data = await self._make_request(url, params)
            
            # Check if we have data
            if not data or 'metric' not in data:
                return None
                
            metrics = data['metric']
            
            # Return key financial metrics
            return {
                'symbol': symbol,
                'pe_ratio': metrics.get('peBasicExclExtraTTM'),
                'pe_forward': metrics.get('peNormalizedAnnual'),
                'peg_ratio': metrics.get('pegRatio'),
                'price_to_book': metrics.get('pbAnnual'),
                'price_to_sales': metrics.get('psAnnual'),
                'ev_to_ebitda': metrics.get('evToEbitdaTTM'),
                'profit_margin': metrics.get('netProfitMarginTTM'),
                'operating_margin': metrics.get('operatingMarginTTM'),
                'return_on_assets': metrics.get('roaTTM'),
                'return_on_equity': metrics.get('roeTTM'),
                'debt_to_equity': metrics.get('totalDebt/totalEquityAnnual'),
                'current_ratio': metrics.get('currentRatioAnnual'),
                'quick_ratio': metrics.get('quickRatioAnnual'),
                'gross_margin': metrics.get('grossMarginTTM'),
                'asset_turnover': metrics.get('assetTurnoverTTM'),
                'inventory_turnover': metrics.get('inventoryTurnoverTTM'),
                'receivables_turnover': metrics.get('receivablesTurnoverTTM'),
                'beta': metrics.get('beta'),
                '52_week_high': metrics.get('52WeekHigh'),
                '52_week_low': metrics.get('52WeekLow'),
                '52_week_high_date': metrics.get('52WeekHighDate'),
                '52_week_low_date': metrics.get('52WeekLowDate'),
                'dividend_yield': metrics.get('dividendYieldIndicatedAnnual'),
                'dividend_per_share': metrics.get('dividendPerShareAnnual'),
                'dividend_growth_rate': metrics.get('dividendGrowthRate5Y')
            }
            
        except Exception as e:
            logger.error(f"Error fetching basic financials for {symbol}: {e}")
            return None
            
    async def search_symbols(self, query: str) -> List[Dict[str, Any]]:
        """
        Search for symbols using query.
        
        Args:
            query: Search query
            
        Returns:
            List of matching symbols with metadata
        """
        try:
            url = f"{self.base_url}/search"
            params = {
                'q': query,
                'token': self.api_key
            }
            
            logger.info(f"Searching symbols for query: {query}")
            data = await self._make_request(url, params)
            
            # Check if we have results
            if not data or 'result' not in data:
                return []
                
            results = []
            for item in data['result']:
                results.append({
                    'symbol': item.get('symbol'),
                    'description': item.get('description'),
                    'display_symbol': item.get('displaySymbol'),
                    'type': item.get('type')
                })
                
            return results
            
        except Exception as e:
            logger.error(f"Error searching symbols: {e}")
            return []
            
    async def get_market_news(self, category: str = 'general', limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get market news from Finnhub.
        
        Args:
            category: News category (general, forex, crypto, merger)
            limit: Maximum number of articles
            
        Returns:
            List of news articles
        """
        try:
            url = f"{self.base_url}/news"
            params = {
                'category': category,
                'token': self.api_key
            }
            
            logger.info(f"Fetching market news (category: {category})")
            data = await self._make_request(url, params)
            
            # Check if we have data
            if not data or not isinstance(data, list):
                return []
                
            results = []
            for article in data[:limit]:
                results.append({
                    'id': article.get('id'),
                    'category': article.get('category'),
                    'datetime': pd.to_datetime(article.get('datetime'), unit='s', utc=True),
                    'headline': article.get('headline'),
                    'image': article.get('image'),
                    'related': article.get('related'),
                    'source': article.get('source'),
                    'summary': article.get('summary'),
                    'url': article.get('url')
                })
                
            return results
            
        except Exception as e:
            logger.error(f"Error fetching market news: {e}")
            return []

