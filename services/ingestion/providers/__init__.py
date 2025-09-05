"""
Stock data providers package.

This package contains implementations for various stock data providers
including Alpha Vantage, Polygon.io, and Finnhub.
"""

from .base import BaseProvider, ProviderError, RateLimitError, AuthenticationError, DataNotFoundError
from .alphavantage import AlphaVantageProvider
from .polygon import PolygonProvider

try:
    from .finnhub import FinnhubProvider
except ImportError:
    FinnhubProvider = None

__all__ = [
    'BaseProvider',
    'ProviderError', 
    'RateLimitError',
    'AuthenticationError',
    'DataNotFoundError',
    'AlphaVantageProvider',
    'PolygonProvider',
    'FinnhubProvider'
]

# Provider registry for easy access
PROVIDERS = {
    'alphavantage': AlphaVantageProvider,
    'polygon': PolygonProvider,
}

if FinnhubProvider:
    PROVIDERS['finnhub'] = FinnhubProvider

def get_provider(name: str, api_key: str, config: dict):
    """
    Get provider instance by name.
    
    Args:
        name: Provider name
        api_key: API key
        config: Provider configuration
        
    Returns:
        Provider instance
        
    Raises:
        ValueError: If provider is not found
    """
    if name not in PROVIDERS:
        available = ', '.join(PROVIDERS.keys())
        raise ValueError(f"Provider '{name}' not found. Available: {available}")
        
    return PROVIDERS[name](api_key, config)

