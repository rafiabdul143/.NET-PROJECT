"""
Base provider class for stock data providers.

This module defines the interface that all data providers must implement.
It provides common functionality and ensures consistent behavior across providers.
"""

import asyncio
import logging
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
import time

import aiohttp
import pandas as pd
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

logger = logging.getLogger(__name__)

class ProviderError(Exception):
    """Base exception for provider errors."""
    pass

class RateLimitError(ProviderError):
    """Raised when rate limit is exceeded."""
    pass

class AuthenticationError(ProviderError):
    """Raised when authentication fails."""
    pass

class DataNotFoundError(ProviderError):
    """Raised when requested data is not found."""
    pass

class BaseProvider(ABC):
    """Base class for all stock data providers."""
    
    def __init__(self, api_key: str, config: Dict[str, Any]):
        """
        Initialize the provider.
        
        Args:
            api_key: API key for the provider
            config: Provider-specific configuration
        """
        self.api_key = api_key
        self.config = config
        self.name = config.get('name', 'Unknown Provider')
        self.base_url = config.get('base_url', '')
        self.rate_limit = config.get('rate_limit', 5)  # requests per minute
        self.timeout = config.get('timeout', 30)
        self.retry_attempts = config.get('retry_attempts', 3)
        
        # Rate limiting
        self._last_request_time = 0
        self._request_count = 0
        self._rate_limit_window = 60  # 1 minute
        
        # Session for connection pooling
        self._session = None
        
    async def __aenter__(self):
        """Async context manager entry."""
        await self._create_session()
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self._close_session()
        
    async def _create_session(self):
        """Create HTTP session."""
        if self._session is None:
            timeout = aiohttp.ClientTimeout(total=self.timeout)
            self._session = aiohttp.ClientSession(timeout=timeout)
            
    async def _close_session(self):
        """Close HTTP session."""
        if self._session:
            await self._session.close()
            self._session = None
            
    async def _rate_limit_check(self):
        """Check and enforce rate limits."""
        current_time = time.time()
        
        # Reset counter if window has passed
        if current_time - self._last_request_time > self._rate_limit_window:
            self._request_count = 0
            self._last_request_time = current_time
            
        # Check if we've exceeded the rate limit
        if self._request_count >= self.rate_limit:
            wait_time = self._rate_limit_window - (current_time - self._last_request_time)
            if wait_time > 0:
                logger.warning(f"Rate limit exceeded for {self.name}. Waiting {wait_time:.2f} seconds")
                await asyncio.sleep(wait_time)
                self._request_count = 0
                self._last_request_time = time.time()
                
        self._request_count += 1
        
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type((aiohttp.ClientError, asyncio.TimeoutError))
    )
    async def _make_request(self, url: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Make HTTP request with retry logic.
        
        Args:
            url: Request URL
            params: Request parameters
            
        Returns:
            Response data as dictionary
            
        Raises:
            ProviderError: On request failure
        """
        await self._rate_limit_check()
        
        if not self._session:
            await self._create_session()
            
        try:
            logger.debug(f"Making request to {url} with params: {params}")
            
            async with self._session.get(url, params=params) as response:
                # Check for authentication errors
                if response.status == 401:
                    raise AuthenticationError(f"Authentication failed for {self.name}")
                    
                # Check for rate limit errors
                if response.status == 429:
                    raise RateLimitError(f"Rate limit exceeded for {self.name}")
                    
                # Check for other HTTP errors
                if response.status >= 400:
                    error_text = await response.text()
                    raise ProviderError(f"HTTP {response.status}: {error_text}")
                    
                # Parse response
                content_type = response.headers.get('content-type', '')
                if 'application/json' in content_type:
                    data = await response.json()
                else:
                    text = await response.text()
                    raise ProviderError(f"Unexpected content type: {content_type}")
                    
                logger.debug(f"Request successful. Response size: {len(str(data))}")
                return data
                
        except aiohttp.ClientError as e:
            logger.error(f"Request failed: {e}")
            raise ProviderError(f"Request failed: {e}")
        except asyncio.TimeoutError:
            logger.error("Request timed out")
            raise ProviderError("Request timed out")
            
    def _validate_symbol(self, symbol: str) -> str:
        """
        Validate and normalize symbol.
        
        Args:
            symbol: Stock symbol
            
        Returns:
            Normalized symbol
            
        Raises:
            ValueError: If symbol is invalid
        """
        if not symbol or not isinstance(symbol, str):
            raise ValueError("Symbol must be a non-empty string")
            
        symbol = symbol.upper().strip()
        
        if not symbol.isalpha() or len(symbol) > 10:
            raise ValueError(f"Invalid symbol format: {symbol}")
            
        return symbol
        
    def _validate_interval(self, interval: str) -> str:
        """
        Validate and normalize interval.
        
        Args:
            interval: Time interval
            
        Returns:
            Normalized interval
            
        Raises:
            ValueError: If interval is not supported
        """
        supported_intervals = self.config.get('supported_intervals', [])
        
        if interval not in supported_intervals:
            raise ValueError(f"Interval {interval} not supported. Supported: {supported_intervals}")
            
        return interval
        
    def _parse_timestamp(self, timestamp_str: str) -> datetime:
        """
        Parse timestamp string to datetime object.
        
        Args:
            timestamp_str: Timestamp string
            
        Returns:
            Datetime object in UTC
        """
        # Common timestamp formats
        formats = [
            '%Y-%m-%d %H:%M:%S',
            '%Y-%m-%d',
            '%Y-%m-%dT%H:%M:%S',
            '%Y-%m-%dT%H:%M:%SZ',
            '%Y-%m-%dT%H:%M:%S.%fZ'
        ]
        
        for fmt in formats:
            try:
                dt = datetime.strptime(timestamp_str, fmt)
                # Assume UTC if no timezone info
                return dt.replace(tzinfo=None)
            except ValueError:
                continue
                
        raise ValueError(f"Unable to parse timestamp: {timestamp_str}")
        
    def _standardize_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Standardize DataFrame format.
        
        Args:
            df: Raw DataFrame from provider
            
        Returns:
            Standardized DataFrame with OHLCV columns
        """
        # Ensure required columns exist
        required_columns = ['open', 'high', 'low', 'close', 'volume']
        
        for col in required_columns:
            if col not in df.columns:
                raise ValueError(f"Missing required column: {col}")
                
        # Ensure numeric types
        numeric_columns = ['open', 'high', 'low', 'close', 'volume']
        for col in numeric_columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
            
        # Remove rows with NaN values in critical columns
        df = df.dropna(subset=['open', 'high', 'low', 'close'])
        
        # Ensure volume is non-negative
        df['volume'] = df['volume'].abs()
        
        # Sort by timestamp
        df = df.sort_index()
        
        return df
        
    @abstractmethod
    async def get_historical_data(
        self, 
        symbol: str, 
        interval: str = '1day',
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        **kwargs
    ) -> Optional[pd.DataFrame]:
        """
        Get historical OHLCV data for a symbol.
        
        Args:
            symbol: Stock symbol
            interval: Time interval (1min, 5min, 15min, 30min, 1hour, 1day)
            start_date: Start date (optional)
            end_date: End date (optional)
            **kwargs: Provider-specific parameters
            
        Returns:
            DataFrame with OHLCV data indexed by timestamp, or None if no data
        """
        pass
        
    @abstractmethod
    async def get_real_time_data(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Get real-time quote data for a symbol.
        
        Args:
            symbol: Stock symbol
            
        Returns:
            Dictionary with real-time data, or None if not available
        """
        pass
        
    async def get_multiple_symbols(
        self, 
        symbols: List[str], 
        interval: str = '1day',
        **kwargs
    ) -> Dict[str, Optional[pd.DataFrame]]:
        """
        Get historical data for multiple symbols.
        
        Args:
            symbols: List of stock symbols
            interval: Time interval
            **kwargs: Additional parameters
            
        Returns:
            Dictionary mapping symbols to DataFrames
        """
        results = {}
        
        for symbol in symbols:
            try:
                data = await self.get_historical_data(symbol, interval, **kwargs)
                results[symbol] = data
                
                # Small delay between requests to be respectful
                await asyncio.sleep(0.1)
                
            except Exception as e:
                logger.error(f"Error fetching data for {symbol}: {e}")
                results[symbol] = None
                
        return results
        
    def get_supported_intervals(self) -> List[str]:
        """Get list of supported time intervals."""
        return self.config.get('supported_intervals', [])
        
    def get_rate_limit(self) -> int:
        """Get rate limit (requests per minute)."""
        return self.rate_limit
        
    async def test_connection(self) -> bool:
        """
        Test connection to the provider.
        
        Returns:
            True if connection is successful, False otherwise
        """
        try:
            # Try to fetch data for a common symbol
            data = await self.get_historical_data('AAPL', '1day')
            return data is not None
        except Exception as e:
            logger.error(f"Connection test failed for {self.name}: {e}")
            return False
            
    def __str__(self) -> str:
        """String representation."""
        return f"{self.name} Provider"
        
    def __repr__(self) -> str:
        """Detailed string representation."""
        return f"{self.__class__.__name__}(name='{self.name}', rate_limit={self.rate_limit})"

